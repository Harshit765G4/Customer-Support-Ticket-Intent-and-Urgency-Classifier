
"""Validate human annotation CSV and report inter-annotator agreement."""

from __future__ import annotations

import argparse
import csv
import json

from collections import Counter
from pathlib import Path

from src.data.label_schema import (
    INTENTS,
    URGENCIES,
    SCOPE_OUTCOMES,
    parse_secondary_intents,
)


ROOT = Path(__file__).resolve().parents[2]


def _value(row: dict, column: str) -> str:
    """Safely retrieve and normalize a CSV value."""
    return (row.get(column) or "").strip()


def _cohen_kappa(
    a: list[str],
    b: list[str],
    weights: list[list[float]] | None = None,
    label_order: list[str] | None = None,
) -> float | None:
    """
    Calculate Cohen's kappa or weighted Cohen's kappa.

    The supplied weights represent disagreement:
    0 = perfect agreement
    1 = maximum disagreement

    Returns None when kappa is mathematically undefined,
    including when expected disagreement is zero.
    """

    if len(a) != len(b):
        raise ValueError(
            "Annotator label arrays must have equal length"
        )

    if not a:
        return None

    labels = label_order or sorted(set(a) | set(b))

    if not labels:
        return None

    unexpected = (set(a) | set(b)) - set(labels)

    if unexpected:
        raise ValueError(
            f"Unexpected labels: {sorted(unexpected)}"
        )

    if weights is None:
        weights = [
            [
                0.0 if i == j else 1.0
                for j in range(len(labels))
            ]
            for i in range(len(labels))
        ]

    if len(weights) != len(labels) or any(
        len(row) != len(labels) for row in weights
    ):
        raise ValueError(
            "Weight matrix dimensions must match label count"
        )

    n = len(a)

    observed = {
        label: Counter()
        for label in labels
    }

    for x, y in zip(a, b):
        observed[x][y] += 1

    counts_a = Counter(a)
    counts_b = Counter(b)

    disagreement_observed = 0.0
    disagreement_expected = 0.0

    for i, x in enumerate(labels):
        for j, y in enumerate(labels):

            weight = weights[i][j]

            disagreement_observed += (
                weight * observed[x][y] / n
            )

            disagreement_expected += (
                weight
                * counts_a[x] / n
                * counts_b[y] / n
            )

    if disagreement_expected <= 0:
        return None

    return (
        1.0
        - disagreement_observed / disagreement_expected
    )


