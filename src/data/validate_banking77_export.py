"""Validate a Banking77 mapping audit export before experimental splitting.

This validator deliberately enforces the current candidate-only policy:
canonical intent labels and training eligibility must remain blank/false.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

from src.data.common import text_sha256
from src.data.label_mapping import DEFAULT_CONFIG_PATH, load_mapping_config, map_source_intent

REQUIRED_COLUMNS = {
    "record_id",
    "source_dataset",
    "source_version",
    "text",
    "intent",
    "intent_candidate",
    "intent_experimental_candidate",
    "intent_mapping_status",
    "mapping_version",
    "urgency",
    "urgency_mapping_status",
    "training_eligible",
    "source_split",
    "masked_text_sha256",
    "source_label",
}


def validate_export(
    csv_path: Path | str,
    audit_path: Path | str | None = None,
    mapping_config_path: Path | str = DEFAULT_CONFIG_PATH,
) -> dict[str, Any]:
    """Validate row-level integrity and mapping provenance for an export."""
    csv_path = Path(csv_path)
    audit_path = Path(audit_path) if audit_path else csv_path.with_suffix(".audit.json")

    if not csv_path.is_file():
        raise FileNotFoundError(f"Banking77 export not found: {csv_path}")
    if not audit_path.is_file():
        raise FileNotFoundError(f"Banking77 audit JSON not found: {audit_path}")

    config = load_mapping_config(mapping_config_path)
    source = config["sources"].get("banking77")
    if not isinstance(source, dict):
        raise ValueError("Mapping configuration has no Banking77 source section.")

    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    expected_version = source.get("mapping_version")

    if audit.get("mapping_version") != expected_version:
        raise ValueError(
            "Audit mapping version does not match the active Banking77 mapping: "
            f"audit={audit.get('mapping_version')!r}, expected={expected_version!r}."
        )
    if audit.get("activation_status") != "not_approved_for_training":
        raise ValueError("Expected activation_status=not_approved_for_training.")
    if config.get("activation_status") != "not_approved_for_training":
        raise ValueError("Active mapping config is not in candidate-only mode.")
    if audit.get("loaded_split") != "train":
        raise ValueError("Banking77 export must be derived from the upstream train split only.")
    if audit.get("official_test_split_loaded") is not False:
        raise ValueError("Official Banking77 test split must remain unopened at this stage.")

    if audit.get("training_eligible_rows") != 0:
        raise ValueError("Audit must report zero training-eligible Banking77 rows.")

    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = set(reader.fieldnames or [])
        missing_columns = sorted(REQUIRED_COLUMNS - fieldnames)
        if missing_columns:
            raise ValueError(f"Export is missing required columns: {missing_columns}")
        rows = list(reader)

    if len(rows) != audit.get("rows_exported"):
        raise ValueError(
            "CSV row count does not match audit rows_exported: "
            f"csv={len(rows)}, audit={audit.get('rows_exported')!r}."
        )

    label_results = {
        label: map_source_intent("banking77", label, mapping_config_path)
        for label in (set(source.get("candidates", {})) | set(source.get("excluded", {})))
    }
    row_ids: set[str] = set()
    text_hashes: set[str] = set()
    status_counts: Counter[str] = Counter()
    experimental_intent_counts: Counter[str] = Counter()
    experimental_enabled = audit.get("experimental_candidate_label_use_enabled") is True

    for row_number, row in enumerate(rows, start=2):
        record_id = row.get("record_id", "")
        if not record_id or record_id in row_ids:
            raise ValueError(f"Missing or duplicate record_id at CSV row {row_number}.")
        row_ids.add(record_id)

        if row.get("source_dataset") != "banking77":
            raise ValueError(f"Unexpected source_dataset at CSV row {row_number}.")
        if row.get("source_split") != "train_only":
            raise ValueError(f"Unexpected source_split at CSV row {row_number}.")
        if row.get("source_version") != str(audit.get("revision")):
            raise ValueError(f"Source revision mismatch at CSV row {row_number}.")
        if row.get("mapping_version") != expected_version:
            raise ValueError(f"Mapping version mismatch at CSV row {row_number}.")
        if not row.get("text", "").strip():
            raise ValueError(f"Empty text at CSV row {row_number}.")

        digest = row.get("masked_text_sha256", "")
        if not digest or digest in text_hashes:
            raise ValueError(f"Missing or duplicate masked-text hash at CSV row {row_number}.")
        text_hashes.add(digest)
        if digest != text_sha256(row["text"]):
            raise ValueError(f"Masked-text hash mismatch at CSV row {row_number}.")

        source_label = row.get("source_label", "")
        expected = label_results.get(source_label)
        if expected is None:
            raise ValueError(f"Unknown Banking77 source label at CSV row {row_number}: {source_label!r}.")

        status = expected["mapping_status"]
        expected_candidate = expected["canonical_intent"] or ""
        expected_experimental = (
            expected_candidate
            if experimental_enabled and status == "candidate_provisional"
            else ""
        )

        if row.get("intent_mapping_status") != status:
            raise ValueError(f"Mapping status mismatch at CSV row {row_number}.")
        if row.get("intent_candidate", "") != expected_candidate:
            raise ValueError(f"Candidate intent mismatch at CSV row {row_number}.")
        if row.get("intent_experimental_candidate", "") != expected_experimental:
            raise ValueError(f"Experimental candidate mismatch at CSV row {row_number}.")
        if row.get("intent", "") != "":
            raise ValueError(f"Unapproved canonical intent must remain blank at CSV row {row_number}.")
        if row.get("training_eligible", "").lower() != "false":
            raise ValueError(f"training_eligible must remain false at CSV row {row_number}.")
        if row.get("urgency", "") != "":
            raise ValueError(f"Banking77 urgency must remain blank at CSV row {row_number}.")
        if row.get("urgency_mapping_status") != "not_provided":
            raise ValueError(f"Unexpected urgency mapping status at CSV row {row_number}.")

        status_counts[status] += 1
        if expected_experimental:
            experimental_intent_counts[expected_experimental] += 1

    audit_status_counts = audit.get("mapping_status_counts", {})
    if dict(sorted(status_counts.items())) != dict(sorted(audit_status_counts.items())):
        raise ValueError(
            "Row-level mapping status counts do not match audit JSON: "
            f"rows={dict(status_counts)}, audit={audit_status_counts}."
        )
    if sum(experimental_intent_counts.values()) != audit.get("experimental_candidate_rows"):
        raise ValueError("Experimental candidate row count does not match audit JSON.")
    audit_experimental_counts = audit.get("experimental_candidate_intent_counts", {})
    if dict(sorted(experimental_intent_counts.items())) != dict(sorted(audit_experimental_counts.items())):
        raise ValueError("Experimental candidate class counts do not match audit JSON.")

    return {
        "valid": True,
        "csv_path": str(csv_path),
        "audit_path": str(audit_path),
        "rows_validated": len(rows),
        "mapping_version": expected_version,
        "mapping_status_counts": dict(sorted(status_counts.items())),
        "experimental_candidate_labels_enabled": experimental_enabled,
        "experimental_candidate_rows": sum(
            bool(row.get("intent_experimental_candidate", "")) for row in rows
        ),
        "training_eligible_rows": 0,
        "official_test_split_loaded": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="Banking77 audit export CSV")
    parser.add_argument("--audit", type=Path, default=None, help="Audit JSON (defaults beside CSV)")
    parser.add_argument(
        "--mapping-config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
        help="Source-label mapping YAML",
    )
    args = parser.parse_args()

    result = validate_export(args.csv, args.audit, args.mapping_config)
    print(json.dumps(result, indent=2))
    print("\nBanking77 export validation passed.")


if __name__ == "__main__":
    main()
