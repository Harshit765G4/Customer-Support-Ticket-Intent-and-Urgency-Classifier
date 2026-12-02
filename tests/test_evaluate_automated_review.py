
from src.data.evaluate_automated_review import (
    evaluate_axis,
    evaluate_joint,
)


def make_record(ticket_id="ticket-1", **overrides):
    record = {
        "ticket_id": ticket_id,
        "model_status": "completed",
        "source_group": "single_annotator",
        "needs_language_review": False,
        "annotator_1_intent": "billing",
        "annotator_1_urgency": "low",
        "model_intent": "billing",
        "model_urgency": "low",
        "route": "candidate_model_human_agreement_not_gold",
    }

    record.update(overrides)
    return record


def test_evaluate_axis_excludes_language_review_records():
    records = [
        make_record(
            ticket_id="excluded-1",
            needs_language_review=True,
            model_intent="technical",
        ),
        make_record(ticket_id="eligible-1"),
    ]

    result = evaluate_axis(
        records,
        "annotator_1_intent",
        "model_intent",
    )

    assert result["completed_records"] == 2
    assert result["language_review_excluded_records"] == 1
    assert result["eligible_records"] == 1
    assert result["scored_records"] == 1
    assert result["correct"] == 1
    assert result["accuracy_percent"] == 100.0
    assert result["mismatches"] == []


def test_evaluate_joint_excludes_language_review_records():
    records = [
        make_record(
            ticket_id="excluded-1",
            needs_language_review="true",
            model_intent="technical",
            model_urgency="critical",
        ),
        make_record(ticket_id="eligible-1"),
    ]

    result = evaluate_joint(records)

    assert result["completed_records"] == 2
    assert result["language_review_excluded_records"] == 1
    assert result["eligible_records"] == 1
    assert result["scored_records"] == 1
    assert result["both_labels_correct"] == 1
    assert result["joint_accuracy_percent"] == 100.0


def test_non_completed_records_are_not_scored():
    records = [
        make_record(
            ticket_id="incomplete-1",
            model_status="failed",
        ),
        make_record(
            ticket_id="missing-label-1",
            annotator_1_intent=None,
        ),
    ]

    result = evaluate_axis(
        records,
        "annotator_1_intent",
        "model_intent",
    )

    assert result["completed_records"] == 1
    assert result["eligible_records"] == 1
    assert result["missing_label_records"] == 1
    assert result["scored_records"] == 0
    assert result["accuracy_percent"] is None
