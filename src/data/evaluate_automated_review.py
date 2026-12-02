
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    """
    Load model review records from a JSONL file.

    Each non-empty line must contain one valid JSON object.
    """
    records: list[dict[str, Any]] = []

    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid JSON on line {line_number}: {exc}"
                ) from exc

            if not isinstance(record, dict):
                raise ValueError(
                    f"Expected a JSON object on line {line_number}"
                )

            records.append(record)

    return records


def normalize(value: Any) -> str | None:
    """
    Normalize a label for comparison.

    Returns None for missing or empty values.
    """
    if value is None:
        return None

    value = str(value).strip().lower()
    return value or None


def is_true(value: Any) -> bool:
    """
    Interpret boolean flags safely.

    Supports:
        True
        "true"
        " TRUE "

    Other values are treated as False.
    """
    if value is True:
        return True

    if isinstance(value, str):
        return value.strip().lower() == "true"

    return False


def is_completed(record: dict[str, Any]) -> bool:
    """Return whether the model completed processing this record."""
    return record.get("model_status") == "completed"


def needs_language_review(record: dict[str, Any]) -> bool:
    """
    Return whether a record requires language review.

    Such records must not participate in ordinary accuracy metrics.
    """
    return is_true(record.get("needs_language_review"))


def is_eligible_for_evaluation(record: dict[str, Any]) -> bool:
    """
    Determine whether a record can participate in accuracy evaluation.

    Eligibility requirements:
        1. Model processing must be completed.
        2. Language review must not be required.
    """
    return (
        is_completed(record)
        and not needs_language_review(record)
    )


def percentage(correct: int, total: int) -> float | None:
    """Calculate percentage safely."""
    if total == 0:
        return None

    return round((correct / total) * 100, 2)


def evaluate_axis(
    records: list[dict[str, Any]],
    human_field: str,
    model_field: str,
) -> dict[str, Any]:
    """
    Evaluate one prediction axis.

    Language-review records are excluded before calculating agreement.

    Records with missing human or model labels are also excluded from
    the scored-record count and reported separately.
    """
    completed_records = [
        record
        for record in records
        if is_completed(record)
    ]

    language_review_excluded = [
        record
        for record in completed_records
        if needs_language_review(record)
    ]

    eligible_records = [
        record
        for record in completed_records
        if not needs_language_review(record)
    ]

    scored: list[dict[str, Any]] = []

    for record in eligible_records:
        human = normalize(record.get(human_field))
        model = normalize(record.get(model_field))

        if human is None or model is None:
            continue

        scored.append({
            "ticket_id": record.get("ticket_id"),
            "human": human,
            "model": model,
            "match": human == model,
            "route": record.get("route"),
        })

    correct = sum(item["match"] for item in scored)

    matrix = defaultdict(Counter)

    for item in scored:
        matrix[item["human"]][item["model"]] += 1

    confusion_matrix = {
        human: dict(sorted(predictions.items()))
        for human, predictions in sorted(matrix.items())
    }

    mismatches = [
        item
        for item in scored
        if not item["match"]
    ]

    return {
        "completed_records": len(completed_records),
        "language_review_excluded_records": len(
            language_review_excluded
        ),
        "eligible_records": len(eligible_records),
        "missing_label_records": (
            len(eligible_records) - len(scored)
        ),
        "scored_records": len(scored),
        "correct": correct,
        "incorrect": len(mismatches),
        "accuracy_percent": percentage(correct, len(scored)),
        "confusion_matrix_human_vs_model": confusion_matrix,
        "mismatches": mismatches,
    }


