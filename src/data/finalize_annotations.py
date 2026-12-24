
"""Validate adjudicated annotations and export only in-scope gold-human records."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from src.data.label_schema import parse_secondary_intents
from src.data.validate_annotations import audit


OUTPUT_FIELDS = [
    "ticket_id",
    "conversation_id",
    "text",
    "intent",
    "secondary_intents",
    "urgency",
    "source",
    "label_quality",
    "annotation_guideline_version_annotator_1",
    "annotation_guideline_version_annotator_2",
    "annotator_1_notes",
    "annotator_2_notes",
    "secondary_intent_notes_annotator_1",
    "secondary_intent_notes_annotator_2",
    "adjudicated_secondary_intent_notes",
]


def finalize(input_path: Path, output_path: Path) -> dict[str, Any]:
    """
    Validate annotations and export adjudicated in-scope records as gold_human.

    Safety guarantees:
    - Input cannot be the same file as either output artifact.
    - Existing gold CSV and audit files are never overwritten.
    - Both output files are created exclusively.
    - If writing either artifact fails, files created by this invocation
      are removed on a best-effort basis.
    - Only adjudicated in-scope records are exported.
    - AI-assistance fields are never included in gold targets.
    """

    input_path = Path(input_path)
    output_path = Path(output_path)
    audit_path = output_path.with_suffix(".audit.json")

    input_resolved = input_path.resolve()
    output_resolved = output_path.resolve()
    audit_resolved = audit_path.resolve()

    # Prevent the source file from being used as either output.
    if input_resolved in {output_resolved, audit_resolved}:
        raise ValueError(
            "Input file cannot be the same as the gold output "
            "or its audit report."
        )

    # Create the parent directory.
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Refuse to overwrite existing artifacts.
    # Exclusive creation below also protects against race conditions.
    if output_resolved.exists():
        raise FileExistsError(
            f"Refusing to overwrite gold output: {output_path}"
        )

    if audit_resolved.exists():
        raise FileExistsError(
            f"Refusing to overwrite audit report: {audit_path}"
        )

    # Require completed adjudication for every source row.
    report = audit(input_path, require_adjudicated=True)

    if not report["valid"]:
        raise ValueError(
            "Annotation audit failed; fix errors before gold export."
        )

    required_fields = {
        "ticket_id",
        "conversation_id",
        "text",
        "adjudicated_scope",
        "adjudicated_intent",
        "adjudicated_secondary_intents",
        "adjudicated_urgency",
    }

    # Read and validate all records before creating output files.
    exported_rows: list[dict[str, str]] = []

    excluded_out_of_scope = 0
    excluded_needs_context = 0

    with input_path.open(
        "r",
        newline="",
        encoding="utf-8-sig",
    ) as source:
        reader = csv.DictReader(source)

        missing = required_fields - set(reader.fieldnames or [])

        if missing:
            raise ValueError(
                f"Missing required fields: {sorted(missing)}"
            )

        for row in reader:
            ticket_id = (row.get("ticket_id") or "").strip()
            scope = (row.get("adjudicated_scope") or "").strip()

            # Exclude out-of-scope records.
            if scope == "out_of_scope":
                excluded_out_of_scope += 1
                continue

            # Exclude records requiring additional context.
            if scope == "needs_context":
                excluded_needs_context += 1
                continue

            # Unknown or unresolved scope must never enter gold.
            if scope != "in_scope":
                raise ValueError(
                    f"Invalid or pending scope decision for ticket: "
                    f"{ticket_id}"
                )

            intent = (
                row.get("adjudicated_intent") or ""
            ).strip()

            urgency = (
                row.get("adjudicated_urgency") or ""
            ).strip()

            secondary_intents = (
                row.get("adjudicated_secondary_intents") or ""
            ).strip()
            adjudicated_secondary_notes = (
                row.get("adjudicated_secondary_intent_notes") or ""
            ).strip()

            # Every in-scope record requires adjudicated labels.
            if not intent or not urgency:
                raise ValueError(
                    f"Incomplete adjudication for ticket: {ticket_id}"
                )

            # Validate secondary intents against the primary intent.
            try:
                parse_secondary_intents(
                    secondary_intents,
                    primary_intent=intent,
                )
            except ValueError as exc:
                raise ValueError(
                    f"Invalid adjudicated secondary intents for "
                    f"{ticket_id}: {exc}"
                ) from exc
            if secondary_intents and not adjudicated_secondary_notes:
                raise ValueError(
                    f"Missing adjudicated_secondary_intent_notes for {ticket_id}"
                )

            exported_rows.append({
                "ticket_id": ticket_id,
                "conversation_id": (
                    row.get("conversation_id") or ""
                ).strip(),
                "text": (
                    row.get("text") or ""
                ).strip(),
                "intent": intent,
                "secondary_intents": secondary_intents,
                "urgency": urgency,
                "source": (
                    row.get("source")
                    or "Customer Support on Twitter (Kaggle thoughtvector)"
                ).strip(),
                "label_quality": "gold_human",
                "annotation_guideline_version_annotator_1": (
                    row.get("annotation_guideline_version_annotator_1")
                    or "not_recorded_legacy"
                ).strip(),
                "annotation_guideline_version_annotator_2": (
                    row.get("annotation_guideline_version_annotator_2")
                    or "not_recorded_legacy"
                ).strip(),
                "annotator_1_notes": (
                    row.get("annotator_1_notes") or ""
                ).strip(),
                "annotator_2_notes": (
                    row.get("annotator_2_notes") or ""
                ).strip(),
                "secondary_intent_notes_annotator_1": (
                    row.get("secondary_intent_notes_annotator_1") or ""
                ).strip(),
                "secondary_intent_notes_annotator_2": (
                    row.get("secondary_intent_notes_annotator_2") or ""
                ).strip(),
                "adjudicated_secondary_intent_notes": adjudicated_secondary_notes,
            })

    if not exported_rows:
        raise ValueError(
            "No adjudicated in-scope records available for gold export."
        )

    rows_exported = len(exported_rows)
    rows_input = report["rows"]

    # Ensure export counts agree with the independent audit report.
    if rows_exported != report["adjudicated_rows"]:
        raise ValueError(
            "Export count does not match the annotation audit: "
            f"exported={rows_exported}, "
            f"audited={report['adjudicated_rows']}."
        )

    # Ensure every source row is accounted for.
    accounted_rows = (
        rows_exported
        + excluded_out_of_scope
        + excluded_needs_context
    )

    if rows_input != accounted_rows:
        raise ValueError(
            "Input row accounting mismatch: "
            f"input={rows_input}, accounted={accounted_rows}."
        )

    # Construct the audit report before creating either artifact.
    result: dict[str, Any] = {
        "input": str(input_path),
        "output": str(output_path),
        "rows_input": rows_input,
        "rows_exported": rows_exported,
        "excluded_out_of_scope": excluded_out_of_scope,
        "excluded_needs_context": excluded_needs_context,
        "pending_scope_decisions": report["pending_scope_decisions"],
        "scope_outcome_counts": report["scope_outcome_counts"],
        "label_quality": "gold_human",
        "intent_counts": report["adjudicated_intent_counts"],
        "urgency_counts": report["adjudicated_urgency_counts"],
        "agreement": {
            "intent_cohen_kappa": report["intent_cohen_kappa"],
            "urgency_quadratic_weighted_kappa": (
                report["urgency_quadratic_weighted_kappa"]
            ),
        },
        "ai_assist_fields_excluded_from_gold_target": True,
    }

    # Track only files successfully created by this invocation.
    created_output = False
    created_audit = False

    try:
        # Exclusive mode prevents overwriting an existing CSV.
        with output_path.open(
            "x",
            newline="",
            encoding="utf-8",
        ) as target:
            created_output = True

            writer = csv.DictWriter(
                target,
                fieldnames=OUTPUT_FIELDS,
            )

            writer.writeheader()
            writer.writerows(exported_rows)

        # Exclusive mode also protects the audit report.
        with audit_path.open(
            "x",
            encoding="utf-8",
        ) as handle:
            created_audit = True

            json.dump(
                result,
                handle,
                indent=2,
            )

            handle.write("\n")

    except Exception as exc:
        # Attempt to remove both files independently.
        # Never intentionally delete pre-existing user files.
        cleanup_errors = []

        for created, path in (
            (created_audit, audit_path),
            (created_output, output_path),
        ):
            if created:
                try:
                    path.unlink(missing_ok=True)
                except OSError as cleanup_exc:
                    cleanup_errors.append(
                        f"{path}: {cleanup_exc}"
                    )

        # Preserve the original exception and report cleanup failures.
        if cleanup_errors:
            exc.add_note(
                "Rollback was incomplete. Cleanup errors: "
                + "; ".join(cleanup_errors)
            )

        raise

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        "input",
        type=Path,
        help="Merged annotation CSV containing adjudicated fields.",
    )

    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="Destination path for the gold CSV.",
    )

    args = parser.parse_args()

    result = finalize(
        input_path=args.input,
        output_path=args.out,
    )

    print(
        json.dumps(
            result,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
