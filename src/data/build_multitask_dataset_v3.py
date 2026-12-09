"""Build an isolated DistilBERT v3 dataset using boundary-screened TWCS candidates.

V3 starts from the exact v1 train/validation partitions, retains only TWCS
records explicitly recommended for weak-label training by the text-only
boundary audit, and preserves the v1 validation CSV byte-for-byte.

All TWCS candidate labels remain AI-assisted weak labels pending human approval.
This builder does not create gold labels or modify v1/v2 data or checkpoints.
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

RETAIN_RECOMMENDATIONS = {
    "retain_as_ai_weak_label_candidate_pending_human_approval",
    "retain_weak_candidate_with_review_note",
    "retain_weak_candidate_with_urgency_review",
    "retain_weak_candidate",
}
HOLD_RECOMMENDATIONS = {
    "hold_pending_review",
    "hold_pending_context",
    "hold_pending_scope_review",
    "hold_pending_specialist_review",
}
REQUIRED_CANDIDATE_FIELDS = {
    "ticket_id",
    "conversation_id",
    "text",
    "v1_split",
    "intent_candidate_v2",
    "urgency_candidate_v2",
    "intent_training_candidate_eligible_v2",
    "urgency_training_candidate_eligible_v2",
    "revision_disposition_v2",
    "human_approval_status_v2",
    "training_use_recommendation_v1",
    "boundary_audit_status_v1",
    "boundary_audit_provenance_v1",
}
REQUIRED_DATASET_FIELDS = {
    "record_id",
    "source_dataset",
    "text",
    "text_sha256",
    "intent_label",
    "intent_id",
    "urgency_label",
    "urgency_id",
    "group_id",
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

    expected_train_hash = base_manifest.get("csv_sha256", {}).get("train")
    expected_validation_hash = base_manifest.get("csv_sha256", {}).get("validation")
    if expected_train_hash and sha256_file(train_path) != expected_train_hash:
        raise ValueError("Base v1 train CSV SHA-256 does not match its manifest")
    if expected_validation_hash and sha256_file(validation_path) != expected_validation_hash:
        raise ValueError("Base v1 validation CSV SHA-256 does not match its manifest")

    base_train_rows, train_fields = read_csv(train_path)
    validation_rows, validation_fields = read_csv(validation_path)
    candidate_rows, candidate_fields = read_csv(candidate_pool)

    missing_candidate_fields = REQUIRED_CANDIDATE_FIELDS - set(candidate_fields)
    if missing_candidate_fields:
        raise ValueError(f"Candidate pool missing required columns: {sorted(missing_candidate_fields)}")
    if not REQUIRED_DATASET_FIELDS.issubset(train_fields) or not REQUIRED_DATASET_FIELDS.issubset(validation_fields):
        raise ValueError("Base v1 train/validation files do not match the expected multitask schema")
    if len(candidate_rows) != 79:
        raise ValueError(f"Expected the 79-row boundary-retained v3 pool; found {len(candidate_rows)}")

    candidate_by_record_id: dict[str, dict[str, str]] = {}
    recommendation_counts: Counter[str] = Counter()
    boundary_status_counts: Counter[str] = Counter()
    candidate_intent_counts: Counter[str] = Counter()
    candidate_urgency_counts: Counter[str] = Counter()

    for row_number, candidate in enumerate(candidate_rows, start=2):
        recommendation = (candidate.get("training_use_recommendation_v1") or "").strip()
        if recommendation not in RETAIN_RECOMMENDATIONS:
            if recommendation in HOLD_RECOMMENDATIONS:
                raise ValueError(
                    f"Held candidate found in v3 training pool at row {row_number}: {recommendation}"
                )
            raise ValueError(
                f"Unexpected boundary-audit recommendation {recommendation!r} at row {row_number}"
            )
        recommendation_counts[recommendation] += 1
        boundary_status_counts[(candidate.get("boundary_audit_status_v1") or "").strip() or "missing"] += 1

        if (candidate.get("v1_split") or "").strip() != "train":
            raise ValueError(f"Candidate row {row_number} is not from the locked v1 train split")
        if (candidate.get("revision_disposition_v2") or "").strip() != "train_candidate_ai_weak_label_only":
            raise ValueError(f"Candidate row {row_number} has an unexpected revision disposition")
        if (candidate.get("human_approval_status_v2") or "").strip().casefold() != "pending":
            raise ValueError(f"Candidate row {row_number} is not marked as pending human approval")
        if (candidate.get("scope_candidate_v2") or "").strip() != "in_scope_candidate":
            raise ValueError(f"Candidate row {row_number} is not an in-scope candidate")
        if not as_bool(candidate["intent_training_candidate_eligible_v2"], field="intent_training_candidate_eligible_v2", row_number=row_number):
            raise ValueError(f"Candidate row {row_number} is not eligible for weak-label intent training")

        ticket_id = (candidate.get("ticket_id") or "").strip()
        conversation_id = (candidate.get("conversation_id") or "").strip()
        text = (candidate.get("text") or "").strip()
        intent = (candidate.get("intent_candidate_v2") or "").strip()
        if not all((ticket_id, conversation_id, text)):
            raise ValueError(f"Candidate row {row_number} is missing an ID or text")
        if intent not in INTENT_TO_ID:
            raise ValueError(f"Invalid candidate intent {intent!r} at row {row_number}")

        record_id = stable_id("twcs-ticket", ticket_id)
        if record_id in candidate_by_record_id:
            raise ValueError(f"Duplicate TWCS candidate ticket: {ticket_id}")
        candidate_by_record_id[record_id] = candidate
        candidate_intent_counts[intent] += 1

        urgency_eligible = as_bool(
            candidate["urgency_training_candidate_eligible_v2"],
            field="urgency_training_candidate_eligible_v2",
            row_number=row_number,
        )
        urgency = (candidate.get("urgency_candidate_v2") or "").strip()
        if urgency_eligible:
            if urgency not in URGENCY_TO_ID or urgency == "critical":
                raise ValueError(f"Invalid or unsupported urgency candidate {urgency!r} at row {row_number}")
            candidate_urgency_counts[urgency] += 1
        elif urgency:
            raise ValueError(f"Ineligible urgency candidate must be blank at row {row_number}")

    if len(candidate_by_record_id) != 79:
        raise ValueError("Candidate IDs were not unique or all 79 rows were not mapped")

    v1_train_by_id = {row["record_id"]: row for row in base_train_rows}
    if len(v1_train_by_id) != len(base_train_rows):
        raise ValueError("Duplicate record_id values in v1 train partition")
    v1_validation_ids = {row["record_id"] for row in validation_rows}
    candidate_ids = set(candidate_by_record_id)
    if candidate_ids & v1_validation_ids:
        raise ValueError("A v1 validation record was included in the v3 training candidate pool")

    missing_from_v1_train = candidate_ids - set(v1_train_by_id)
    if missing_from_v1_train:
        raise ValueError(
            f"{len(missing_from_v1_train)} candidate records do not match existing v1 training records; "
            "check ticket IDs and source file versions"
        )

    output_train: list[dict[str, Any]] = []
    base_twcs_train_count = 0
    for base_row in base_train_rows:
        row = dict(base_row)
        if (row["source_dataset"] or "").strip().casefold() != "twcs":
            output_train.append(row)
            continue

        base_twcs_train_count += 1
        candidate = candidate_by_record_id.get(row["record_id"])
        if candidate is None:
            continue

        if (candidate["text"] or "").strip() != (row["text"] or "").strip():
            raise ValueError(f"TWCS text mismatch for record {row['record_id']}; refusing to join candidate labels")
        expected_group = stable_id("twcs-conversation", candidate["conversation_id"].strip())
        if expected_group != row["group_id"]:
            raise ValueError(f"TWCS conversation group mismatch for record {row['record_id']}")

        intent = candidate["intent_candidate_v2"].strip()
        row["intent_label"] = intent
        row["intent_id"] = INTENT_TO_ID[intent]
        row["intent_label_status"] = "ai_weak_label_boundary_screened_v3_pending_human_approval"

        urgency_eligible = as_bool(
            candidate["urgency_training_candidate_eligible_v2"],
            field="urgency_training_candidate_eligible_v2",
            row_number=2,
        )
        urgency = (candidate.get("urgency_candidate_v2") or "").strip()
        if urgency_eligible:
            row["urgency_label"] = urgency
            row["urgency_id"] = URGENCY_TO_ID[urgency]
            row["urgency_label_status"] = "ai_weak_label_boundary_screened_v3_pending_human_approval"
        else:
            row["urgency_label"] = ""
            row["urgency_id"] = -100
            row["urgency_label_status"] = "missing_or_ambiguous_candidate_masked_v3"

        output_train.append(row)

    if len(output_train) != len(base_train_rows) - base_twcs_train_count + 79:
        raise ValueError("Unexpected v3 training row count after candidate application")
    if not validation_rows:
        raise ValueError("v3 validation partition must be non-empty")

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    temp_dir = Path(tempfile.mkdtemp(prefix=output_dir.name + ".tmp.", dir=output_dir.parent))
    try:
        write_csv(temp_dir / "train.csv", output_train, train_fields)
        shutil.copy2(validation_path, temp_dir / "validation.csv")

        train_ids = [row["record_id"] for row in output_train]
        validation_ids = [row["record_id"] for row in validation_rows]
        if len(train_ids) != len(set(train_ids)) or len(validation_ids) != len(set(validation_ids)):
            raise ValueError("Duplicate record IDs found in v3 train or validation partition")
        if set(train_ids) & set(validation_ids):
            raise ValueError("Record ID leakage between v3 train and validation")
        train_hashes = {row["text_sha256"] for row in output_train}
        validation_hashes = {row["text_sha256"] for row in validation_rows}
        overlap = train_hashes & validation_hashes
        if overlap:
            raise ValueError(f"Text hash leakage detected between v3 train and validation: {len(overlap)}")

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

        omitted_twcs_rows = base_twcs_train_count - len(candidate_by_record_id)
        manifest = {
            "schema_version": "1.0",
            "experiment": "experimental_multitask_distilbert_v3_twcs_boundary_screened_weak_labels",
            "experimental_only": True,
            "label_activation_status": "not_approved_for_production_training",
            "official_banking77_test_split_loaded": False,
            "seed": base_manifest.get("seed", 42),
            "baseline": {
                "data_dir": str(base_data_dir),
                "manifest_sha256": sha256_file(manifest_path),
                "v1_train_rows": len(base_train_rows),
                "v1_validation_rows": len(validation_rows),
                "v1_validation_csv_sha256": sha256_file(validation_path),
            },
            "candidate_pool": {
                "path": str(candidate_pool),
                "sha256": sha256_file(candidate_pool),
                "rows_applied": len(candidate_by_record_id),
                "rows_held_by_boundary_audit_before_pool_creation": 18,
                "provenance": "AI-assisted boundary-screened weak-label candidates; human approval pending",
                "training_use_recommendation_counts": dict(recommendation_counts),
                "boundary_audit_status_counts": dict(boundary_status_counts),
                "intent_counts": dict(candidate_intent_counts),
                "urgency_counts": dict(candidate_urgency_counts),
                "urgency_masked_rows": sum(
                    1 for row in candidate_rows
                    if not as_bool(row["urgency_training_candidate_eligible_v2"], field="urgency_training_candidate_eligible_v2", row_number=2)
                ),
            },
            "boundary_audit_policy": {
                "accepted_recommendations": sorted(RETAIN_RECOMMENDATIONS),
                "excluded_recommendations": sorted(HOLD_RECOMMENDATIONS),
                "original_audit_pool_rows": 97,
                "retained_rows": len(candidate_rows),
                "held_rows": 18,
                "human_approval_status": "pending_for_all_rows",
                "audit_is_human_adjudication": False,
            },
            "validation_policy": {
                "copied_byte_for_byte_from_v1": True,
                "sha256_matches_v1": sha256_file(temp_dir / "validation.csv") == sha256_file(validation_path),
                "ai_revision_candidates_applied_to_validation": False,
                "note": "The original v1 validation split is frozen; its TWCS labels are first-pass pilot annotations, not gold truth.",
            },
            "rows": {
                "train": len(output_train),
                "validation": len(validation_rows),
                "v1_twcs_train_rows": base_twcs_train_count,
                "v3_twcs_train_candidates_applied": len(candidate_by_record_id),
                "v1_twcs_train_rows_omitted_not_in_retained_pool": omitted_twcs_rows,
                "v2_candidate_rows_held_after_boundary_audit": 18,
                "v1_twcs_rows_not_in_original_97_row_candidate_pool": omitted_twcs_rows - 18,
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
                "twcs_intent": "AI-assisted boundary-screened revision candidates; all human approval pending",
                "twcs_urgency": "AI-assisted candidate urgency labels for eligible rows only; ambiguous targets masked; all human approval pending",
            },
            "warnings": [
                "All TWCS v3 labels are AI-assisted weak labels, not human-adjudicated ground truth.",
                "18 of the 97 v2 candidate rows were excluded by the text-only boundary audit; 12 other v1 TWCS training rows were outside the original 97-row candidate pool.",
                "The v1 validation partition is retained byte-for-byte; its 28 TWCS first-pass labels are not a gold benchmark.",
                "Critical urgency has no training labels and is not learned or validated.",
                "This experiment changes the TWCS training candidate set only; training sampler, architecture and hyperparameters should remain unchanged for a controlled comparison.",
            ],
        }
        (temp_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        os.replace(temp_dir, output_dir)
    except Exception:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise

    print(json.dumps(manifest, indent=2))
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-data-dir", type=Path, default=Path("data/processed/multitask_distilbert_v1"))
    parser.add_argument("--twcs-candidate-pool", type=Path, default=Path("data/interim/twcs_revision_candidate_v3_train_pool.csv"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/processed/multitask_distilbert_v3"))
    args = parser.parse_args()
    build_dataset(args.base_data_dir, args.twcs_candidate_pool, args.out_dir)


if __name__ == "__main__":
    main()
