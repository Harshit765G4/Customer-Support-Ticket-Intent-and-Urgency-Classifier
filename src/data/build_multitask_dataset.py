"""Build an experimental, source-aware dataset for multi-task DistilBERT.

Banking77 contributes candidate intent labels only. The TWCS first-pass
annotation file contributes four-way intent and observed urgency labels.
The official Banking77 test split is never read by this builder.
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

from sklearn.model_selection import StratifiedGroupKFold

from src.data.common import mask_pii, stable_id, text_sha256
from src.data.label_schema import INTENTS, URGENCIES

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BANKING_TRAIN = ROOT / "data/processed/banking77_experimental_split_v1/train.csv"
DEFAULT_BANKING_VALIDATION = ROOT / "data/processed/banking77_experimental_split_v1/validation.csv"
DEFAULT_TWCS_ANNOTATIONS = ROOT / "data/interim/annotator_1_final.csv"
DEFAULT_OUTPUT = ROOT / "data/processed/multitask_distilbert_v1"

INTENT_ORDER = ("billing", "technical", "complaint", "general")
URGENCY_ORDER = ("low", "medium", "high", "critical")
INTENT_TO_ID = {label: index for index, label in enumerate(INTENT_ORDER)}
URGENCY_TO_ID = {label: index for index, label in enumerate(URGENCY_ORDER)}

OUTPUT_FIELDS = [
    "record_id",
    "source_dataset",
    "source_version",
    "split",
    "text",
    "text_sha256",
    "intent_label",
    "intent_id",
    "urgency_label",
    "urgency_id",
    "intent_label_status",
    "urgency_label_status",
    "group_id",
    "pii_categories_masked",
]


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        raise FileNotFoundError(f"Required input file not found: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _banking_rows(path: Path, split: str) -> list[dict[str, Any]]:
    rows = _read_csv(path)
    output: list[dict[str, Any]] = []
    for index, row in enumerate(rows):
        text = (row.get("text") or "").strip()
        label = (row.get("intent_experimental_candidate") or "").strip()
        if not text:
            raise ValueError(f"Empty Banking77 text at row {index + 2} in {path}")
        if label not in INTENT_TO_ID:
            raise ValueError(f"Invalid Banking77 candidate intent {label!r} at row {index + 2}")
        if (row.get("intent") or "").strip():
            raise ValueError("Banking77 canonical intent must remain blank in candidate experiment data")
        if (row.get("training_eligible") or "").strip().casefold() != "false":
            raise ValueError("Banking77 candidate rows must keep training_eligible=false")
        if (row.get("intent_mapping_status") or "").strip() != "candidate_provisional":
            raise ValueError("Only candidate_provisional Banking77 rows may enter this experiment")

        masked, categories = mask_pii(text)
        record_id = (row.get("record_id") or "").strip()
        if not record_id:
            raise ValueError("Banking77 row is missing record_id")
        split_group = (row.get("split_group_id") or record_id).strip()
        output.append({
            "record_id": record_id,
            "source_dataset": "banking77",
            "source_version": (row.get("source_version") or "banking77-pinned-source").strip(),
            "split": split,
            "text": masked,
            "text_sha256": text_sha256(masked),
            "intent_label": label,
            "intent_id": INTENT_TO_ID[label],
            "urgency_label": "",
            "urgency_id": -100,
            "intent_label_status": "candidate_provisional_experimental",
            "urgency_label_status": "not_provided",
            "group_id": stable_id("banking77-group", split_group),
            "pii_categories_masked": ";".join(categories),
        })
    return output


def _twcs_rows(path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows = _read_csv(path)
    completed: list[dict[str, Any]] = []
    status_counts = Counter((row.get("annotation_status") or "").strip() or "missing" for row in rows)
    for index, row in enumerate(rows):
        if (row.get("annotation_status") or "").strip() != "completed":
            continue
        text = (row.get("text") or "").strip()
        intent = (row.get("intent") or "").strip()
        urgency = (row.get("urgency") or "").strip()
        ticket_id = (row.get("ticket_id") or "").strip()
        conversation_id = (row.get("conversation_id") or "").strip()
        if not all((text, ticket_id, conversation_id)):
            raise ValueError(f"Completed TWCS annotation missing text/ticket_id/conversation_id at row {index + 2}")
        if intent not in INTENT_TO_ID:
            raise ValueError(f"Invalid TWCS intent {intent!r} for ticket at row {index + 2}")
        if urgency not in URGENCY_TO_ID:
            raise ValueError(f"Invalid TWCS urgency {urgency!r} for ticket at row {index + 2}")
        masked, categories = mask_pii(text)
        if not masked:
            raise ValueError(f"TWCS text became empty after PII masking at row {index + 2}")
        completed.append({
            "record_id": stable_id("twcs-ticket", ticket_id),
            "source_dataset": "twcs",
            "source_version": "twcs-pilot-first-pass-annotation",
            "text": masked,
            "text_sha256": text_sha256(masked),
            "intent_label": intent,
            "intent_id": INTENT_TO_ID[intent],
            "urgency_label": urgency,
            "urgency_id": URGENCY_TO_ID[urgency],
            "intent_label_status": "first_pass_annotated_experimental",
            "urgency_label_status": "first_pass_annotated_experimental",
            "group_id": stable_id("twcs-conversation", conversation_id),
            "pii_categories_masked": ";".join(categories),
        })
    if not completed:
        raise ValueError("No completed TWCS rows with valid intent and urgency labels were found")
    return completed, {
        "input_rows": len(rows),
        "annotation_status_counts": dict(status_counts),
        "completed_rows_used": len(completed),
        "intent_counts": dict(Counter(row["intent_label"] for row in completed)),
        "urgency_counts": dict(Counter(row["urgency_label"] for row in completed)),
        "unique_conversation_groups": len({row["group_id"] for row in completed}),
    }


def _deduplicate_partition(rows: list[dict[str, Any]], split: str) -> tuple[list[dict[str, Any]], int]:
    by_hash: dict[str, dict[str, Any]] = {}
    output: list[dict[str, Any]] = []
    removed = 0
    for row in rows:
        key = row["text_sha256"]
        previous = by_hash.get(key)
        if previous is None:
            by_hash[key] = row
            output.append(row)
            continue
        if (previous["intent_label"], previous["urgency_label"]) != (row["intent_label"], row["urgency_label"]):
            raise ValueError(
                f"Conflicting labels for duplicate masked text inside {split}: "
                f"{previous['record_id']} vs {row['record_id']}"
            )
        removed += 1
    return output, removed


def _write_rows(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def build_dataset(
    banking_train: Path,
    banking_validation: Path,
    twcs_annotations: Path,
    output_dir: Path,
    *,
    seed: int = 42,
    validation_folds: int = 5,
) -> dict[str, Any]:
    if output_dir.exists():
        raise FileExistsError(f"Output directory already exists (write-once): {output_dir}")
    if validation_folds < 2:
        raise ValueError("validation_folds must be at least 2")

    banking_train_rows = _banking_rows(banking_train, "train")
    banking_validation_rows = _banking_rows(banking_validation, "validation")
    twcs_rows, twcs_summary = _twcs_rows(twcs_annotations)

    if len({row["group_id"] for row in banking_train_rows}) != len(banking_train_rows):
        raise ValueError("Banking77 train split contains repeated split_group_id values")
    if len({row["group_id"] for row in banking_validation_rows}) != len(banking_validation_rows):
        raise ValueError("Banking77 validation split contains repeated split_group_id values")

    twcs_intents = [row["intent_label"] for row in twcs_rows]
    twcs_groups = [row["group_id"] for row in twcs_rows]
    group_counts = Counter(twcs_groups)
    min_groups_per_intent = min(Counter(twcs_intents).values())
    unique_groups = len(set(twcs_groups))
    folds = min(validation_folds, min_groups_per_intent, unique_groups)
    if folds < 2:
        raise ValueError("Not enough TWCS groups per intent to create a grouped validation split")

    splitter = StratifiedGroupKFold(n_splits=folds, shuffle=True, random_state=seed)
    indices = list(splitter.split([row["text"] for row in twcs_rows], twcs_intents, twcs_groups))
    twcs_train_idx, twcs_validation_idx = indices[0]
    twcs_train_rows = [{**twcs_rows[i], "split": "train"} for i in twcs_train_idx]
    twcs_validation_rows = [{**twcs_rows[i], "split": "validation"} for i in twcs_validation_idx]

    if {row["group_id"] for row in twcs_train_rows} & {row["group_id"] for row in twcs_validation_rows}:
        raise ValueError("TWCS conversation leakage detected between train and validation")

    train_rows = banking_train_rows + twcs_train_rows
    validation_rows = banking_validation_rows + twcs_validation_rows
    train_rows, train_duplicates_removed = _deduplicate_partition(train_rows, "train")
    validation_rows, validation_duplicates_removed = _deduplicate_partition(validation_rows, "validation")
    train_hashes = {row["text_sha256"] for row in train_rows}
    validation_hashes = {row["text_sha256"] for row in validation_rows}
    overlap = train_hashes & validation_hashes
    if overlap:
        raise ValueError(f"Exact/normalized text leakage detected across splits: {len(overlap)} shared text hashes")

    for row in train_rows + validation_rows:
        if row["intent_label"] not in INTENTS:
            raise ValueError(f"Unexpected intent label: {row['intent_label']}")
        if row["urgency_id"] != -100 and row["urgency_label"] not in URGENCIES:
            raise ValueError(f"Unexpected urgency label: {row['urgency_label']}")

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    temp_dir = Path(tempfile.mkdtemp(prefix=output_dir.name + ".tmp.", dir=output_dir.parent))
    try:
        _write_rows(temp_dir / "train.csv", train_rows)
        _write_rows(temp_dir / "validation.csv", validation_rows)
        intent_train_counts = Counter(row["intent_label"] for row in train_rows)
        intent_validation_counts = Counter(row["intent_label"] for row in validation_rows)
        urgency_train_counts = Counter(row["urgency_label"] for row in train_rows if row["urgency_id"] != -100)
        urgency_validation_counts = Counter(row["urgency_label"] for row in validation_rows if row["urgency_id"] != -100)
        manifest = {
            "schema_version": "1.0",
            "experiment": "experimental_source_harmonized_multitask_distilbert",
            "experimental_only": True,
            "label_activation_status": "not_approved_for_production_training",
            "official_banking77_test_split_loaded": False,
            "seed": seed,
            "twcs_group_split": {"method": "StratifiedGroupKFold", "folds": folds, "selected_fold": 0},
            "csv_sha256": {
                "train": _sha256(temp_dir / "train.csv"),
                "validation": _sha256(temp_dir / "validation.csv"),
            },
            "input_files": {
                "banking77_train": {"path": str(banking_train), "sha256": _sha256(banking_train), "rows": len(banking_train_rows)},
                "banking77_validation": {"path": str(banking_validation), "sha256": _sha256(banking_validation), "rows": len(banking_validation_rows)},
                "twcs_annotations": {"path": str(twcs_annotations), "sha256": _sha256(twcs_annotations)},
            },
            "twcs": twcs_summary,
            "rows": {
                "train": len(train_rows),
                "validation": len(validation_rows),
                "train_duplicate_rows_removed": train_duplicates_removed,
                "validation_duplicate_rows_removed": validation_duplicates_removed,
                "cross_split_text_hash_overlap": 0,
            },
            "intent_order": list(INTENT_ORDER),
            "urgency_order": list(URGENCY_ORDER),
            "intent_train_counts": dict(intent_train_counts),
            "intent_validation_counts": dict(intent_validation_counts),
            "urgency_train_counts": dict(urgency_train_counts),
            "urgency_validation_counts": dict(urgency_validation_counts),
            "missing_intent_classes_in_train": sorted(set(INTENT_ORDER) - set(intent_train_counts)),
            "missing_urgency_classes_in_train": sorted(set(URGENCY_ORDER) - set(urgency_train_counts)),
            "urgency_masking": {"banking77_rows": "urgency_id=-100 (no source urgency labels)", "loss": "ignore missing labels independently of intent loss"},
            "provenance": {
                "banking77_intent": "provisional candidate source mapping; not human-adjudicated gold",
                "twcs_intent_and_urgency": "first-pass pilot annotations; experimental and not gold",
            },
            "privacy": {
                "pii_masking": "src.data.common.mask_pii applied before export",
                "warning": "Pattern masking is not certified de-identification; manual review is still required before external sharing.",
            },
            "notes": [
                "Banking77 contributes billing/general/technical intent only; it contains no complaint class and no urgency labels.",
                "TWCS pilot annotations provide complaint examples and low/medium/high urgency, but no critical urgency examples.",
                "This dataset is for experimental model development only and must not be described as gold or production-approved.",
                "Evaluate metrics separately by source because Banking77 and TWCS have different domains and label provenance.",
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
    parser.add_argument("--banking-train", type=Path, default=DEFAULT_BANKING_TRAIN)
    parser.add_argument("--banking-validation", type=Path, default=DEFAULT_BANKING_VALIDATION)
    parser.add_argument("--twcs-annotations", type=Path, default=DEFAULT_TWCS_ANNOTATIONS)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--validation-folds", type=int, default=5)
    args = parser.parse_args()
    build_dataset(args.banking_train, args.banking_validation, args.twcs_annotations, args.out_dir, seed=args.seed, validation_folds=args.validation_folds)


if __name__ == "__main__":
    main()
