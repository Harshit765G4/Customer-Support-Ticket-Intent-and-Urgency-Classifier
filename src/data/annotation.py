"""
Assisted human annotation workflow.

Features:
- Export independent annotation workbooks.
- Export a reproducible second-annotator subset.
- Keep AI suggestions separate from human labels.
- Merge human annotations safely.
- Import AI suggestions with provenance.
"""

from __future__ import annotations

import argparse
import csv
import json
import random

from pathlib import Path

from src.data.label_schema import INTENTS, URGENCIES, parse_secondary_intents


# ============================================================
# CONSTANTS
# ============================================================

MASTER_REQUIRED = {
    "ticket_id",
    "conversation_id",
    "text",
}

ANNOTATION_GUIDELINE_VERSION = "2.0.0"

WORKBOOK_FIELDS = [
    "ticket_id",
    "annotation_guideline_version",
    "conversation_id",
    "text",
    "intent",
    "secondary_intents",
    "secondary_intent_notes",
    "urgency",
    "intent_confidence",
    "urgency_confidence",
    "annotation_status",
    "annotation_notes",
]

SUGGESTION_FIELDS = [
    "ticket_id",
    "text",
    "suggested_intent",
    "suggested_urgency",
    "rationale",
    "model",
    "prompt_version",
]

ANNOTATION_STATUSES = {
    "pending",
    "completed",
    "needs_context",
    "out_of_scope",
}


# ============================================================
# CSV UTILITIES
# ============================================================

def read_csv(path: Path) -> tuple[list[dict], list[str]]:
    if not path.exists():
        raise FileNotFoundError(path)

    with path.open(
        "r",
        newline="",
        encoding="utf-8-sig",
    ) as handle:

        reader = csv.DictReader(handle)

        if not reader.fieldnames:
            raise ValueError(f"CSV has no header: {path}")

        return list(reader), list(reader.fieldnames)


def write_csv(
    path: Path,
    rows: list[dict],
    fields: list[str],
) -> None:

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as handle:

        writer = csv.DictWriter(
            handle,
            fieldnames=fields,
            extrasaction="raise",
        )

        writer.writeheader()
        writer.writerows(rows)


def validate_master(rows: list[dict]) -> dict[str, dict]:

    if not rows:
        raise ValueError("Master annotation dataset is empty")

    missing = MASTER_REQUIRED - set(rows[0])

    if missing:
        raise ValueError(
            f"Master file missing fields: {sorted(missing)}"
        )

    indexed = {}

    for row in rows:
        ticket_id = row["ticket_id"].strip()

        if not ticket_id:
            raise ValueError("Empty ticket_id found")

        if ticket_id in indexed:
            raise ValueError(
                f"Duplicate ticket_id: {ticket_id}"
            )

        if not row["conversation_id"].strip():
            raise ValueError(
                f"Missing conversation ID: {ticket_id}"
            )

        if not row["text"].strip():
            raise ValueError(
                f"Empty ticket text: {ticket_id}"
            )

        indexed[ticket_id] = row

    return indexed


def validate_confidence(value: str, field: str) -> None:

    if not value.strip():
        return

    try:
        score = float(value)
    except ValueError as exc:
        raise ValueError(
            f"{field} must be a number between 0 and 1"
        ) from exc

    if not 0 <= score <= 1:
        raise ValueError(
            f"{field} must be between 0 and 1"
        )


# ============================================================
# EXPORT BLIND ANNOTATION WORKBOOKS
# ============================================================

