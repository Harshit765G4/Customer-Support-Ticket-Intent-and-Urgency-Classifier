
"""Build a validated human adjudication queue from merged annotations.

This module:
- Reads merged human annotation CSV files.
- Validates source records and annotation labels.
- Creates a separate adjudication queue.
- Preserves existing human annotation information.
- Never treats AI predictions as gold labels.
- Never modifies the source annotation CSV.
- Refuses to overwrite existing output files.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import tempfile

from collections import Counter
from pathlib import Path
from typing import Any

from src.data.label_schema import INTENTS, URGENCIES, parse_secondary_intents


ALLOWED_STATUSES = {
    "double_annotated_agreement",
    "needs_adjudication",
    "annotator_1_complete",
    "review_required",
}

ANNOTATOR_FIELDS = {
    1: (
        "intent_annotator_1",
        "urgency_annotator_1",
    ),
    2: (
        "intent_annotator_2",
        "urgency_annotator_2",
    ),
}

ADJUDICATION_FIELDS = {
    "adjudicated_scope",
    "adjudicated_intent",
    "adjudicated_secondary_intents",
    "adjudicated_secondary_intent_notes",
    "adjudicated_urgency",
    "adjudication_status",
    "adjudication_notes",
    "adjudicator_id",
}

REQUIRED_FIELDS = {
    "ticket_id",
    "conversation_id",
    "text",
    "intent_annotator_1",
    "urgency_annotator_1",
    "intent_annotator_2",
    "urgency_annotator_2",
    "annotation_status",
}

OUTPUT_FIELDS = [
    "ticket_id",
    "conversation_id",
    "text",
    "review_bucket",

    "intent_annotator_1",
    "secondary_intents_annotator_1",
    "secondary_intent_notes_annotator_1",
    "urgency_annotator_1",
    "annotation_status_annotator_1",
    "intent_annotator_1_confidence",
    "urgency_annotator_1_confidence",
    "annotator_1_notes",
    "annotation_guideline_version_annotator_1",

    "intent_annotator_2",
    "secondary_intents_annotator_2",
    "secondary_intent_notes_annotator_2",
    "urgency_annotator_2",
    "annotation_status_annotator_2",
    "intent_annotator_2_confidence",
    "urgency_annotator_2_confidence",
    "annotator_2_notes",
    "annotation_guideline_version_annotator_2",

    "adjudicated_scope",
    "adjudicated_intent",
    "adjudicated_secondary_intents",
    "adjudicated_secondary_intent_notes",
    "adjudicated_urgency",
    "adjudication_status",
    "adjudication_notes",
    "adjudicator_id",
]


def sha256_file(path: Path) -> str:
    """Calculate the SHA-256 checksum of a file."""

    digest = hashlib.sha256()

    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def normalize(value: Any) -> str:
    """Normalize a CSV value safely."""

    if value is None:
        return ""

    return str(value).strip()


def validate_paths(
    input_path: Path,
    output_path: Path,
    audit_path: Path,
) -> None:
    """Validate paths and prevent source/output collisions."""

    paths = {
        "input": input_path,
        "CSV output": output_path,
        "audit output": audit_path,
    }

    if len({path for path in paths.values()}) != len(paths):
        raise ValueError(
            "Input, CSV output and audit output must use "
            "three different paths."
        )

    if not input_path.is_file():
        raise FileNotFoundError(
            f"Input annotation file not found: {input_path}"
        )

    if output_path.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing queue: {output_path}"
        )

    if audit_path.exists():
        raise FileExistsError(
            f"Refusing to overwrite existing audit report: {audit_path}"
        )


def read_annotations(input_path: Path) -> tuple[list[dict], list[str]]:
    """Read and validate the annotation CSV structure."""

    with input_path.open(
        "r",
        newline="",
        encoding="utf-8-sig",
    ) as handle:

        reader = csv.DictReader(handle)

        if not reader.fieldnames:
            raise ValueError(
                "Input CSV does not contain a valid header."
            )

        if len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError(
                "Input CSV contains duplicate column names."
            )

        input_fields = list(reader.fieldnames)

        missing = REQUIRED_FIELDS - set(input_fields)

        if missing:
            raise ValueError(
                f"Missing required columns: {sorted(missing)}"
            )

        rows = list(reader)

    if not rows:
        raise ValueError(
            "Merged annotation file is empty."
        )

    return rows, input_fields


def validate_existing_adjudications(
    rows: list[dict],
    input_fields: list[str],
) -> None:
    """Prevent accidental loss of existing adjudication decisions."""

    present_fields = ADJUDICATION_FIELDS.intersection(input_fields)

    if not present_fields:
        return

    for row_number, row in enumerate(rows, start=2):

        existing_values = {
            field: normalize(row.get(field))
            for field in present_fields
        }

        meaningful_values = {
            field: value
            for field, value in existing_values.items()
            if value and value.lower() != "pending"
        }

        if meaningful_values:
            raise ValueError(
                "Existing adjudication information detected "
                f"at CSV row {row_number}: "
                f"{sorted(meaningful_values)}. "
                "Refusing to discard previous human decisions."
            )


def validate_record(
    row: dict,
    row_number: int,
) -> None:
    """Validate an individual annotation record."""

    ticket_id = normalize(row.get("ticket_id"))
    conversation_id = normalize(row.get("conversation_id"))
    text = normalize(row.get("text"))

    if not ticket_id:
        raise ValueError(
            f"Empty ticket_id at CSV row {row_number}."
        )

    if not conversation_id:
        raise ValueError(
            f"Empty conversation_id for ticket {ticket_id}."
        )

    if not text:
        raise ValueError(
            f"Empty ticket text for ticket {ticket_id}."
        )

    status = normalize(row.get("annotation_status"))

    if status not in ALLOWED_STATUSES:
        raise ValueError(
            f"Unexpected annotation_status for {ticket_id}: {status}"
        )

    # Validate annotator labels.
    for annotator, fields in ANNOTATOR_FIELDS.items():

        intent_field, urgency_field = fields

        intent = normalize(row.get(intent_field))
        urgency = normalize(row.get(urgency_field))

        if bool(intent) != bool(urgency):
            raise ValueError(
                f"Incomplete annotation pair for {ticket_id}: "
                f"annotator {annotator} must provide both "
                "intent and urgency, or leave both blank."
            )

        if intent and intent not in INTENTS:
            raise ValueError(
                f"Invalid {intent_field} for {ticket_id}: {intent}"
            )

        try:
            parse_secondary_intents(
                normalize(row.get(f"secondary_intents_annotator_{annotator}")),
                primary_intent=intent,
            )
        except ValueError as exc:
            raise ValueError(
                f"Invalid secondary intents for {ticket_id}, annotator {annotator}: {exc}"
            ) from exc

        if urgency and urgency not in URGENCIES:
            raise ValueError(
                f"Invalid {urgency_field} for {ticket_id}: {urgency}"
            )

        guideline_version = normalize(
            row.get(f"annotation_guideline_version_annotator_{annotator}")
        )
        secondary = normalize(
            row.get(f"secondary_intents_annotator_{annotator}")
        )
        secondary_notes = normalize(
            row.get(f"secondary_intent_notes_annotator_{annotator}")
        )
        annotator_notes = normalize(row.get(f"annotator_{annotator}_notes"))
        if guideline_version == "2.0.0" and intent:
            if not annotator_notes:
                raise ValueError(
                    f"Missing annotation rationale for {ticket_id}, "
                    f"annotator {annotator}, guideline 2.0.0"
                )
            if secondary and not secondary_notes:
                raise ValueError(
                    f"Missing secondary-intent rationale for {ticket_id}, "
                    f"annotator {annotator}, guideline 2.0.0"
                )


def validate_unique_ticket_ids(rows: list[dict]) -> None:
    """Reject empty and duplicate ticket IDs."""

    ids = [
        normalize(row.get("ticket_id"))
        for row in rows
    ]

    if any(not ticket_id for ticket_id in ids):
        raise ValueError(
            "Empty ticket IDs found in source data."
        )

    duplicates = [
        ticket_id
        for ticket_id, count in Counter(ids).items()
        if count > 1
    ]

    if duplicates:
        raise ValueError(
            f"Duplicate ticket IDs found: {duplicates[:10]}"
        )


def build_output_row(row: dict) -> dict:
    """Construct a separate human adjudication queue record."""

    status = normalize(row.get("annotation_status"))

    return {
        "ticket_id": normalize(row.get("ticket_id")),
        "conversation_id": normalize(row.get("conversation_id")),
        "text": normalize(row.get("text")),
        "review_bucket": status,

        "intent_annotator_1": normalize(
            row.get("intent_annotator_1")
        ),
        "secondary_intents_annotator_1": normalize(row.get("secondary_intents_annotator_1")),
        "secondary_intent_notes_annotator_1": normalize(row.get("secondary_intent_notes_annotator_1")),
        "urgency_annotator_1": normalize(
            row.get("urgency_annotator_1")
        ),
        "annotation_status_annotator_1": normalize(
            row.get("annotation_status_annotator_1")
        ),
        "intent_annotator_1_confidence": normalize(
            row.get("intent_annotator_1_confidence")
        ),
        "urgency_annotator_1_confidence": normalize(
            row.get("urgency_annotator_1_confidence")
        ),
        "annotator_1_notes": normalize(
            row.get("annotator_1_notes")
        ),
        "annotation_guideline_version_annotator_1": (
            normalize(row.get("annotation_guideline_version_annotator_1"))
            or "not_recorded_legacy"
        ),

        "intent_annotator_2": normalize(
            row.get("intent_annotator_2")
        ),
        "secondary_intents_annotator_2": normalize(row.get("secondary_intents_annotator_2")),
        "secondary_intent_notes_annotator_2": normalize(row.get("secondary_intent_notes_annotator_2")),
        "urgency_annotator_2": normalize(
            row.get("urgency_annotator_2")
        ),
        "annotation_status_annotator_2": normalize(
            row.get("annotation_status_annotator_2")
        ),
        "intent_annotator_2_confidence": normalize(
            row.get("intent_annotator_2_confidence")
        ),
        "urgency_annotator_2_confidence": normalize(
            row.get("urgency_annotator_2_confidence")
        ),
        "annotator_2_notes": normalize(
            row.get("annotator_2_notes")
        ),
        "annotation_guideline_version_annotator_2": (
            normalize(row.get("annotation_guideline_version_annotator_2"))
            or "not_recorded_legacy"
        ),

        # Scope and gold labels remain pending until human adjudication.
        "adjudicated_scope": "",
        "adjudicated_intent": "",
        "adjudicated_secondary_intents": "",
        "adjudicated_secondary_intent_notes": "",
        "adjudicated_urgency": "",
        "adjudication_status": "pending",
        "adjudication_notes": "",
        "adjudicator_id": "",
    }


def write_csv_temp(
    output_path: Path,
    rows: list[dict],
) -> Path:
    """Write CSV data to a temporary file in the output directory."""

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    fd, temp_name = tempfile.mkstemp(
        prefix=f".{output_path.stem}_",
        suffix=".tmp",
        dir=output_path.parent,
    )

    temp_path = Path(temp_name)

    try:
        with os.fdopen(
            fd,
            "w",
            newline="",
            encoding="utf-8",
        ) as handle:

            writer = csv.DictWriter(
                handle,
                fieldnames=OUTPUT_FIELDS,
                extrasaction="raise",
            )

            writer.writeheader()
            writer.writerows(rows)

            handle.flush()
            os.fsync(handle.fileno())

    except Exception:
        temp_path.unlink(missing_ok=True)
        raise

    return temp_path


def write_json_temp(
    audit_path: Path,
    report: dict,
) -> Path:
    """Write audit JSON to a temporary file."""

    fd, temp_name = tempfile.mkstemp(
        prefix=f".{audit_path.stem}_",
        suffix=".tmp",
        dir=audit_path.parent,
    )

    temp_path = Path(temp_name)

    try:
        with os.fdopen(
            fd,
            "w",
            encoding="utf-8",
        ) as handle:

            json.dump(
                report,
                handle,
                indent=2,
                ensure_ascii=False,
            )

            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())

    except Exception:
        temp_path.unlink(missing_ok=True)
        raise

    return temp_path


def build_queue(
    input_path: Path,
    output_path: Path,
) -> dict:
    """Build a separate validated human adjudication queue."""

    input_path = input_path.expanduser().resolve()
    output_path = output_path.expanduser().resolve()

    audit_path = output_path.with_suffix(".audit.json")

    validate_paths(
        input_path,
        output_path,
        audit_path,
    )

    source_hash = sha256_file(input_path)

    rows, input_fields = read_annotations(input_path)

    validate_existing_adjudications(
        rows,
        input_fields,
    )

    validate_unique_ticket_ids(rows)

    for row_number, row in enumerate(rows, start=2):
        validate_record(row, row_number)

    output_rows = [
        build_output_row(row)
        for row in rows
    ]

    bucket_counts = Counter(
        row["review_bucket"]
        for row in output_rows
    )

    audit_report = {
        "source": str(input_path),
        "output": str(output_path),
        "audit_file": str(audit_path),
        "source_sha256": source_hash,
        "total_tickets": len(output_rows),
        "review_bucket_counts": dict(bucket_counts),
        "adjudicated_rows": 0,
        "pending_adjudication_rows": len(output_rows),
        "pending_scope_decisions": len(output_rows),
        "scope_outcome_counts": {
            "pending": len(output_rows),
        },
        "all_final_labels_blank": True,
        "ai_predictions_used_as_gold": False,
        "source_modified": False,
    }

    csv_temp = None
    audit_temp = None

    try:
        csv_temp = write_csv_temp(
            output_path,
            output_rows,
        )

        audit_temp = write_json_temp(
            audit_path,
            audit_report,
        )

        # Recheck destination paths before publishing.
        if output_path.exists() or audit_path.exists():
            raise FileExistsError(
                "An output file appeared during queue generation. "
                "Refusing to overwrite it."
            )

        # Publish both completed temporary files.
        os.replace(csv_temp, output_path)
        csv_temp = None

        os.replace(audit_temp, audit_path)
        audit_temp = None

    finally:
        if csv_temp is not None:
            csv_temp.unlink(missing_ok=True)

        if audit_temp is not None:
            audit_temp.unlink(missing_ok=True)

    return audit_report


def main() -> None:
    """Command-line entry point."""

    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Path to merged annotation CSV.",
    )

    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="Path for the new adjudication queue CSV.",
    )

    args = parser.parse_args()

    report = build_queue(
        args.input,
        args.out,
    )

    print(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
