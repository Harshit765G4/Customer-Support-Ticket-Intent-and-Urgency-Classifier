"""Build an isolated DistilBERT v2 dataset from AI-weak-label TWCS candidates.

This builder starts from the v1 train/validation partitions, applies only the
eligible TWCS candidate labels to rows already in the v1 TWCS training split,
and preserves the complete v1 validation CSV byte-for-byte. It never edits v1.
The resulting data is experimental and is NOT human-adjudicated ground truth.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

from src.data.common import stable_id

INTENT_ORDER = ("billing", "technical", "complaint", "general")
URGENCY_ORDER = ("low", "medium", "high", "critical")
INTENT_TO_ID = {label: index for index, label in enumerate(INTENT_ORDER)}
URGENCY_TO_ID = {label: index for index, label in enumerate(URGENCY_ORDER)}
REQUIRED_CANDIDATE_FIELDS = {
    "ticket_id", "conversation_id", "text", "v1_split",
    "intent_candidate_v2", "urgency_candidate_v2",
    "intent_training_candidate_eligible_v2",
    "urgency_training_candidate_eligible_v2",
    "revision_disposition_v2", "human_approval_status_v2",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_csv(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    if not path.is_file():
        raise FileNotFoundError(f"Required input file not found: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError(f"CSV has no header: {path}")
        return list(reader), list(reader.fieldnames)


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)


def as_bool(value: str, *, field: str, row_number: int) -> bool:
    normal = (value or "").strip().casefold()
    if normal in {"true", "1", "yes"}:
        return True
    if normal in {"false", "0", "no"}:
        return False
    raise ValueError(f"Invalid boolean {value!r} in {field} at candidate row {row_number}")


def build_dataset(base_data_dir: Path, candidate_pool: Path, output_dir: Path) -> dict[str, Any]:
    if output_dir.exists():
        raise FileExistsError(f"Output directory already exists (write-once): {output_dir}")

    manifest_path = base_data_dir / "manifest.json"
    train_path = base_data_dir / "train.csv"
    validation_path = base_data_dir / "validation.csv"
    for required in (manifest_path, train_path, validation_path):
        if not required.is_file():
            raise FileNotFoundError(f"Required v1 dataset artifact not found: {required}")

    base_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if base_manifest.get("experimental_only") is not True:
        raise ValueError("Base dataset must have experimental_only=true")
    if base_manifest.get("official_banking77_test_split_loaded") is not False:
        raise ValueError("Official Banking77 test split must remain unused")
    if base_manifest.get("schema_version") != "1.0":
        raise ValueError("Unsupported base manifest schema version")

    base_train_hash = base_manifest.get("csv_sha256", {}).get("train")
    base_validation_hash = base_manifest.get("csv_sha256", {}).get("validation")
    if base_train_hash and sha256_file(train_path) != base_train_hash:
        raise ValueError("Base v1 train CSV SHA-256 does not match its manifest")
    if base_validation_hash and sha256_file(validation_path) != base_validation_hash:
        raise ValueError("Base v1 validation CSV SHA-256 does not match its manifest")

    base_train_rows, train_fields = read_csv(train_path)
    validation_rows, validation_fields = read_csv(validation_path)
    candidate_rows, candidate_fields = read_csv(candidate_pool)
    missing_fields = REQUIRED_CANDIDATE_FIELDS - set(candidate_fields)
    if missing_fields:
        raise ValueError(f"Candidate pool missing required columns: {sorted(missing_fields)}")
    required_dataset_fields = {
        "record_id", "source_dataset", "text", "text_sha256", "intent_label",
        "intent_id", "urgency_label", "urgency_id", "group_id",
    }
    if not required_dataset_fields.issubset(train_fields) or not required_dataset_fields.issubset(validation_fields):
        raise ValueError("Base v1 train/validation files do not match the expected multitask schema")

    # Build a strict map from eligible candidate records to existing TWCS v1 train rows.
    candidate_by_record_id: dict[str, dict[str, str]] = {}
    for row_number, candidate in enumerate(candidate_rows, start=2):
        if candidate["v1_split"].strip() != "train":
            raise ValueError(f"Candidate row {row_number} is not from the locked v1 train split")
        if candidate["revision_disposition_v2"].strip() != "train_candidate_ai_weak_label_only":
            raise ValueError(f"Candidate row {row_number} has an unexpected revision disposition")
        if candidate["human_approval_status_v2"].strip().casefold() != "pending":
            raise ValueError(f"Candidate row {row_number} is not marked as pending human approval")
        if not as_bool(candidate["intent_training_candidate_eligible_v2"], field="intent_training_candidate_eligible_v2", row_number=row_number):
            raise ValueError(f"Candidate row {row_number} is not eligible for the weak-label intent pool")

        ticket_id = candidate["ticket_id"].strip()
        conversation_id = candidate["conversation_id"].strip()
        text = candidate["text"].strip()
        intent = candidate["intent_candidate_v2"].strip()
        if not all((ticket_id, conversation_id, text)):
            raise ValueError(f"Candidate row {row_number} is missing an ID or text")
        if intent not in INTENT_TO_ID:
            raise ValueError(f"Invalid candidate intent {intent!r} at row {row_number}")

        record_id = stable_id("twcs-ticket", ticket_id)
        if record_id in candidate_by_record_id:
            raise ValueError(f"Duplicate TWCS candidate ticket: {ticket_id}")
        candidate_by_record_id[record_id] = candidate

    v1_train_by_id = {row["record_id"]: row for row in base_train_rows}
    if len(v1_train_by_id) != len(base_train_rows):
        raise ValueError("Duplicate record_id values in v1 train partition")
    v1_validation_ids = {row["record_id"] for row in validation_rows}
    candidate_ids = set(candidate_by_record_id)
    if candidate_ids & v1_validation_ids:
        raise ValueError("A v1 validation record was included in the v2 training candidate pool")

    missing_from_v1_train = candidate_ids - set(v1_train_by_id)
    if missing_from_v1_train:
        raise ValueError(
            f"{len(missing_from_v1_train)} candidate records do not match an existing v1 train record; "
            "check ticket IDs and source file versions"
        )

    output_train: list[dict[str, Any]] = []
    candidate_intent_counts: Counter[str] = Counter()
    candidate_urgency_counts: Counter[str] = Counter()
    base_twcs_train_count = 0
    excluded_twcs_count = 0
    for base_row in base_train_rows:
        row = dict(base_row)
        if row["source_dataset"].strip().casefold() != "twcs":
            output_train.append(row)
            continue

        base_twcs_train_count += 1
        candidate = candidate_by_record_id.get(row["record_id"])
        if candidate is None:
            excluded_twcs_count += 1
            continue

        # Guard against accidentally joining a candidate to different source text.
        if candidate["text"].strip() != row["text"].strip():
            raise ValueError(
                f"TWCS text mismatch for record {row['record_id']}; refusing to join candidate labels"
            )
        if stable_id("twcs-conversation", candidate["conversation_id"].strip()) != row["group_id"]:
            raise ValueError(f"TWCS conversation group mismatch for record {row['record_id']}")

        intent = candidate["intent_candidate_v2"].strip()
        row["intent_label"] = intent
        row["intent_id"] = INTENT_TO_ID[intent]
        row["intent_label_status"] = "ai_weak_label_revision_v2_pending_human_approval"
        candidate_intent_counts[intent] += 1

        urgency_eligible = as_bool(
            candidate["urgency_training_candidate_eligible_v2"],
            field="urgency_training_candidate_eligible_v2",
            row_number=2,
        )
        urgency = candidate["urgency_candidate_v2"].strip()
        if urgency_eligible:
            if urgency not in URGENCY_TO_ID or urgency == "critical":
                raise ValueError(f"Invalid or unsupported urgency candidate {urgency!r} for {row['record_id']}")
            row["urgency_label"] = urgency
            row["urgency_id"] = URGENCY_TO_ID[urgency]
            row["urgency_label_status"] = "ai_weak_label_revision_v2_pending_human_approval"
            candidate_urgency_counts[urgency] += 1
        else:
            if urgency:
                raise ValueError(f"Urgency candidate must be blank when ineligible: {row['record_id']}")
            row["urgency_label"] = ""
            row["urgency_id"] = -100
            row["urgency_label_status"] = "missing_or_ambiguous_candidate_masked"

        output_train.append(row)

    if len(candidate_by_record_id) != sum(candidate_intent_counts.values()):
        raise ValueError("Not all candidate rows were applied exactly once")
    if not output_train or not validation_rows:
        raise ValueError("v2 train and validation partitions must both be non-empty")

    # Preserve the v1 validation partition exactly; no AI candidate labels are applied to it.
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    temp_dir = Path(tempfile.mkdtemp(prefix=output_dir.name + ".tmp.", dir=output_dir.parent))
    try:
        write_csv(temp_dir / "train.csv", output_train, train_fields)
        shutil.copy2(validation_path, temp_dir / "validation.csv")

        train_ids = [row["record_id"] for row in output_train]
        validation_ids = [row["record_id"] for row in validation_rows]
        if len(train_ids) != len(set(train_ids)) or len(validation_ids) != len(set(validation_ids)):
            raise ValueError("Duplicate record IDs found in v2 train or validation partition")
        if set(train_ids) & set(validation_ids):
            raise ValueError("Record ID leakage between v2 train and validation")
        train_hashes = {row["text_sha256"] for row in output_train}
        validation_hashes = {row["text_sha256"] for row in validation_rows}
        if train_hashes & validation_hashes:
            raise ValueError("Text hash leakage detected between v2 train and locked validation")

        train_intent_counts = Counter(row["intent_label"] for row in output_train)
        validation_intent_counts = Counter(row["intent_label"] for row in validation_rows)
        train_urgency_counts = Counter(
            row["urgency_label"] for row in output_train if int(row["urgency_id"]) != -100
        )
        validation_urgency_counts = Counter(
            row["urgency_label"] for row in validation_rows if int(row["urgency_id"]) != -100
        )
        source_train_counts = Counter(row["source_dataset"] for row in output_train)
        source_validation_counts = Counter(row["source_dataset"] for row in validation_rows)

        new_manifest = {
            "schema_version": "1.0",
            "experiment": "experimental_multitask_distilbert_v2_twcs_ai_weak_label_revision",
            "experimental_only": True,
            "label_activation_status": "not_approved_for_production_training",
            "official_banking77_test_split_loaded": False,
            "seed": base_manifest.get("seed", 42),
            "baseline": {
                "data_dir": str(base_data_dir),
                "manifest_sha256": sha256_file(manifest_path),
                "v1_train_rows": len(base_train_rows),
                "v1_validation_rows": len(validation_rows),
            },
            "candidate_pool": {
                "path": str(candidate_pool),
                "sha256": sha256_file(candidate_pool),
                "rows": len(candidate_rows),
                "rows_applied": len(candidate_by_record_id),
                "provenance": "AI-assisted weak-label candidates; all human approval pending",
                "intent_counts": dict(candidate_intent_counts),
                "urgency_counts": dict(candidate_urgency_counts),
            },
            "validation_policy": {
                "copied_byte_for_byte_from_v1": True,
                "sha256_matches_v1": sha256_file(temp_dir / "validation.csv") == sha256_file(validation_path),
                "ai_revision_candidates_applied_to_validation": False,
                "note": "Validation keeps original v1 first-pass labels and remains a small experimental benchmark, not gold truth.",
            },
            "rows": {
                "train": len(output_train),
                "validation": len(validation_rows),
                "v1_twcs_train_rows": base_twcs_train_count,
                "v2_twcs_train_candidates_applied": len(candidate_by_record_id),
                "v1_twcs_train_rows_omitted_due_to_candidate_hold": excluded_twcs_count,
                "cross_split_text_hash_overlap": 0,
            },
            "source_train_counts": dict(source_train_counts),
            "source_validation_counts": dict(source_validation_counts),
            "intent_order": list(INTENT_ORDER),
            "urgency_order": list(URGENCY_ORDER),
            "intent_train_counts": dict(train_intent_counts),
            "intent_validation_counts": dict(validation_intent_counts),
            "urgency_train_counts": dict(train_urgency_counts),
            "urgency_validation_counts": dict(validation_urgency_counts),
            "missing_intent_classes_in_train": sorted(set(INTENT_ORDER) - set(train_intent_counts)),
            "missing_urgency_classes_in_train": sorted(set(URGENCY_ORDER) - set(train_urgency_counts)),
            "csv_sha256": {
                "train": sha256_file(temp_dir / "train.csv"),
                "validation": sha256_file(temp_dir / "validation.csv"),
            },
            "provenance": {
                "banking77_intent": "unchanged provisional candidate source mapping from v1",
                "twcs_intent": "AI-assisted revision candidate weak labels; human approval pending",
                "twcs_urgency": "AI-assisted revision candidate weak labels for 93 rows; missing/ambiguous targets masked; human approval pending",
            },
            "warnings": [
                "All TWCS v2 candidate labels are AI-assisted weak labels, not human-adjudicated ground truth.",
                "The original v1 validation partition is retained unchanged; its 28 TWCS labels are first-pass pilot annotations and are not a gold benchmark.",
                "Critical urgency has no training labels and is not learned or validated.",
                "Compare v2 against v1 using the same fixed validation rows and inspect source-specific and class-specific metrics.",
            ],
        }
        (temp_dir / "manifest.json").write_text(json.dumps(new_manifest, indent=2) + "\n", encoding="utf-8")
        os.replace(temp_dir, output_dir)
    except Exception:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise

    print(json.dumps(new_manifest, indent=2))
    return new_manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-data-dir", type=Path, default=Path("data/processed/multitask_distilbert_v1"))
    parser.add_argument("--twcs-candidate-pool", type=Path, default=Path("data/interim/twcs_revision_candidate_v2_train_pool.csv"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/processed/multitask_distilbert_v2"))
    args = parser.parse_args()
    build_dataset(args.base_data_dir, args.twcs_candidate_pool, args.out_dir)


if __name__ == "__main__":
    main()