def export_workbooks(
    input_path: Path,
    output_dir: Path,
    annotator2_size: int = 50,
    seed: int = 42,
) -> dict:
    """
    Export:

    1. Annotator 1 workbook containing all tickets.
    2. Annotator 2 workbook containing a random subset.
    3. Separate AI suggestion template.

    Human annotation workbooks never contain AI predictions.
    """

    if annotator2_size < 0:
        raise ValueError("annotator2_size cannot be negative")

    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(
            f"Output directory is not empty: {output_dir}. "
            "Use a new versioned directory to protect existing annotations."
        )

    rows, fields = read_csv(input_path)
    master = validate_master(rows)

    rng = random.Random(seed)

    annotator1_rows = list(rows)

    sample_size = min(
        annotator2_size,
        len(rows),
    )

    annotator2_rows = rng.sample(
        rows,
        sample_size,
    )

    def build_workbook_record(row: dict) -> dict:

        return {
            "ticket_id": row["ticket_id"],
            "annotation_guideline_version": ANNOTATION_GUIDELINE_VERSION,
            "conversation_id": row["conversation_id"],
            "text": row["text"],
            "intent": "",
            "secondary_intents": "",
            "secondary_intent_notes": "",
            "urgency": "",
            "intent_confidence": "",
            "urgency_confidence": "",
            "annotation_status": "pending",
            "annotation_notes": "",
        }

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    write_csv(
        output_dir / "annotator_1.csv",
        [
            build_workbook_record(row)
            for row in annotator1_rows
        ],
        WORKBOOK_FIELDS,
    )

    write_csv(
        output_dir / "annotator_2.csv",
        [
            build_workbook_record(row)
            for row in annotator2_rows
        ],
        WORKBOOK_FIELDS,
    )

    # AI suggestion template is separate.
    # Never share it with annotators before independent annotation.
    suggestion_rows = [
        {
            "ticket_id": row["ticket_id"],
            "text": row["text"],
            "suggested_intent": "",
            "suggested_urgency": "",
            "rationale": "",
            "model": "",
            "prompt_version": "",
        }
        for row in rows
    ]

    write_csv(
        output_dir / "ai_suggestions_template.csv",
        suggestion_rows,
        SUGGESTION_FIELDS,
    )

    protocol = """
SUPPORTIQ ANNOTATION PROTOCOL — GUIDELINES 2.0.0
=================================================

Primary intent — choose exactly one:
- billing
- technical
- complaint
- general

Secondary intents — choose zero or more additional labels:
- Separate from the primary intent; do not repeat it.
- Use only for distinct issues independently supported by the message.
- Separate labels with | (example: billing|technical).
- Do not repeat labels or include empty entries.
- Provide a short evidence-based secondary_intent_notes explanation when used.
- Leave secondary_intents and secondary_intent_notes blank when there is no
  distinct additional support need.

Urgency — choose one independently of intent:
- low
- medium
- high
- critical
- Anger, capitals, "urgent", "ASAP" or "immediately" alone do not raise urgency.
- Critical requires evidence of active/ongoing compromise or financial harm.
- If evidence is insufficient, record uncertainty and use needs_context when
  the urgency decision cannot be made reliably.

Scope:
- in_scope: supported customer-support request covered by the four intents.
- out_of_scope: outside the supported taxonomy; do not force a fifth intent.
- needs_context: evidence is incomplete or ambiguous.

Safety:
- Security/fraud concerns (account compromise, lost/stolen card or device,
  phishing, suspected fraud, identity theft, unauthorised financial activity)
  must be sent to human review independently of the primary intent.
- Do not force an out-of-taxonomy security/fraud case into the four intents.
- Preserve the safety concern in annotation_notes/review flags.

Workflow:
1. Annotate independently before seeing another reviewer's labels or AI output.
2. Assign the primary intent and urgency from message evidence.
3. Add secondary intents only for distinct additional support needs.
4. Use annotation_notes for the primary decision rationale and uncertainty.
5. Use completed only when BOTH primary intent and urgency are assigned.
6. Use needs_context when available text is insufficient.
7. Use out_of_scope when the request does not fit the supported taxonomy.
8. Do not invent labels or consequences.

IMPORTANT:
- This workbook was exported under annotation guideline version 2.0.0.
- Do not change the guideline version or source identifiers.
- Do not use the AI suggestion file during independent annotation.
- Do not enter customer names, account numbers, passwords, OTPs or other PII
  in notes.
- Preserve ticket_id, conversation_id and original text exactly.
"""

    (output_dir / "ANNOTATION_PROTOCOL.md").write_text(
        protocol.strip() + "\n",
        encoding="utf-8",
    )

    report = {
        "input": str(input_path),
        "output_directory": str(output_dir),
        "total_tickets": len(rows),
        "annotator_1_tickets": len(annotator1_rows),
        "annotator_2_tickets": len(annotator2_rows),
        "random_seed": seed,
        "annotation_guideline_version": ANNOTATION_GUIDELINE_VERSION,
        "taxonomy_intents": sorted(INTENTS),
        "taxonomy_urgencies": list(URGENCIES),
        "ai_suggestions_generated": False,
        "ai_suggestions_template_created": True,
        "human_workbooks_blind": True,
    }

    (output_dir / "export_manifest.json").write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8",
    )

    return report


# ============================================================
# HUMAN WORKBOOK VALIDATION
# ============================================================

