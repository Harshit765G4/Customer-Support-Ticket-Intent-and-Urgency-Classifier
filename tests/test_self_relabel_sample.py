import csv
import json
from pathlib import Path

import pytest

from src.data.build_self_relabel_sample import build_self_relabel_sample


def _write_source(path: Path) -> None:
    fields = [
        "ticket_id", "conversation_id", "text", "intent", "urgency", "annotation_status"
    ]
    rows = []
    intents = ["billing", "technical", "complaint", "general"]
    urgencies = ["low", "medium", "high", "critical"]
    for index in range(8):
        rows.append({
            "ticket_id": f"t{index}",
            "conversation_id": f"c{index}",
            "text": f"Example message {index}",
            "intent": intents[index % 4],
            "urgency": urgencies[index % 4],
            "annotation_status": "completed" if index < 6 else "needs_context",
        })
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def test_self_relabel_sample_is_blind_and_reproducible(tmp_path):
    source = tmp_path / "annotator_1.csv"
    _write_source(source)
    first = tmp_path / "blind_1.csv"
    second = tmp_path / "blind_2.csv"

    manifest = build_self_relabel_sample(source, first, sample_size=4, seed=71)
    build_self_relabel_sample(source, second, sample_size=4, seed=71)

    with first.open("r", encoding="utf-8", newline="") as handle:
        first_rows = list(csv.DictReader(handle))
    with second.open("r", encoding="utf-8", newline="") as handle:
        second_rows = list(csv.DictReader(handle))

    assert [row["ticket_id"] for row in first_rows] == [row["ticket_id"] for row in second_rows]
    assert manifest["previous_intent_and_urgency_omitted"] is True
    assert manifest["second_independent_annotator"] is False
    assert all(row["intent"] == "" and row["urgency"] == "" for row in first_rows)
    assert all(row["annotation_status"] == "pending" for row in first_rows)

    fields = set(first_rows[0])
    assert "original_intent" not in fields
    assert "original_urgency" not in fields

    saved_manifest = json.loads(first.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert saved_manifest["sample_size"] == 4


def test_self_relabel_sample_refuses_too_large_sample(tmp_path):
    source = tmp_path / "annotator_1.csv"
    _write_source(source)

    with pytest.raises(ValueError, match="only 6 completed valid rows"):
        build_self_relabel_sample(source, tmp_path / "too_many.csv", sample_size=7)


def test_self_relabel_sample_refuses_overwrite(tmp_path):
    source = tmp_path / "annotator_1.csv"
    _write_source(source)
    output = tmp_path / "blind.csv"
    build_self_relabel_sample(source, output, sample_size=4)

    with pytest.raises(FileExistsError):
        build_self_relabel_sample(source, output, sample_size=4)


def test_self_relabel_sample_masks_role_linked_name_and_vehicle_identifier(tmp_path):
    source = tmp_path / "annotator_1.csv"
    fields = [
        "ticket_id", "conversation_id", "text", "intent", "urgency", "annotation_status"
    ]
    with source.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for index in range(2):
            writer.writerow({
                "ticket_id": f"t{index}",
                "conversation_id": f"c{index}",
                "text": f"I lost my phone. Driver name Rajesh, taxi number 4251. Call +91 9876543210.",
                "intent": "general",
                "urgency": "medium",
                "annotation_status": "completed",
            })

    output = tmp_path / "blind.csv"
    manifest = build_self_relabel_sample(source, output, sample_size=2)

    with output.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert all("Rajesh" not in row["text"] for row in rows)
    assert all("4251" not in row["text"] for row in rows)
    assert all("9876543210" not in row["text"] for row in rows)
    assert manifest["privacy_masking_applied"] is True
    assert manifest["pii_category_counts"]["role_linked_person_name"] == 2
    assert manifest["pii_category_counts"]["vehicle_identifier"] == 2
