"""Create a provenance-preserving Banking77 mapping audit export.

The default execution is a dry-run. Use --apply to write the CSV and audit
JSON. This script does not approve provisional labels or create gold data.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
from collections import Counter
from pathlib import Path
from typing import Any

from src.data.common import mask_pii, text_sha256
from src.data.label_mapping import load_mapping_config, map_source_intent


ROOT = Path(__file__).resolve().parents[2]

# Legacy JSON is used temporarily for pinned dataset metadata only.
LEGACY_METADATA = ROOT / "configs" / "banking77_mapping.json"

DEFAULT_OUT = (
    ROOT
    / "data"
    / "interim"
    / "banking77_train_mapping_audit_v5.csv"
)


def prepare(
    output_path: Path,
    revision: str | None = None,
    apply: bool = False,
    overwrite: bool = False,
    include_experimental_candidate_labels: bool = False,
) -> dict[str, Any]:
    """Prepare a Banking77 mapping audit export.

    Duplicate masked text with the same source label is counted and skipped.
    Duplicate masked text with a different source label raises ValueError so
    that conflicting labels are never silently discarded.
    """
    try:
        from datasets import load_dataset
    except ImportError as exc:
        raise RuntimeError(
            "Install dependencies first: pip install -r requirements.txt"
        ) from exc

    metadata = json.loads(LEGACY_METADATA.read_text(encoding="utf-8"))
    config = load_mapping_config()
    source = config["sources"]["banking77"]

    dataset_name = metadata["source_dataset"]
    source_revision = revision or metadata["source_revision"]
    license_id = metadata["license"]

    text_column = source["text_column"]
    label_column = source["source_label_column"]
    activation_status = config["activation_status"]

    train = load_dataset(
        dataset_name,
        split="train",
        revision=source_revision,
    )

    label_names = train.features[label_column].names
    configured_labels = (
        set(source.get("candidates", {}))
        | set(source.get("excluded", {}))
    )

    if set(label_names) != configured_labels:
        missing = sorted(set(label_names) - configured_labels)
        extra = sorted(configured_labels - set(label_names))
        raise ValueError(
            "Banking77 taxonomy mismatch. "
            f"Missing={missing}; extra={extra}"
        )

    # Resolve each source label once rather than repeatedly loading YAML
    # for every row.
    label_results = {
        label: map_source_intent("banking77", label)
        for label in label_names
    }

    output_columns = [
        "record_id",
        "source_record_id",
        "source_dataset",
        "source_version",
        "license_id",
        "text",
        "language",
        "intent",
        "intent_candidate",
        "intent_experimental_candidate",
        "intent_mapping_status",
        "mapping_rule_id",
        "mapping_version",
        "urgency",
        "urgency_mapping_status",
        "training_eligible",
        "label_provenance",
        "label_quality",
        "source_split",
        "conversation_id",
        "split_group_id",
        "masked_text_sha256",
        "source_label",
    ]

    records: list[dict[str, Any]] = []
    source_label_counts: Counter[str] = Counter()
    mapping_status_counts: Counter[str] = Counter()
    candidate_intent_counts: Counter[str] = Counter()
    pii_mask_counts: Counter[str] = Counter()

    # Store the first source label for each normalized-text digest.
    # This allows same-label duplicates to be skipped while detecting
    # potentially dangerous conflicting-label duplicates.
    seen_hashes: dict[str, str] = {}

    duplicate_rows = 0
    empty_text_rows = 0
    total_rows = 0

    for row_index, row in enumerate(train, start=1):
        total_rows += 1

        source_label = label_names[int(row[label_column])]
        source_label_counts[source_label] += 1

        mapping = label_results[source_label]

        raw_text = row[text_column]
        text, pii_categories = mask_pii(
            "" if raw_text is None else str(raw_text)
        )

        if not text.strip():
            empty_text_rows += 1
            continue

        digest = text_sha256(text)

        if digest in seen_hashes:
            previous_label = seen_hashes[digest]

            if previous_label != source_label:
                raise ValueError(
                    "Conflicting source labels found for identical masked "
                    "text. Export stopped to avoid silently selecting one "
                    "label. "
                    f"previous={previous_label!r}, "
                    f"current={source_label!r}, "
                    f"row_index={row_index}, "
                    f"text_sha256={digest}"
                )

            duplicate_rows += 1
            continue

        seen_hashes[digest] = source_label
        pii_mask_counts.update(pii_categories)

        status = mapping["mapping_status"]
        candidate = mapping["canonical_intent"]
        eligible = bool(mapping["training_eligible"])

        # Never place an unapproved suggestion in the training target.
        approved_intent = candidate if eligible else ""
        experimental_intent = (
            candidate
            if include_experimental_candidate_labels
            and status == "candidate_provisional"
            else ""
        )

        if candidate:
            candidate_intent_counts[candidate] += 1

        mapping_status_counts[status] += 1

        # Banking77 does not expose a native stable row ID here. This
        # deterministic ID is generated from the pinned split's row order.
        record_id = f"banking77_{row_index:06d}"

        if eligible:
            provenance = "approved_source_mapping"
        elif status == "excluded":
            provenance = "source_exclusion"
        elif status in {"needs_review", "candidate_needs_review"}:
            provenance = "source_label_requires_review"
        else:
            provenance = "provisional_source_mapping"

        records.append(
            {
                "record_id": record_id,
                "source_record_id": record_id,
                "source_dataset": "banking77",
                "source_version": source_revision,
                "license_id": license_id,
                "text": text,
                "language": "en",
                "intent": approved_intent,
                "intent_candidate": candidate or "",
                "intent_experimental_candidate": experimental_intent,
                "intent_mapping_status": status,
                "mapping_rule_id": mapping["mapping_rule_id"],
                "mapping_version": mapping["mapping_version"],
                "urgency": "",
                "urgency_mapping_status": (
                    mapping["urgency_mapping_status"]
                ),
                "training_eligible": str(eligible).lower(),
                "label_provenance": provenance,
                "label_quality": status,
                "source_split": "train_only",
                "conversation_id": "",
                "split_group_id": record_id,
                "masked_text_sha256": digest,
                "source_label": source_label,
            }
        )

    output_path = Path(output_path)
    audit_path = output_path.with_suffix(".audit.json")

    audit = {
        "dataset": dataset_name,
        "revision": source_revision,
        "license": license_id,
        "loaded_split": "train",
        "official_test_split_loaded": False,
        "activation_status": activation_status,
        "experimental_candidate_label_use_enabled": (
            include_experimental_candidate_labels
        ),
        "experimental_candidate_label_policy": (
            "candidate_provisional_only_in_separate_column; never approved intent"
        ),
        "mapping_version": source.get("mapping_version", "unknown"),
        "rows_seen": total_rows,
        "rows_exported": len(records),
        "rows_empty_text": empty_text_rows,
        "rows_duplicate_same_label": duplicate_rows,
        "mapping_status_counts": dict(
            sorted(mapping_status_counts.items())
        ),
        "candidate_intent_counts": dict(
            sorted(candidate_intent_counts.items())
        ),
        "experimental_candidate_rows": sum(
            bool(record["intent_experimental_candidate"])
            for record in records
        ),
        "experimental_candidate_intent_counts": dict(sorted(
            Counter(
                record["intent_experimental_candidate"]
                for record in records
                if record["intent_experimental_candidate"]
            ).items()
        )),
        # Counts all source rows before empty-text and duplicate filtering.
        "source_label_counts_all_rows": dict(
            sorted(source_label_counts.items())
        ),
        "training_eligible_rows": sum(
            record["training_eligible"] == "true"
            for record in records
        ),
        "pii_mask_occurrences_by_category": dict(
            sorted(pii_mask_counts.items())
        ),
        "record_id_note": (
            "record_id/source_record_id are generated from the row position "
            "in the pinned Banking77 train split; they are not native source IDs."
        ),
        "output": str(output_path),
        "audit_output": str(audit_path),
        "write_mode": "apply" if apply else "dry_run",
        "rows_duplicate": duplicate_rows,
        "rows_duplicate_same_label": duplicate_rows,
    }

    if not apply:
        print(json.dumps(audit, indent=2))
        print("\nDRY RUN: No files were written.")
        return audit

    output_path.parent.mkdir(parents=True, exist_ok=True)

    if not overwrite and (output_path.exists() or audit_path.exists()):
        raise FileExistsError(
            "Output or audit file already exists. "
            "Choose a new path or pass --overwrite."
        )

    temporary_csv = output_path.with_name(output_path.name + ".tmp")
    temporary_audit = audit_path.with_name(audit_path.name + ".tmp")
    backup_csv = output_path.with_name(output_path.name + ".bak")
    backup_audit = audit_path.with_name(audit_path.name + ".bak")

    # Never replace an existing recovery copy.
    if overwrite and (backup_csv.exists() or backup_audit.exists()):
        raise FileExistsError(
            "A backup file already exists. Inspect or move the existing "
            "backup before running another overwrite."
        )

    # Do not overwrite stale temporary artifacts from an interrupted run.
    if temporary_csv.exists() or temporary_audit.exists():
        raise FileExistsError(
            "A temporary output file already exists. Inspect or remove the "
            "stale .tmp file before retrying."
        )

    audit["write_mode"] = "apply"

    csv_published = False
    audit_published = False
    csv_backed_up = False
    audit_backed_up = False

    try:
        # Prepare both new files before publishing either.
        with temporary_csv.open(
            "w",
            newline="",
            encoding="utf-8",
        ) as handle:
            writer = csv.DictWriter(handle, fieldnames=output_columns)
            writer.writeheader()
            writer.writerows(records)

        temporary_audit.write_text(
            json.dumps(audit, indent=2) + "\n",
            encoding="utf-8",
        )

        # Preserve existing files when overwrite is requested.
        if overwrite:
            if output_path.exists():
                os.replace(output_path, backup_csv)
                csv_backed_up = True

            if audit_path.exists():
                os.replace(audit_path, backup_audit)
                audit_backed_up = True

        os.replace(temporary_csv, output_path)
        csv_published = True

        os.replace(temporary_audit, audit_path)
        audit_published = True

    except Exception:
        # Remove newly published outputs before restoring the previous pair.
        if audit_published:
            audit_path.unlink(missing_ok=True)

        if csv_published:
            output_path.unlink(missing_ok=True)

        if csv_backed_up:
            os.replace(backup_csv, output_path)

        if audit_backed_up:
            os.replace(backup_audit, audit_path)

        raise

    finally:
        temporary_csv.unlink(missing_ok=True)
        temporary_audit.unlink(missing_ok=True)

        # Remove only backups created by this run, and only after both
        # replacement files have been published successfully.
        if csv_published and audit_published:
            if csv_backed_up:
                backup_csv.unlink(missing_ok=True)

            if audit_backed_up:
                backup_audit.unlink(missing_ok=True)

    print(json.dumps(audit, indent=2))
    print("\nBanking77 mapping audit export completed.")
    return audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUT,
    )
    parser.add_argument(
        "--revision",
        type=str,
        default=None,
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write the new CSV and audit JSON.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow replacement of the specified output.",
    )

    parser.add_argument(
        "--include-experimental-candidate-labels",
        action="store_true",
        help=(
            "Write candidate_provisional labels to the separate "
            "intent_experimental_candidate column for exploratory "
            "baselines only. This does not approve labels or set "
            "training_eligible=true."
        ),
    )

    args = parser.parse_args()

    if args.overwrite and not args.apply:
        parser.error("--overwrite requires --apply")

    prepare(
        output_path=args.out,
        revision=args.revision,
        apply=args.apply,
        overwrite=args.overwrite,
        include_experimental_candidate_labels=(
            args.include_experimental_candidate_labels
        ),
    )


if __name__ == "__main__":
    main()