def evaluate_joint(
    records: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Evaluate joint intent and urgency agreement.

    A record is considered jointly correct only when both labels match.

    Language-review records are excluded from joint evaluation.
    """
    completed_records = [
        record
        for record in records
        if is_completed(record)
    ]

    language_review_excluded = [
        record
        for record in completed_records
        if needs_language_review(record)
    ]

    eligible_records = [
        record
        for record in completed_records
        if not needs_language_review(record)
    ]

    joint_records: list[dict[str, Any]] = []

    for record in eligible_records:
        values = [
            normalize(record.get("annotator_1_intent")),
            normalize(record.get("annotator_1_urgency")),
            normalize(record.get("model_intent")),
            normalize(record.get("model_urgency")),
        ]

        if not all(values):
            continue

        (
            human_intent,
            human_urgency,
            model_intent,
            model_urgency,
        ) = values

        intent_match = human_intent == model_intent
        urgency_match = human_urgency == model_urgency

        joint_records.append({
            "ticket_id": record.get("ticket_id"),
            "intent_match": intent_match,
            "urgency_match": urgency_match,
            "both_match": intent_match and urgency_match,
        })

    joint_correct = sum(
        item["both_match"]
        for item in joint_records
    )

    return {
        "completed_records": len(completed_records),
        "language_review_excluded_records": len(
            language_review_excluded
        ),
        "eligible_records": len(eligible_records),
        "missing_label_records": (
            len(eligible_records) - len(joint_records)
        ),
        "scored_records": len(joint_records),
        "both_labels_correct": joint_correct,
        "at_least_one_label_incorrect": (
            len(joint_records) - joint_correct
        ),
        "joint_accuracy_percent": percentage(
            joint_correct,
            len(joint_records),
        ),
        "comparisons": joint_records,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate automated ticket review predictions."
    )

    parser.add_argument(
        "--review-file",
        type=Path,
        required=True,
        help="Path to model_review.jsonl",
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output JSON report path (optional)",
    )

    args = parser.parse_args()

    review_file = args.review_file.expanduser().resolve()

    if not review_file.is_file():
        raise FileNotFoundError(
            f"Prediction file not found: {review_file}"
        )

    records = load_jsonl(review_file)

    if not records:
        raise ValueError("No prediction records found.")

    # ---------------------------------------------------------
    # 1. Separate records by source group
    # ---------------------------------------------------------

    # Accuracy is evaluated only against single-annotator records.
    # Annotator 1 is a provisional reference, NOT a gold standard.
    single_annotator = [
        record
        for record in records
        if record.get("source_group") == "single_annotator"
    ]

    context_review = [
        record
        for record in records
        if record.get("source_group") == "context_review"
    ]

    # ---------------------------------------------------------
    # 2. Calculate evaluation eligibility and exclusions
    # ---------------------------------------------------------

    completed_single_annotator = [
        record
        for record in single_annotator
        if is_completed(record)
    ]

    language_review_single_annotator = [
        record
        for record in single_annotator
        if needs_language_review(record)
    ]

    language_review_completed_single_annotator = [
        record
        for record in completed_single_annotator
        if needs_language_review(record)
    ]

    eligible_single_annotator = [
        record
        for record in single_annotator
        if is_eligible_for_evaluation(record)
    ]

    # ---------------------------------------------------------
    # 3. Evaluate intent
    # ---------------------------------------------------------

    intent_evaluation = evaluate_axis(
        single_annotator,
        "annotator_1_intent",
        "model_intent",
    )

    # ---------------------------------------------------------
    # 4. Evaluate urgency
    # ---------------------------------------------------------

    urgency_evaluation = evaluate_axis(
        single_annotator,
        "annotator_1_urgency",
        "model_urgency",
    )

    # ---------------------------------------------------------
    # 5. Evaluate joint intent and urgency
    # ---------------------------------------------------------

    joint_evaluation = evaluate_joint(single_annotator)

    # ---------------------------------------------------------
    # 6. General reporting helpers
    # ---------------------------------------------------------

    def value_counts(field: str) -> dict[str, int]:
        counts = Counter(
            str(record.get(field))
            for record in records
            if record.get(field) is not None
        )

        return dict(sorted(counts.items()))

    def true_count(
        field: str,
        group: list[dict[str, Any]],
    ) -> int:
        return sum(
            is_true(record.get(field))
            for record in group
        )

    # ---------------------------------------------------------
    # 7. Verify that no model predictions were marked as gold
    # ---------------------------------------------------------

    gold_label_records = [
        record.get("ticket_id")
        for record in records
        if is_true(record.get("is_gold_label"))
    ]

    # ---------------------------------------------------------
    # 8. Build context-review queue
    # ---------------------------------------------------------

    # Context-review predictions are retained for human assessment.
    # They are not included in accuracy calculations.
    context_queue = [
        {
            "ticket_id": record.get("ticket_id"),
            "model_status": record.get("model_status"),
            "model_intent": record.get("model_intent"),
            "model_urgency": record.get("model_urgency"),
            "route": record.get("route"),
            "needs_language_review": record.get(
                "needs_language_review"
            ),
            "missing_context": record.get("missing_context"),
        }
        for record in context_review
    ]

    # ---------------------------------------------------------
    # 9. Build evaluation report
    # ---------------------------------------------------------

    report = {
        "evaluation_scope": {
            "total_records": len(records),

            "single_annotator_records": len(single_annotator),

            "context_review_records": len(context_review),

            "single_annotator_completed_records": len(
                completed_single_annotator
            ),

            "single_annotator_non_completed_records": (
                len(single_annotator)
                - len(completed_single_annotator)
            ),

            "single_annotator_language_review_records": len(
                language_review_single_annotator
            ),

            "single_annotator_completed_language_review_excluded": (
                len(language_review_completed_single_annotator)
            ),

            "single_annotator_eligible_for_accuracy": len(
                eligible_single_annotator
            ),

            "human_reference": (
                "Annotator 1; provisional comparison only, "
                "not gold labels"
            ),

            "context_review_excluded_from_accuracy": True,

            "language_review_excluded_from_accuracy": True,

            "language_review_exclusion_policy": (
                "Records with needs_language_review set to true "
                "are excluded from intent, urgency, and joint "
                "accuracy calculations."
            ),
        },

        # Overall model processing statistics.
        "model_status_counts": value_counts("model_status"),

        # Overall routing statistics.
        "routing_counts": value_counts("route"),

        # Prediction evaluation results.
        "intent_evaluation": intent_evaluation,

        "urgency_evaluation": urgency_evaluation,

        "joint_evaluation": joint_evaluation,

        # -----------------------------------------------------
        # 10. Quality checks
        # -----------------------------------------------------

        "quality_checks": {
            "evidence_valid_true": true_count(
                "evidence_valid",
                records,
            ),

            "evidence_valid_false": sum(
                record.get("evidence_valid") is False
                for record in records
            ),

            "needs_language_review_true": true_count(
                "needs_language_review",
                records,
            ),

            "needs_language_review_true_single_annotator": len(
                language_review_single_annotator
            ),

            "needs_language_review_true_completed_single_annotator": (
                len(language_review_completed_single_annotator)
            ),

            "gold_labels_written": len(gold_label_records) > 0,

            "gold_label_ticket_ids": gold_label_records,
        },

        # Records requiring separate human assessment.
        "context_review_queue": context_queue,

        # -----------------------------------------------------
        # 11. Evaluation limitations
        # -----------------------------------------------------

        "limitations": [
            "The sample contains only 20 records.",

            "Annotator 1 labels are a proxy reference, "
            "not verified gold labels.",

            "Accuracy metrics apply only to eligible "
            "single-annotator records.",

            "Records requiring language review are excluded "
            "from all ordinary accuracy calculations.",

            "Records with missing human or model labels are "
            "excluded from the corresponding scored comparisons.",

            "Context-review records require separate human assessment.",

            "Model predictions are not adjudication decisions.",

            "The reported agreement percentages are exploratory "
            "and should not be interpreted as generalizable "
            "model performance.",
        ],
    }

    # ---------------------------------------------------------
    # 12. Determine output path
    # ---------------------------------------------------------

    output_file = (
        args.output.expanduser()
        if args.output is not None
        else review_file.parent / "quality_evaluation.json"
    )

    output_file = output_file.resolve()

    # Prevent accidental replacement of the original predictions.
    if output_file == review_file:
        raise ValueError(
            "The evaluation report cannot overwrite the "
            "original review JSONL file."
        )

    output_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    # ---------------------------------------------------------
    # 13. Save evaluation report
    # ---------------------------------------------------------

    with output_file.open("w", encoding="utf-8") as file:
        json.dump(
            report,
            file,
            indent=2,
            ensure_ascii=False,
        )

    # ---------------------------------------------------------
    # 14. Print evaluation summary
    # ---------------------------------------------------------

    print("\n========== AUTOMATED REVIEW EVALUATION ==========")

    print(f"Total records: {len(records)}")

    print(
        f"Single-annotator records: {len(single_annotator)}"
    )

    print(
        f"Context-review records: {len(context_review)}"
    )

    print("\n========== EVALUATION ELIGIBILITY ==========")

    print(
        "Completed single-annotator records:",
        len(completed_single_annotator),
    )

    print(
        "Language-review records excluded:",
        len(language_review_completed_single_annotator),
    )

    print(
        "Eligible single-annotator records:",
        len(eligible_single_annotator),
    )

    print("\n========== ACCURACY RESULTS ==========")

    print(
        "Intent accuracy:",
        intent_evaluation["accuracy_percent"],
        "%",
        f"({intent_evaluation['correct']}/"
        f"{intent_evaluation['scored_records']})",
    )

    print(
        "Urgency accuracy:",
        urgency_evaluation["accuracy_percent"],
        "%",
        f"({urgency_evaluation['correct']}/"
        f"{urgency_evaluation['scored_records']})",
    )

    print(
        "Joint accuracy:",
        joint_evaluation["joint_accuracy_percent"],
        "%",
        f"({joint_evaluation['both_labels_correct']}/"
        f"{joint_evaluation['scored_records']})",
    )

    print("\n========== LANGUAGE REVIEW ==========")

    print(
        "All language-review flags:",
        report["quality_checks"]["needs_language_review_true"],
    )

    print(
        "Single-annotator language-review flags:",
        report["quality_checks"][
            "needs_language_review_true_single_annotator"
        ],
    )

    print("\n========== ROUTING COUNTS ==========")

    print(
        json.dumps(
            value_counts("route"),
            indent=2,
        )
    )

    print("\nGold labels written:",
          report["quality_checks"]["gold_labels_written"])

    print(f"\nReport saved to: {output_file}")


if __name__ == "__main__":
    main()
