import csv
from pathlib import Path

import pytest

from src.data.split_gold import create_splits
from src.data.validate_annotations import _cohen_kappa, audit


def test_weighted_kappa_respects_ordinal_order():
    labels = ["low", "medium", "high", "critical"]
    weights = [[((i - j) / 3) ** 2 for j in range(4)] for i in range(4)]
    assert _cohen_kappa(labels, labels, weights, labels) == pytest.approx(1.0)
    adjacent = ["medium", "low", "critical", "high"]
    distant = ["critical", "high", "medium", "low"]
    assert _cohen_kappa(labels, distant, weights, labels) < _cohen_kappa(labels, adjacent, weights, labels)


def test_annotation_audit_reports_no_kappa_without_independent_pairs(tmp_path):
    path = tmp_path / "ann.csv"

    fields = [
        "ticket_id",
        "conversation_id",
        "text",
        "intent_annotator_1",
        "urgency_annotator_1",
        "adjudicated_scope",
        "adjudicated_intent",
        "adjudicated_secondary_intents",
        "adjudicated_urgency",
    ]

    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerow({
            "ticket_id": "a",
            "conversation_id": "c1",
            "text": "hello",
            "intent_annotator_1": "general",
            "urgency_annotator_1": "low",
            "adjudicated_scope": "",
            "adjudicated_intent": "",
            "adjudicated_urgency": "",
        })

    report = audit(path)

    assert report["valid"] is True
    assert report["intent_cohen_kappa"] is None
    assert report["urgency_quadratic_weighted_kappa"] is None
    assert report["pending_scope_decisions"] == 1


def test_group_split_keeps_conversations_separate_and_refuses_overwrite(tmp_path):
    source = tmp_path / "gold.csv"
    fields = ["ticket_id", "conversation_id", "text", "intent", "urgency", "label_quality"]
    intents = ["billing", "technical", "complaint", "general"]
    urgencies = ["low", "medium", "high", "critical"]
    with source.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        row_no = 0
        for intent in intents:
            for group_idx in range(14):
                row_no += 1
                w.writerow({
                    "ticket_id": f"t{row_no}",
                    "conversation_id": f"{intent}_g{group_idx}",
                    "text": "test example",
                    "intent": intent,
                    "urgency": urgencies[group_idx % len(urgencies)],
                    "label_quality": "gold_human"
                })
    outdir = tmp_path / "split_v1"
    manifest = create_splits(source, outdir, seed=13)
    assert manifest["conversation_group_overlap"] is False
    assert manifest["test_set_frozen"] is True
    assert set(manifest["split_counts"]) == {"train", "validation", "test"}
    with pytest.raises(FileExistsError):
        create_splits(source, outdir, seed=13)