def load_human_workbook(
    path: Path,
    master: dict[str, dict],
    require_full_coverage: bool = False,
) -> dict[str, dict]:

    rows, fields = read_csv(path)

    required = {
        "ticket_id",
        "conversation_id",
        "text",
        "intent",
        "urgency",
        "annotation_status",
    }

    missing = required - set(fields)

    if missing:
        raise ValueError(
            f"{path} missing columns: {sorted(missing)}"
        )

    indexed = {}

    for row in rows:

        ticket_id = row["ticket_id"].strip()

        if ticket_id in indexed:
            raise ValueError(
                f"Duplicate ticket in {path}: {ticket_id}"
            )

        if ticket_id not in master:
            raise ValueError(
                f"Unknown ticket_id in {path}: {ticket_id}"
            )

        original = master[ticket_id]

        if row["conversation_id"] != original["conversation_id"]:
            raise ValueError(
                f"Conversation ID changed for {ticket_id}"
            )

        if row["text"] != original["text"]:
            raise ValueError(
                f"Ticket text changed for {ticket_id}"
            )

        intent = row["intent"].strip()
        urgency = row["urgency"].strip()
        status = row["annotation_status"].strip()

        if status not in ANNOTATION_STATUSES:
            raise ValueError(
                f"Invalid annotation status for {ticket_id}: {status}"
            )

        if status == "completed":

            if intent not in INTENTS:
                raise ValueError(
                    f"Invalid intent for {ticket_id}: {intent}"
                )

            if urgency not in URGENCIES:
                raise ValueError(
                    f"Invalid urgency for {ticket_id}: {urgency}"
                )

            try:
                secondary = parse_secondary_intents(
                    row.get("secondary_intents", ""), primary_intent=intent
                )
            except ValueError as exc:
                raise ValueError(f"Invalid secondary intents for {ticket_id}: {exc}") from exc

            guideline_version = row.get("annotation_guideline_version", "").strip()
            if guideline_version == ANNOTATION_GUIDELINE_VERSION:
                if not row.get("annotation_notes", "").strip():
                    raise ValueError(
                        f"{ticket_id}: annotation_notes rationale is required "
                        f"under guideline {ANNOTATION_GUIDELINE_VERSION}"
                    )
                if secondary and not row.get("secondary_intent_notes", "").strip():
                    raise ValueError(
                        f"{ticket_id}: secondary_intent_notes are required "
                        "when secondary intents are assigned"
                    )

        elif intent or urgency or row.get("secondary_intents", "").strip():

            raise ValueError(
                f"{ticket_id}: labels must be blank unless "
                "annotation_status is completed"
            )

        validate_confidence(
            row.get("intent_confidence", ""),
            "intent_confidence",
        )

        validate_confidence(
            row.get("urgency_confidence", ""),
            "urgency_confidence",
        )

        indexed[ticket_id] = row

    if require_full_coverage and set(indexed) != set(master):
        missing_ids = set(master) - set(indexed)
        extra_ids = set(indexed) - set(master)

        raise ValueError(
            f"Annotator 1 coverage mismatch. "
            f"Missing={len(missing_ids)}, extra={len(extra_ids)}"
        )

    return indexed


# ============================================================
# MERGE HUMAN ANNOTATIONS
# ============================================================

