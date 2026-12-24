
import csv
import json

import pytest

from pathlib import Path

from src.data.build_adjudication_queue import build_queue


FIELDS = [
    "ticket_id",
    "conversation_id",
    "text",
    "intent_annotator_1",
    "urgency_annotator_1",
    "intent_annotator_2",
    "urgency_annotator_2",
    "annotation_status",
]


def make_row(ticket_id="ticket_001"):
    return {
        "ticket_id": ticket_id,
        "conversation_id": "conversation_001",
        "text": "My payment has failed.",
        "intent_annotator_1": "billing",
        "urgency_annotator_1": "medium",
        "intent_annotator_2": "billing",
        "urgency_annotator_2": "medium",
        "annotation_status": "double_annotated_agreement",
    }


def create_input_csv(path: Path, rows):
    with path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=FIELDS,
        )
        writer.writeheader()
        writer.writerows(rows)


def test_build_queue_success(tmp_path):
    source = tmp_path / "input.csv"
    output = tmp_path / "queue.csv"

    create_input_csv(source, [make_row()])

    original_hash = source.read_bytes()

    report = build_queue(source, output)

    assert output.exists()
    assert output.with_suffix(".audit.json").exists()

    assert source.read_bytes() == original_hash

    assert report["total_tickets"] == 1
    assert report["adjudicated_rows"] == 0
    assert report["pending_scope_decisions"] == 1
    assert report["scope_outcome_counts"] == {"pending": 1}
    assert report["all_final_labels_blank"] is True
    assert report["ai_predictions_used_as_gold"] is False
    assert report["source_modified"] is False
    assert len(report["source_sha256"]) == 64

    with output.open(
        "r",
        newline="",
        encoding="utf-8",
    ) as handle:
        result = next(csv.DictReader(handle))

    assert result["adjudicated_intent"] == ""
    assert result["adjudicated_urgency"] == ""
    assert result["adjudicated_scope"] == ""
    assert result["adjudication_status"] == "pending"


def test_duplicate_ticket_ids_rejected(tmp_path):
    source = tmp_path / "input.csv"
    output = tmp_path / "queue.csv"

    create_input_csv(
        source,
        [
            make_row("duplicate"),
            make_row("duplicate"),
        ],
    )

    with pytest.raises(ValueError, match="Duplicate ticket IDs"):
        build_queue(source, output)

    assert not output.exists()


def test_empty_ticket_id_rejected(tmp_path):
    source = tmp_path / "input.csv"
    output = tmp_path / "queue.csv"

    create_input_csv(
        source,
        [make_row("")],
    )

    with pytest.raises(ValueError, match="Empty ticket IDs"):
        build_queue(source, output)


def test_invalid_intent_rejected(tmp_path):
    source = tmp_path / "input.csv"
    output = tmp_path / "queue.csv"

    row = make_row()
    row["intent_annotator_1"] = "invalid_intent"

    create_input_csv(source, [row])

    with pytest.raises(ValueError, match="Invalid intent"):
        build_queue(source, output)


def test_incomplete_annotation_pair_rejected(tmp_path):
    source = tmp_path / "input.csv"
    output = tmp_path / "queue.csv"

    row = make_row()
    row["urgency_annotator_1"] = ""

    create_input_csv(source, [row])

    with pytest.raises(ValueError, match="Incomplete annotation pair"):
        build_queue(source, output)


def test_existing_adjudication_rejected(tmp_path):
    source = tmp_path / "input.csv"
    output = tmp_path / "queue.csv"

    fields = FIELDS + ["adjudicated_intent"]

    row = make_row()
    row["adjudicated_intent"] = "billing"

    with source.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=fields,
        )
        writer.writeheader()
        writer.writerow(row)

    with pytest.raises(
        ValueError,
        match="Existing adjudication information",
    ):
        build_queue(source, output)

    assert not output.exists()


def test_existing_output_rejected(tmp_path):
    source = tmp_path / "input.csv"
    output = tmp_path / "queue.csv"

    create_input_csv(source, [make_row()])
    output.write_text("preserve this", encoding="utf-8")

    with pytest.raises(FileExistsError):
        build_queue(source, output)

    assert output.read_text(encoding="utf-8") == "preserve this"


def test_audit_path_collision_rejected(tmp_path):
    source = tmp_path / "queue.audit.json"
    output = tmp_path / "queue.csv"

    create_input_csv(source, [make_row()])
    original = source.read_bytes()

    with pytest.raises(ValueError, match="different paths"):
        build_queue(source, output)

    assert source.read_bytes() == original


def test_existing_audit_rejected(tmp_path):
    source = tmp_path / "input.csv"
    output = tmp_path / "queue.csv"
    audit = output.with_suffix(".audit.json")

    create_input_csv(source, [make_row()])
    audit.write_text('{"preserve": true}', encoding="utf-8")

    with pytest.raises(FileExistsError):
        build_queue(source, output)

    assert not output.exists()
    assert json.loads(audit.read_text(encoding="utf-8")) == {
        "preserve": True
    }



def test_queue_preserves_v2_guideline_provenance(tmp_path):
    source = tmp_path / "input.csv"
    output = tmp_path / "queue.csv"
    fields = FIELDS + [
        "annotation_guideline_version_annotator_1",
        "annotation_guideline_version_annotator_2",
        "annotator_1_notes",
        "annotator_2_notes",
    ]
    row = make_row()
    row.update({
        "annotation_guideline_version_annotator_1": "2.0.0",
        "annotation_guideline_version_annotator_2": "2.0.0",
        "annotator_1_notes": "The primary financial resolution is explicit.",
        "annotator_2_notes": "The primary financial resolution is explicit.",
    })
    with source.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerow(row)

    build_queue(source, output)

    with output.open("r", newline="", encoding="utf-8") as handle:
        result = next(csv.DictReader(handle))
    assert result["annotation_guideline_version_annotator_1"] == "2.0.0"
    assert result["annotation_guideline_version_annotator_2"] == "2.0.0"


def test_queue_rejects_v2_annotation_without_primary_rationale(tmp_path):
    source = tmp_path / "input.csv"
    output = tmp_path / "queue.csv"
    fields = FIELDS + [
        "annotation_guideline_version_annotator_1",
        "annotation_guideline_version_annotator_2",
        "annotator_1_notes",
        "annotator_2_notes",
    ]
    row = make_row()
    row.update({
        "annotation_guideline_version_annotator_1": "2.0.0",
        "annotation_guideline_version_annotator_2": "not_recorded_legacy",
        "annotator_1_notes": "",
        "annotator_2_notes": "",
    })
    with source.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerow(row)

    with pytest.raises(ValueError, match="Missing annotation rationale"):
        build_queue(source, output)
