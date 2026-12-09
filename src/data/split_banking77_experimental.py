"""Create a train/validation split for explicitly opted-in Banking77 experiments.

The official upstream Banking77 test split is never loaded by this module.
Only rows carrying the separate intent_experimental_candidate field are used.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

from sklearn.model_selection import train_test_split

from src.data.validate_banking77_export import validate_export


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_csv(path: Path, rows: list[dict[str, str]], fieldnames: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def split_experimental_export(
    csv_path: Path | str,
    output_dir: Path | str,
    *,
    validation_size: float = 0.2,
    random_seed: int = 42,
) -> dict[str, Any]:
    """Validate then stratify experimental candidates by original source label."""
    csv_path = Path(csv_path)
    output_dir = Path(output_dir)
    audit_path = csv_path.with_suffix(".audit.json")

    if not 0.05 <= validation_size <= 0.5:
        raise ValueError("validation_size must be between 0.05 and 0.5.")
    if output_dir.exists():
        raise FileExistsError(
            f"Output directory already exists; refusing to overwrite: {output_dir}"
        )

    validation = validate_export(csv_path, audit_path)
    if not validation["experimental_candidate_labels_enabled"]:
        raise ValueError(
            "The source export has no explicit experimental candidate labels. "
            "Re-export with --include-experimental-candidate-labels first."
        )

    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = list(reader.fieldnames or [])
        all_rows = list(reader)

    eligible_rows = [
        row for row in all_rows
        if row.get("intent_experimental_candidate", "").strip()
    ]
    if not eligible_rows:
        raise ValueError("No experimental candidate rows are available to split.")

    unexpected_statuses = sorted({
        row["intent_mapping_status"]
        for row in eligible_rows
        if row["intent_mapping_status"] != "candidate_provisional"
    })
    if unexpected_statuses:
        raise ValueError(
            "Only candidate_provisional rows may enter this experimental split; "
            f"found {unexpected_statuses}."
        )

    source_counts = Counter(row["source_label"] for row in eligible_rows)
    too_small = sorted(label for label, count in source_counts.items() if count < 2)
    if too_small:
        raise ValueError(
            "Each source category needs at least two rows for stratification. "
            f"Insufficient categories: {too_small}"
        )

    indices = list(range(len(eligible_rows)))
    train_indices, validation_indices = train_test_split(
        indices,
        test_size=validation_size,
        random_state=random_seed,
        stratify=[row["source_label"] for row in eligible_rows],
    )
    train_rows = [eligible_rows[index] for index in train_indices]
    validation_rows = [eligible_rows[index] for index in validation_indices]

    train_ids = {row["record_id"] for row in train_rows}
    validation_ids = {row["record_id"] for row in validation_rows}
    if train_ids & validation_ids:
        raise RuntimeError("Record ID leakage detected between train and validation.")

    train_hashes = {row["masked_text_sha256"] for row in train_rows}
    validation_hashes = {row["masked_text_sha256"] for row in validation_rows}
    if train_hashes & validation_hashes:
        raise RuntimeError("Exact-text leakage detected between train and validation.")

    train_tmp = output_dir.with_name(output_dir.name + ".tmp")
    if train_tmp.exists():
        raise FileExistsError(f"Stale temporary output exists: {train_tmp}")
    train_tmp.mkdir(parents=True)

    try:
        train_path = train_tmp / "train.csv"
        validation_path = train_tmp / "validation.csv"
        _write_csv(train_path, train_rows, fieldnames)
        _write_csv(validation_path, validation_rows, fieldnames)

        source_train_counts = Counter(row["source_label"] for row in train_rows)
        source_validation_counts = Counter(row["source_label"] for row in validation_rows)
        intent_train_counts = Counter(row["intent_experimental_candidate"] for row in train_rows)
        intent_validation_counts = Counter(
            row["intent_experimental_candidate"] for row in validation_rows
        )

        manifest = {
            "schema_version": "1.0",
            "experiment_type": "banking77_experimental_candidate_baseline",
            "experimental_only": True,
            "activation_status": "not_approved_for_training",
            "training_label_field": "intent_experimental_candidate",
            "mapping_version": validation["mapping_version"],
            "input_csv": str(csv_path),
            "input_csv_sha256": _sha256_file(csv_path),
            "input_audit_json": str(audit_path),
            "input_audit_sha256": _sha256_file(audit_path),
            "upstream_split_used": "train_only",
            "official_test_split_loaded": False,
            "split_method": "stratified_train_test_split_by_original_source_label",
            "validation_size": validation_size,
            "random_seed": random_seed,
            "rows_candidate_eligible": len(eligible_rows),
            "rows_excluded_from_experiment": len(all_rows) - len(eligible_rows),
            "train_rows": len(train_rows),
            "validation_rows": len(validation_rows),
            "train_csv_sha256": _sha256_file(train_path),
            "validation_csv_sha256": _sha256_file(validation_path),
            "train_source_label_counts": dict(sorted(source_train_counts.items())),
            "validation_source_label_counts": dict(sorted(source_validation_counts.items())),
            "train_intent_counts": dict(sorted(intent_train_counts.items())),
            "validation_intent_counts": dict(sorted(intent_validation_counts.items())),
            "warning": (
                "Candidate mappings are not approved or gold labels. These splits "
                "are for exploratory baseline development only and must not be "
                "reported as final performance or used to overwrite canonical labels."
            ),
        }
        (train_tmp / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n",
            encoding="utf-8",
        )
        os.replace(train_tmp, output_dir)
    except Exception:
        shutil.rmtree(train_tmp, ignore_errors=True)
        raise

    print(json.dumps(manifest, indent=2))
    print("\nExperimental Banking77 train/validation split created.")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="Validated Banking77 export CSV")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--validation-size", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    split_experimental_export(
        args.csv,
        args.out_dir,
        validation_size=args.validation_size,
        random_seed=args.seed,
    )


if __name__ == "__main__":
    main()