def audit(
    path: Path,
    require_adjudicated: bool = False,
) -> dict:
    """
    Validate human annotations and adjudication decisions.

    Validates:
    - Unique ticket IDs.
    - Non-empty ticket text and conversation IDs.
    - Valid intent and urgency categories.
    - Complete annotation pairs.
    - Valid adjudicated scope outcomes.
    - Scope and adjudicated-label consistency.
    - Complete adjudication when required.
    - Independent annotator agreement.

    Scope rules:
    - in_scope: both adjudicated labels are required.
    - out_of_scope: both adjudicated labels must be blank.
    - needs_context: both adjudicated labels must be blank.
    - blank scope: record is still pending.
    """

    with path.open(
        "r",
        newline="",
        encoding="utf-8-sig",
    ) as handle:

        reader = csv.DictReader(handle)

        columns = set(reader.fieldnames or [])
        rows = list(reader)

    if not rows:
        raise ValueError(
            "Annotation file has no data rows"
        )

    required = {
        "ticket_id",
        "text",
        "conversation_id",
        "intent_annotator_1",
        "urgency_annotator_1",
        "adjudicated_scope",
        "adjudicated_intent",
        "adjudicated_urgency",
    }

    missing_columns = sorted(
        required - columns
    )

    if missing_columns:
        raise ValueError(
            f"Missing columns: {missing_columns}"
        )

    seen_ids: set[str] = set()
    errors: list[str] = []

    intent_a: list[str] = []
    intent_b: list[str] = []

    urgency_a: list[str] = []
    urgency_b: list[str] = []

    intent_counts: Counter[str] = Counter()
    urgency_counts: Counter[str] = Counter()
    scope_counts: Counter[str] = Counter()

    adjudicated_count = 0
    pending_scope_count = 0

    # ========================================================
    # VALIDATE EACH ROW
    # ========================================================

    for line, row in enumerate(rows, start=2):

        ticket_id = _value(row, "ticket_id")

        # ----------------------------------------------------
        # Ticket identity
        # ----------------------------------------------------

        if not ticket_id:
            errors.append(
                f"line {line}: missing ticket_id"
            )

        elif ticket_id in seen_ids:
            errors.append(
                f"line {line}: duplicate ticket_id {ticket_id!r}"
            )

        seen_ids.add(ticket_id)

        if not _value(row, "text"):
            errors.append(
                f"line {line}: empty ticket text"
            )

        if not _value(row, "conversation_id"):
            errors.append(
                f"line {line}: missing conversation_id"
            )

        # ----------------------------------------------------
        # Retrieve labels and scope
        # ----------------------------------------------------

        intent1 = _value(row, "intent_annotator_1")
        intent2 = _value(row, "intent_annotator_2")

        urgency1 = _value(row, "urgency_annotator_1")
        urgency2 = _value(row, "urgency_annotator_2")

        adjudicated_scope = _value(
            row,
            "adjudicated_scope",
        )

        adjudicated_intent = _value(
            row,
            "adjudicated_intent",
        )

        adjudicated_urgency = _value(
            row,
            "adjudicated_urgency",
        )
        adjudicated_secondary_intents = _value(
            row, "adjudicated_secondary_intents"
        )
        adjudicated_secondary_notes = _value(
            row, "adjudicated_secondary_intent_notes"
        )

        # ----------------------------------------------------
        # Validate intent categories
        # ----------------------------------------------------

        intent_columns = {
            "intent_annotator_1": intent1,
            "intent_annotator_2": intent2,
            "adjudicated_intent": adjudicated_intent,
        }

        for column, value in intent_columns.items():

            if value and value not in INTENTS:
                errors.append(
                    f"line {line}: invalid {column}={value!r}"
                )

        for column, primary_intent in {
            "secondary_intents_annotator_1": intent1,
            "secondary_intents_annotator_2": intent2,
            "adjudicated_secondary_intents": adjudicated_intent,
        }.items():
            try:
                parse_secondary_intents(_value(row, column), primary_intent=primary_intent)
            except ValueError as exc:
                errors.append(f"line {line}: invalid {column}: {exc}")

        # ----------------------------------------------------
        # Validate urgency categories
        # ----------------------------------------------------

        urgency_columns = {
            "urgency_annotator_1": urgency1,
            "urgency_annotator_2": urgency2,
            "adjudicated_urgency": adjudicated_urgency,
        }

        for column, value in urgency_columns.items():

            if value and value not in URGENCIES:
                errors.append(
                    f"line {line}: invalid {column}={value!r}"
                )

        # ----------------------------------------------------
        # Validate scope outcome
        # ----------------------------------------------------

        if adjudicated_scope and (
            adjudicated_scope not in SCOPE_OUTCOMES
        ):
            errors.append(
                f"line {line}: invalid adjudicated_scope="
                f"{adjudicated_scope!r}"
            )

        if adjudicated_scope:
            scope_counts[adjudicated_scope] += 1
        else:
            pending_scope_count += 1

        # ----------------------------------------------------
        # Check annotation completeness
        # ----------------------------------------------------

        for annotator in (1, 2):

            intent_value = _value(
                row,
                f"intent_annotator_{annotator}",
            )

            urgency_value = _value(
                row,
                f"urgency_annotator_{annotator}",
            )

            if bool(intent_value) != bool(urgency_value):
                errors.append(
                    f"line {line}: annotator {annotator} "
                    "must provide both intent and urgency "
                    "or leave both blank"
                )

        # ----------------------------------------------------
        # Check adjudicated scope and label consistency
        # ----------------------------------------------------

        has_intent = bool(adjudicated_intent)
        has_urgency = bool(adjudicated_urgency)

        if has_intent != has_urgency:
            errors.append(
                f"line {line}: adjudicated intent and urgency "
                "must both be populated or both be blank"
            )

        if adjudicated_scope == "in_scope":

            if not has_intent or not has_urgency:
                errors.append(
                    f"line {line}: in_scope records require "
                    "both adjudicated intent and urgency"
                )

        elif adjudicated_scope in {
            "out_of_scope",
            "needs_context",
        }:

            if has_intent or has_urgency:
                errors.append(
                    f"line {line}: "
                    f"{adjudicated_scope} records must have "
                    "blank adjudicated intent and urgency"
                )
            if _value(row, "adjudicated_secondary_intents"):
                errors.append(
                    f"line {line}: {adjudicated_scope} records must have "
                    "blank adjudicated secondary intents"
                )

        elif not adjudicated_scope:

            if has_intent or has_urgency or _value(row, "adjudicated_secondary_intents"):
                errors.append(
                    f"line {line}: adjudicated labels cannot "
                    "be populated while adjudicated_scope "
                    "is pending"
                )

        # ----------------------------------------------------
        # Require completed scope adjudication when requested
        # ----------------------------------------------------

        if require_adjudicated and not adjudicated_scope:
            errors.append(
                f"line {line}: adjudicated_scope is required"
            )

        # Only in-scope records qualify as gold-labelled rows.
        if require_adjudicated and (
            adjudicated_scope == "in_scope"
            and (
                not adjudicated_intent
                or not adjudicated_urgency
            )
        ):
            errors.append(
                f"line {line}: complete gold labels are required "
                "for in_scope records"
            )

        if adjudicated_scope == "in_scope" and not adjudicated_intent and adjudicated_secondary_intents:
            errors.append(
                f"line {line}: secondary intents require an adjudicated primary intent"
            )
        if adjudicated_secondary_intents and not adjudicated_secondary_notes:
            errors.append(
                f"line {line}: adjudicated_secondary_intent_notes are required "
                "when adjudicated secondary intents are assigned"
            )

        # ----------------------------------------------------
        # Enforce v2 annotation rationale and secondary-label notes.
        # Legacy rows without a guideline-version field remain auditable
        # and are not retroactively treated as v2 annotations.
        # ----------------------------------------------------

        for annotator in (1, 2):
            guideline_version = _value(
                row, f"annotation_guideline_version_annotator_{annotator}"
            )
            annotator_intent = _value(row, f"intent_annotator_{annotator}")
            annotator_notes = _value(row, f"annotator_{annotator}_notes")
            secondary_value = _value(row, f"secondary_intents_annotator_{annotator}")
            secondary_notes = _value(
                row, f"secondary_intent_notes_annotator_{annotator}"
            )
            if guideline_version == "2.0.0" and annotator_intent:
                if not annotator_notes:
                    errors.append(
                        f"line {line}: annotator {annotator} rationale is required "
                        "under guideline 2.0.0"
                    )
                if secondary_value and not secondary_notes:
                    errors.append(
                        f"line {line}: annotator {annotator} secondary-intent "
                        "rationale is required under guideline 2.0.0"
                    )

        # ----------------------------------------------------
        # Collect independent intent agreement pairs
        # ----------------------------------------------------

        if intent1 in INTENTS and intent2 in INTENTS:

            intent_a.append(intent1)
            intent_b.append(intent2)

        # ----------------------------------------------------
        # Collect independent urgency agreement pairs
        # ----------------------------------------------------

        if (
            urgency1 in URGENCIES
            and urgency2 in URGENCIES
        ):

            urgency_a.append(urgency1)
            urgency_b.append(urgency2)

        # ----------------------------------------------------
        # Adjudicated label distributions
        # ----------------------------------------------------

        if (
            adjudicated_scope == "in_scope"
            and adjudicated_intent in INTENTS
            and adjudicated_urgency in URGENCIES
        ):

            adjudicated_count += 1

            intent_counts[adjudicated_intent] += 1
            urgency_counts[adjudicated_urgency] += 1

    # ========================================================
    # CALCULATE AGREEMENT
    # ========================================================

    fixed_intent_labels = sorted(INTENTS)

    intent_weights = [
        [
            0.0 if i == j else 1.0
            for j in range(len(fixed_intent_labels))
        ]
        for i in range(len(fixed_intent_labels))
    ]

    urgency_order = list(URGENCIES)

    # Quadratic disagreement weights for ordinal urgency.
    urgency_weights = [
        [
            ((i - j) / 3) ** 2
            for j in range(len(urgency_order))
        ]
        for i in range(len(urgency_order))
    ]

    intent_kappa = _cohen_kappa(
        intent_a,
        intent_b,
        intent_weights,
        fixed_intent_labels,
    )

    urgency_kappa = _cohen_kappa(
        urgency_a,
        urgency_b,
        urgency_weights,
        urgency_order,
    )

    # ========================================================
    # FINAL REPORT
    # ========================================================

    report = {
        "file": str(path),

        "rows": len(rows),

        "unique_ticket_ids": len(
            seen_ids - {""}
        ),

        "adjudicated_rows": adjudicated_count,

        "pending_scope_decisions": pending_scope_count,

        "scope_outcome_counts": {
            outcome: scope_counts.get(outcome, 0)
            for outcome in sorted(SCOPE_OUTCOMES)
        },

        "adjudicated_intent_counts": dict(
            sorted(intent_counts.items())
        ),

        "adjudicated_urgency_counts": dict(
            sorted(urgency_counts.items())
        ),

        "intent_double_annotated_rows": len(intent_a),

        "urgency_double_annotated_rows": len(urgency_a),

        "intent_cohen_kappa": intent_kappa,

        "urgency_quadratic_weighted_kappa": urgency_kappa,

        "errors": errors,

        "valid": not errors,
    }

    return report


def main() -> None:

    parser = argparse.ArgumentParser(
        description=__doc__
    )

    parser.add_argument(
        "input",
        type=Path,
    )

    parser.add_argument(
        "--require-adjudicated",
        action="store_true",
    )

    parser.add_argument(
        "--out",
        type=Path,
        default=None,
    )

    args = parser.parse_args()

    report = audit(
        args.input,
        args.require_adjudicated,
    )

    rendered = json.dumps(
        report,
        indent=2,
    )

    print(rendered)

    if args.out:

        args.out.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        args.out.write_text(
            rendered + "\n",
            encoding="utf-8",
        )

    if not report["valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
