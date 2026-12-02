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
    fields = ["ticket_id", "conversation_id", "text", "intent_annotator_1", "urgency_annotator_1"]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerow({"ticket_id": "a", "conversation_id": "c1", "text": "hello", "intent_annotator_1": "general", "urgency_annotator_1": "low"})
    report = audit(path)
    assert report["valid"] is True
    assert report["intent_cohen_kappa"] is None
    assert report["urgency_quadratic_weighted_kappa"] is None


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
        "ticket_id", "conversation_id", "text", "source", "intent_annotator_1",
        "urgency_annotator_1", "intent_annotator_2", "urgency_annotator_2",
        "adjudicated_intent", "adjudicated_urgency", "ai_assist_intent", "ai_assist_urgency"
    ]
    with source.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerow({
            "ticket_id": "t1", "conversation_id": "c1", "text": "I need a refund",
            "source": "twcs", "intent_annotator_1": "billing", "urgency_annotator_1": "medium",
            "intent_annotator_2": "billing", "urgency_annotator_2": "medium",
            "adjudicated_intent": "billing", "adjudicated_urgency": "medium",
            "ai_assist_intent": "complaint", "ai_assist_urgency": "critical"
        })
    out = tmp_path / "gold.csv"
    result = finalize(source, out)
    with out.open("r", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert result["rows_exported"] == 1
    assert rows[0]["label_quality"] == "gold_human"
    assert rows[0]["intent"] == "billing"
    assert "ai_assist_intent" not in rows[0]


def test_finalize_refuses_unadjudicated_rows(tmp_path):
    from src.data.finalize_annotations import finalize

    source = tmp_path / "pending.csv"
    fields = ["ticket_id", "conversation_id", "text", "intent_annotator_1", "urgency_annotator_1", "adjudicated_intent", "adjudicated_urgency"]
    with source.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerow({"ticket_id": "t1", "conversation_id": "c1", "text": "hello", "intent_annotator_1": "general", "urgency_annotator_1": "low", "adjudicated_intent": "", "adjudicated_urgency": ""})
    with pytest.raises(ValueError):
        finalize(source, tmp_path / "gold.csv")