def merge_human_annotations(
    input_path: Path,
    annotator1_path: Path,
    output_path: Path,
    annotator2_path: Path | None = None,
) -> dict:

    if output_path.resolve() == input_path.resolve():
        raise ValueError(
            "Output must not overwrite the original annotation queue"
        )

    if output_path.exists():
        raise FileExistsError(
            f"Refusing to overwrite {output_path}"
        )

    rows, fields = read_csv(input_path)
    master = validate_master(rows)

    workbook1 = load_human_workbook(
        annotator1_path,
        master,
        require_full_coverage=True,
    )

    workbook2 = {}

    if annotator2_path:
        workbook2 = load_human_workbook(
            annotator2_path,
            master,
            require_full_coverage=False,
        )

    extra_fields = []

    for number in (1, 2):
        extra_fields.extend([
            f"secondary_intents_annotator_{number}",
            f"secondary_intent_notes_annotator_{number}",
            f"annotation_guideline_version_annotator_{number}",
            f"intent_annotator_{number}_confidence",
            f"urgency_annotator_{number}_confidence",
            f"annotation_status_annotator_{number}",
            f"annotator_{number}_notes",
        ])

    for field in extra_fields:
        if field not in fields:
            fields.append(field)

    by_id = {
        row["ticket_id"]: row
        for row in rows
    }

    def apply_workbook(
        workbook: dict[str, dict],
        number: int,
    ) -> None:

        for ticket_id, annotation in workbook.items():

            master_row = by_id[ticket_id]
            version_field = f"annotation_guideline_version_annotator_{number}"
            version_value = (
                annotation.get("annotation_guideline_version", "").strip()
                or "not_recorded_legacy"
            )
            previous_version = master_row.get(version_field, "").strip()
            if previous_version and previous_version != version_value:
                raise ValueError(
                    f"Refusing to overwrite conflicting {version_field} "
                    f"for {ticket_id}"
                )
            master_row[version_field] = version_value

            if annotation["annotation_status"] == "completed":

                mappings = {
                    f"intent_annotator_{number}": annotation["intent"],
                    f"urgency_annotator_{number}": annotation["urgency"],
                    f"secondary_intents_annotator_{number}": annotation.get("secondary_intents", "").strip(),
                    f"secondary_intent_notes_annotator_{number}": annotation.get("secondary_intent_notes", ""),
                    f"intent_annotator_{number}_confidence":
                        annotation.get("intent_confidence", ""),
                    f"urgency_annotator_{number}_confidence":
                        annotation.get("urgency_confidence", ""),
                }

                for target, value in mappings.items():

                    previous = master_row.get(target, "").strip()

                    if previous and previous != value:
                        raise ValueError(
                            f"Refusing to overwrite conflicting "
                            f"{target} for {ticket_id}"
                        )

                    master_row[target] = value

            status_field = (
                f"annotation_status_annotator_{number}"
            )

            master_row[status_field] = (
                annotation["annotation_status"]
            )

            master_row[f"annotator_{number}_notes"] = (
                annotation.get("annotation_notes", "")
            )

    apply_workbook(workbook1, 1)

    if workbook2:
        apply_workbook(workbook2, 2)

    # Recalculate overall status.
    for row in rows:

        i1 = row.get("intent_annotator_1", "").strip()
        u1 = row.get("urgency_annotator_1", "").strip()

        i2 = row.get("intent_annotator_2", "").strip()
        u2 = row.get("urgency_annotator_2", "").strip()

        s1 = row.get("annotation_status_annotator_1", "")
        s2 = row.get("annotation_status_annotator_2", "")

        adjudicated = (
            row.get("adjudicated_intent", "").strip()
            and row.get("adjudicated_urgency", "").strip()
        )

        if adjudicated:
            status = "adjudicated"

        elif s1 in {"needs_context", "out_of_scope"} or \
             s2 in {"needs_context", "out_of_scope"}:
            status = "review_required"

        elif i1 and u1 and i2 and u2:

            if i1 == i2 and u1 == u2:
                status = "double_annotated_agreement"
            else:
                status = "needs_adjudication"

        elif i1 and u1:
            status = "annotator_1_complete"

        elif i2 and u2:
            status = "annotator_2_complete"

        else:
            status = "unlabelled"

        row["annotation_status"] = status

    write_csv(
        output_path,
        rows,
        fields,
    )

    report = {
        "input": str(input_path),
        "output": str(output_path),
        "annotator_1_completed": sum(
            bool(r.get("intent_annotator_1", "").strip())
            for r in rows
        ),
        "annotator_2_completed": sum(
            bool(r.get("intent_annotator_2", "").strip())
            for r in rows
        ),
        "annotator_2_coverage": len(workbook2),
        "ai_suggestions_used_as_labels": False,
        "annotation_guideline_version": ANNOTATION_GUIDELINE_VERSION,
        "status_counts": {},
    }

    for row in rows:
        status = row["annotation_status"]
        report["status_counts"][status] = (
            report["status_counts"].get(status, 0) + 1
        )

    output_path.with_suffix(".audit.json").write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8",
    )

    return report


# ============================================================
# IMPORT AI SUGGESTIONS SEPARATELY
# ============================================================

