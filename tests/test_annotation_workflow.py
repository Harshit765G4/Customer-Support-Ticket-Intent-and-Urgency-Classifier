import csv

import pytest

from src.data.annotation import (
    export_workbooks,
    merge_human_annotations,
    import_ai_suggestions,
    SUGGESTION_FIELDS,
)

from src.data.validate_annotations import _cohen_kappa


def write_csv(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def make_master(tmp_path, count=12):
    path = tmp_path / "master.csv"

    fields = [
        "ticket_id",
        "conversation_id",
        "source",
        "text",
        "intent_annotator_1",
        "urgency_annotator_1",
        "intent_annotator_2",
        "urgency_annotator_2",
        "adjudicated_intent",
        "adjudicated_urgency",
        "ai_assist_intent",
        "ai_assist_urgency",
        "review_flags",
        "annotation_status",
    ]

    rows = []

    for i in range(count):
        rows.append({
            "ticket_id": f"ticket_{i}",
            "conversation_id": f"conversation_{i}",
            "source": "test",
            "text": f"Customer support message {i}",
            "intent_annotator_1": "",
            "urgency_annotator_1": "",
            "intent_annotator_2": "",
            "urgency_annotator_2": "",
            "adjudicated_intent": "",
            "adjudicated_urgency": "",
            "ai_assist_intent": "",
            "ai_assist_urgency": "",
            "review_flags": "",
            "annotation_status": "unlabelled",
        })

    write_csv(path, fields, rows)

    return path


def test_export_creates_blind_annotation_workbooks(tmp_path):
    master = make_master(tmp_path)

    out_dir = tmp_path / "annotation_workbooks"

    report = export_workbooks(
        master,
        out_dir,
        annotator2_size=5,
        seed=42,
    )

    a1 = read_csv(out_dir / "annotator_1.csv")
    a2 = read_csv(out_dir / "annotator_2.csv")
    ai = read_csv(out_dir / "ai_suggestions_template.csv")

    assert report["annotator_1_tickets"] == 12
    assert report["annotator_2_tickets"] == 5

    assert len(a1) == 12
    assert len(a2) == 5
    assert len(ai) == 12

    assert "ai_assist_intent" not in a1[0]
    assert "ai_assist_urgency" not in a2[0]
    assert "secondary_intents" in a1[0]
    assert "secondary_intent_notes" in a2[0]
    assert a1[0]["annotation_guideline_version"] == "2.0.0"
    assert report["annotation_guideline_version"] == "2.0.0"

    assert a1[0]["annotation_status"] == "pending"


def test_human_annotations_merge_without_ai_labels(tmp_path):
    master = make_master(tmp_path)

    out_dir = tmp_path / "workbooks"

    export_workbooks(
        master,
        out_dir,
        annotator2_size=5,
        seed=42,
    )

    a1_path = out_dir / "annotator_1.csv"
    a2_path = out_dir / "annotator_2.csv"

    fields = list(read_csv(a1_path)[0].keys())

    a1 = read_csv(a1_path)
    a2 = read_csv(a2_path)

    for row in a1 + a2:
        row["intent"] = "general"
        row["secondary_intents"] = "billing|technical"
        row["secondary_intent_notes"] = "Two additional requests are present."
        row["annotation_notes"] = "Customer asks for account help and two separate issues are evidenced."
        row["urgency"] = "low"
        row["annotation_status"] = "completed"

    write_csv(a1_path, fields, a1)
    write_csv(a2_path, fields, a2)

    output = tmp_path / "merged.csv"

    report = merge_human_annotations(
        master,
        a1_path,
        output,
        a2_path,
    )

    result = read_csv(output)

    assert len(result) == 12

    assert report["annotator_1_completed"] == 12
    assert report["annotator_2_completed"] == 5

    assert all(
        row["intent_annotator_1"] == "general"
        for row in result
    )
    assert all(
        row["secondary_intents_annotator_1"] == "billing|technical"
        for row in result
    )
    assert all(
        row["annotation_guideline_version_annotator_1"] == "2.0.0"
        for row in result
    )
    assert all(
        row["annotation_guideline_version_annotator_2"] == "2.0.0"
        for row in result if row["annotation_status_annotator_2"] == "completed"
    )

    assert all(
        row["ai_assist_intent"] == ""
        for row in result
    )

    assert sum(
        row["annotation_status"] == "double_annotated_agreement"
        for row in result
    ) == 5


def test_ai_suggestions_remain_separate_from_gold(tmp_path):
    master = make_master(tmp_path)

    suggestions_path = tmp_path / "suggestions.csv"

    suggestion = {
        "ticket_id": "ticket_0",
        "text": "Customer support message 0",
        "suggested_intent": "general",
        "suggested_urgency": "low",
        "rationale": "Routine information request",
        "model": "test-model",
        "prompt_version": "v1",
    }

    write_csv(
        suggestions_path,
        SUGGESTION_FIELDS,
        [suggestion],
    )

    output = tmp_path / "with_suggestions.csv"

    report = import_ai_suggestions(
        master,
        suggestions_path,
        output,
    )

    result = read_csv(output)

    ticket = next(
        row for row in result
        if row["ticket_id"] == "ticket_0"
    )

    assert report["predictions_imported"] == 1

    assert ticket["ai_assist_intent"] == "general"

    # AI suggestion must not become a human label.
    assert ticket["intent_annotator_1"] == ""
    assert ticket["adjudicated_intent"] == ""


def test_kappa_is_undefined_for_constant_labels():
    labels_a = ["general", "general", "general"]
    labels_b = ["general", "general", "general"]

    assert _cohen_kappa(labels_a, labels_b) is None


def test_secondary_intent_cannot_repeat_primary_label(tmp_path):
    master = make_master(tmp_path, count=1)
    out_dir = tmp_path / "workbooks"
    export_workbooks(master, out_dir, annotator2_size=0)
    path = out_dir / "annotator_1.csv"
    rows = read_csv(path)
    rows[0].update({
        "intent": "billing", "secondary_intents": "billing|technical",
        "urgency": "medium", "annotation_status": "completed",
    })
    write_csv(path, list(rows[0]), rows)

    with pytest.raises(ValueError, match="must not repeat the primary"):
        merge_human_annotations(master, path, tmp_path / "merged.csv")



def test_v2_completed_annotation_requires_primary_rationale(tmp_path):
    master = make_master(tmp_path, count=1)
    out_dir = tmp_path / "workbooks"
    export_workbooks(master, out_dir, annotator2_size=0)
    path = out_dir / "annotator_1.csv"
    rows = read_csv(path)
    rows[0].update({
        "intent": "general",
        "urgency": "low",
        "annotation_status": "completed",
        "annotation_notes": "",
    })
    write_csv(path, list(rows[0]), rows)

    with pytest.raises(ValueError, match="annotation_notes rationale is required"):
        merge_human_annotations(master, path, tmp_path / "merged.csv")


def test_v2_secondary_intents_require_a_rationale(tmp_path):
    master = make_master(tmp_path, count=1)
    out_dir = tmp_path / "workbooks"
    export_workbooks(master, out_dir, annotator2_size=0)
    path = out_dir / "annotator_1.csv"
    rows = read_csv(path)
    rows[0].update({
        "intent": "billing",
        "secondary_intents": "technical",
        "secondary_intent_notes": "",
        "urgency": "medium",
        "annotation_status": "completed",
        "annotation_notes": "The customer reports a payment issue and a separate app malfunction.",
    })
    write_csv(path, list(rows[0]), rows)

    with pytest.raises(ValueError, match="secondary_intent_notes are required"):
        merge_human_annotations(master, path, tmp_path / "merged.csv")
