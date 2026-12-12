
"""Validate adjudicated annotations and export only in-scope gold-human records."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from src.data.validate_annotations import audit
from src.data.label_schema import parse_secondary_intents

OUTPUT_FIELDS = [
    "ticket_id",
    "conversation_id",
    "text",
    "intent",
    "secondary_intents",
    "urgency",
    "source",
    "label_quality",
]


def finalize(input_path: Path, output_path: Path) -> dict:
    input_resolved = input_path.resolve()
    output_resolved = output_path.resolve()
    audit_resolved = output_path.with_suffix(".audit.json").resolve()

    if input_resolved in {output_resolved, audit_resolved}:
        raise ValueError(
            "Input file cannot be the same as the gold output "
            "or its audit report."
        )
    # Require a completed scope decision for every input row.
    report = audit(input_path, require_adjudicated=True)

    if not report["valid"]:
        raise ValueError(
            "Annotation audit failed; fix errors before gold export"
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

    output_path.parent.mkdir(parents=True, exist_ok=True)

    rows_exported = 0
    excluded_out_of_scope = 0
    excluded_needs_context = 0

    with input_path.open(
        "r", newline="", encoding="utf-8-sig"
    ) as source:
        reader = csv.DictReader(source)

        missing = required_fields - set(reader.fieldnames or [])
        if missing:
            raise ValueError(
                f"Missing required fields: {sorted(missing)}"
            )

        with output_path.open(
            "w", newline="", encoding="utf-8"
        ) as target:
            writer = csv.DictWriter(
                target,
                fieldnames=OUTPUT_FIELDS,
            )
            writer.writeheader()

            for row in reader:
                scope = (row.get("adjudicated_scope") or "").strip()

                if scope == "out_of_scope":
                    excluded_out_of_scope += 1
                    continue

                if scope == "needs_context":
                    excluded_needs_context += 1
                    continue

                if scope != "in_scope":
                    raise ValueError(
                        f"Invalid or pending scope decision for ticket: "
                        f"{row.get('ticket_id')}"
                    )

                intent = (row.get("adjudicated_intent") or "").strip()
                urgency = (row.get("adjudicated_urgency") or "").strip()
                secondary_intents = (row.get("adjudicated_secondary_intents") or "").strip()

                if not intent or not urgency:
                    raise ValueError(
                        f"Incomplete adjudication for ticket: "
                        f"{row.get('ticket_id')}"
                    )
                try:
                    parse_secondary_intents(secondary_intents, primary_intent=intent)
                except ValueError as exc:
                    raise ValueError(
                        f"Invalid adjudicated secondary intents for "
                        f"{row.get('ticket_id')}: {exc}"
                    ) from exc

                writer.writerow({
                    "ticket_id": (row.get("ticket_id") or "").strip(),
                    "conversation_id": (
                        row.get("conversation_id") or ""
                    ).strip(),
                    "text": (row.get("text") or "").strip(),
                    "intent": intent,
                    "secondary_intents": secondary_intents,
                    "urgency": urgency,
                    "source": (
                        row.get("source") or
                        "Customer Support on Twitter (Kaggle thoughtvector)"
                    ),
                    "label_quality": "gold_human",
                })

                rows_exported += 1

    result = {
        "input": str(input_path),
        "output": str(output_path),
        "rows_input": (
            rows_exported
            + excluded_out_of_scope
            + excluded_needs_context
        ),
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

    audit_path = output_path.with_suffix(".audit.json")
    audit_path.write_text(
        json.dumps(result, indent=2) + "\n",
        encoding="utf-8",
    )

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    print(json.dumps(finalize(args.input, args.out), indent=2))


if __name__ == "__main__":
    main()