def test_finalize_exports_only_adjudicated_labels_and_marks_gold(tmp_path):
    from src.data.finalize_annotations import finalize

    source = tmp_path / "annotated.csv"

    fields = [
        "ticket_id",
        "conversation_id",
        "text",
        "source",
        "intent_annotator_1",
        "urgency_annotator_1",
        "intent_annotator_2",
        "urgency_annotator_2",
        "adjudicated_scope",
        "adjudicated_intent",
        "adjudicated_secondary_intents",
        "adjudicated_secondary_intent_notes",
        "adjudicated_urgency",
        "ai_assist_intent",
        "ai_assist_urgency",
    ]

    rows = [
        {
            "ticket_id": "t1",
            "conversation_id": "c1",
            "text": "I need a refund",
            "source": "twcs",
            "intent_annotator_1": "billing",
            "urgency_annotator_1": "medium",
            "intent_annotator_2": "billing",
            "urgency_annotator_2": "medium",
            "adjudicated_scope": "in_scope",
            "adjudicated_intent": "billing",
            "adjudicated_secondary_intents": "technical",
            "adjudicated_secondary_intent_notes": "The customer also reports an independent sign-in malfunction.",
            "adjudicated_urgency": "medium",
            "ai_assist_intent": "complaint",
            "ai_assist_urgency": "critical",
        },
        {
            "ticket_id": "t2",
            "conversation_id": "c2",
            "text": "This is outside our support taxonomy",
            "source": "twcs",
            "intent_annotator_1": "",
            "urgency_annotator_1": "",
            "intent_annotator_2": "",
            "urgency_annotator_2": "",
            "adjudicated_scope": "out_of_scope",
            "adjudicated_intent": "",
            "adjudicated_urgency": "",
            "ai_assist_intent": "",
            "ai_assist_urgency": "",
        },
        {
            "ticket_id": "t3",
            "conversation_id": "c3",
            "text": "Not enough information to classify",
            "source": "twcs",
            "intent_annotator_1": "",
            "urgency_annotator_1": "",
            "intent_annotator_2": "",
            "urgency_annotator_2": "",
            "adjudicated_scope": "needs_context",
            "adjudicated_intent": "",
            "adjudicated_urgency": "",
            "ai_assist_intent": "",
            "ai_assist_urgency": "",
        },
    ]

    with source.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    out = tmp_path / "gold.csv"
    result = finalize(source, out)

    with out.open("r", newline="", encoding="utf-8") as f:
        exported_rows = list(csv.DictReader(f))

    assert result["rows_input"] == 3
    assert result["rows_exported"] == 1
    assert result["excluded_out_of_scope"] == 1
    assert result["excluded_needs_context"] == 1
    assert result["pending_scope_decisions"] == 0

    assert len(exported_rows) == 1
    assert exported_rows[0]["ticket_id"] == "t1"
    assert exported_rows[0]["label_quality"] == "gold_human"
    assert exported_rows[0]["annotation_guideline_version_annotator_1"] == "not_recorded_legacy"
    assert exported_rows[0]["annotation_guideline_version_annotator_2"] == "not_recorded_legacy"
    assert exported_rows[0]["intent"] == "billing"
    assert exported_rows[0]["secondary_intents"] == "technical"
    assert exported_rows[0]["adjudicated_secondary_intent_notes"] == (
        "The customer also reports an independent sign-in malfunction."
    )
    assert exported_rows[0]["urgency"] == "medium"
    assert "ai_assist_intent" not in exported_rows[0]



def test_finalize_refuses_unadjudicated_rows(tmp_path):
    from src.data.finalize_annotations import finalize

    source = tmp_path / "pending.csv"

    fields = [
        "ticket_id",
        "conversation_id",
        "text",
        "intent_annotator_1",
        "urgency_annotator_1",
        "adjudicated_scope",
        "adjudicated_intent",
        "adjudicated_urgency",
    ]

    with source.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerow({
            "ticket_id": "t1",
            "conversation_id": "c1",
            "text": "hello",
            "intent_annotator_1": "general",
            "urgency_annotator_1": "low",
            "adjudicated_scope": "",
            "adjudicated_intent": "",
            "adjudicated_urgency": "",
        })

    output = tmp_path / "gold.csv"

    with pytest.raises(ValueError):
        finalize(source, output)

    assert not output.exists()


def test_finalize_refuses_to_overwrite_input_file(tmp_path):
    from src.data.finalize_annotations import finalize

    source = tmp_path / "annotated.csv"
    original_content = "ticket_id,text\nT001,Original annotation data\n"
    source.write_text(original_content, encoding="utf-8")

    with pytest.raises(
        ValueError,
        match="Input file cannot be the same",
    ):
        assert source.read_text(encoding="utf-8") == original_content
        finalize(source, source)

    assert source.read_text(encoding="utf-8") == original_content


@pytest.mark.parametrize("existing_file", ["gold", "audit"])
def test_finalize_refuses_to_overwrite_existing_exports(
    tmp_path, existing_file
):
    from src.data.finalize_annotations import finalize

    source = tmp_path / "input.csv"
    source.write_text("placeholder", encoding="utf-8")

    output = tmp_path / "gold.csv"
    audit_path = tmp_path / "gold.audit.json"

    target = output if existing_file == "gold" else audit_path
    target.write_text("preserve this file", encoding="utf-8")

    expected_message = (
        "gold output" if existing_file == "gold" else "audit report"
    )

    with pytest.raises(FileExistsError, match=expected_message):
        finalize(source, output)

    assert target.read_text(encoding="utf-8") == "preserve this file"

    if existing_file == "gold":
        assert not audit_path.exists()
    else:
        assert not output.exists()