def import_ai_suggestions(
    input_path: Path,
    suggestions_path: Path,
    output_path: Path,
) -> dict:

    if output_path.resolve() == input_path.resolve():
        raise ValueError(
            "AI suggestions output cannot overwrite its input"
        )

    if output_path.exists():
        raise FileExistsError(
            f"Refusing to overwrite {output_path}"
        )

    rows, fields = read_csv(input_path)
    master = validate_master(rows)

    suggestions, suggestion_fields = read_csv(
        suggestions_path
    )

    required = set(SUGGESTION_FIELDS)
    missing = required - set(suggestion_fields)

    if missing:
        raise ValueError(
            f"Suggestion file missing fields: {sorted(missing)}"
        )

    targets = {
        "ai_assist_intent",
        "ai_assist_urgency",
        "ai_assist_rationale",
        "ai_assist_model",
        "ai_assist_prompt_version",
    }

    for field in sorted(targets):
        if field not in fields:
            fields.append(field)

    by_id = {
        row["ticket_id"]: row
        for row in rows
    }

    seen = set()
    imported = 0

    for suggestion in suggestions:

        ticket_id = suggestion["ticket_id"].strip()

        if ticket_id in seen:
            raise ValueError(
                f"Duplicate suggestion for {ticket_id}"
            )

        seen.add(ticket_id)

        if ticket_id not in master:
            raise ValueError(
                f"Unknown ticket ID in suggestions: {ticket_id}"
            )

        row = by_id[ticket_id]

        if suggestion["text"] != row["text"]:
            raise ValueError(
                f"Suggestion text mismatch for {ticket_id}"
            )

        intent = suggestion["suggested_intent"].strip()
        urgency = suggestion["suggested_urgency"].strip()

        if bool(intent) != bool(urgency):
            raise ValueError(
                f"Both intent and urgency suggestions "
                f"must be supplied together for {ticket_id}"
            )

        if intent and intent not in INTENTS:
            raise ValueError(
                f"Invalid suggested intent for {ticket_id}: {intent}"
            )

        if urgency and urgency not in URGENCIES:
            raise ValueError(
                f"Invalid suggested urgency for {ticket_id}: {urgency}"
            )

        model = suggestion["model"].strip()
        prompt_version = suggestion["prompt_version"].strip()

        if intent and (not model or not prompt_version):
            raise ValueError(
                f"Model and prompt version required for {ticket_id}"
            )

        mapping = {
            "ai_assist_intent": intent,
            "ai_assist_urgency": urgency,
            "ai_assist_rationale": suggestion["rationale"],
            "ai_assist_model": model,
            "ai_assist_prompt_version": prompt_version,
        }

        for target, value in mapping.items():

            previous = row.get(target, "").strip()

            if previous and previous != value:
                raise ValueError(
                    f"Refusing to overwrite existing AI field "
                    f"{target} for {ticket_id}"
                )

            row[target] = value

        if intent:
            imported += 1

    write_csv(
        output_path,
        rows,
        fields,
    )

    report = {
        "input": str(input_path),
        "suggestions_file": str(suggestions_path),
        "output": str(output_path),
        "suggestion_rows": len(suggestions),
        "predictions_imported": imported,
        "ai_predictions_are_gold": False,
    }

    output_path.with_suffix(".audit.json").write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8",
    )

    return report


# ============================================================
# CLI
# ============================================================

def main() -> None:

    parser = argparse.ArgumentParser(
        description=__doc__
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
    )

    # Export command.
    export_parser = subparsers.add_parser(
        "export-workbooks"
    )

    export_parser.add_argument("input", type=Path)

    export_parser.add_argument(
        "--out-dir",
        type=Path,
        required=True,
    )

    export_parser.add_argument(
        "--annotator2-size",
        type=int,
        default=50,
    )

    export_parser.add_argument(
        "--seed",
        type=int,
        default=42,
    )

    # Human merge command.
    merge_parser = subparsers.add_parser(
        "merge-human"
    )

    merge_parser.add_argument("input", type=Path)

    merge_parser.add_argument(
        "--annotator1",
        type=Path,
        required=True,
    )

    merge_parser.add_argument(
        "--annotator2",
        type=Path,
        default=None,
    )

    merge_parser.add_argument(
        "--out",
        type=Path,
        required=True,
    )

    # AI import command.
    ai_parser = subparsers.add_parser(
        "import-suggestions"
    )

    ai_parser.add_argument("input", type=Path)

    ai_parser.add_argument(
        "--suggestions",
        type=Path,
        required=True,
    )

    ai_parser.add_argument(
        "--out",
        type=Path,
        required=True,
    )

    args = parser.parse_args()

    if args.command == "export-workbooks":

        result = export_workbooks(
            args.input,
            args.out_dir,
            args.annotator2_size,
            args.seed,
        )

    elif args.command == "merge-human":

        result = merge_human_annotations(
            args.input,
            args.annotator1,
            args.out,
            args.annotator2,
        )

    else:

        result = import_ai_suggestions(
            args.input,
            args.suggestions,
            args.out,
        )

    print(
        json.dumps(
            result,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
