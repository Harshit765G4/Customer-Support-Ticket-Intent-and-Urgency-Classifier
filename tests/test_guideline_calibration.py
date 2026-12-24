import csv
import json
from pathlib import Path

import pytest

from src.data.build_guideline_calibration import (
    GUIDELINE_VERSION,
    build_guideline_calibration,
)


POOL_FIELDS = [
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
    "secondary_intents",
    "secondary_intent_notes",
    "ai_assist_intent",
    "ai_assist_urgency",
    "ai_assist_rationale",
    "annotation_status",
]


def write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def blank_pool_row(ticket_id: str, conversation_id: str, text: str) -> dict:
    return {
        "ticket_id": ticket_id,
        "conversation_id": conversation_id,
        "source": "test fixture",
        "text": text,
        "intent_annotator_1": "",
        "urgency_annotator_1": "",
        "intent_annotator_2": "",
        "urgency_annotator_2": "",
        "adjudicated_intent": "",
        "adjudicated_urgency": "",
        "secondary_intents": "",
        "secondary_intent_notes": "",
        "ai_assist_intent": "",
        "ai_assist_urgency": "",
        "ai_assist_rationale": "",
        "annotation_status": "unlabelled",
    }


def make_inputs(tmp_path: Path):
    pool = tmp_path / "candidate_pool.csv"
    pilot = tmp_path / "previous_pilot.csv"
    guidelines = tmp_path / "annotation_guidelines.md"
    guidelines.write_text("# Human Annotation Guidelines v2.0.0\n", encoding="utf-8")

    pilot_rows = [{
        "ticket_id": "used_ticket",
        "conversation_id": "used_conversation",
        "text": "A previously annotated customer-support message.",
    }]
    write_csv(pilot, list(pilot_rows[0]), pilot_rows)

    rows = [
        blank_pool_row("used_ticket", "conv_1", "Same ticket ID as previous pilot."),
        blank_pool_row("new_ticket_1", "used_conversation", "A different message in a used conversation."),
        blank_pool_row("new_ticket_2", "conv_2", "A previously annotated customer-support message."),
        blank_pool_row("new_ticket_3", "conv_3", "My payment is not showing in the account."),
        blank_pool_row("new_ticket_4", "conv_4", "Driver name Rajesh, taxi number 4251. Email help@example.com."),
        blank_pool_row("new_ticket_5", "conv_5", "The mobile application displays a connection error."),
        blank_pool_row("new_ticket_6", "conv_6", "I would like to understand the refund process."),
        blank_pool_row("new_ticket_7", "conv_7", "The support team has not answered my request."),
        blank_pool_row("new_ticket_8", "conv_3", "A second ticket from the same candidate conversation."),
    ]
    write_csv(pool, POOL_FIELDS, rows)
    return pool, pilot, guidelines


def read_csv(path: Path) -> list[dict]:
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def test_builds_two_blind_workbooks_and_excludes_previous_pilot(tmp_path):
    pool, pilot, guidelines = make_inputs(tmp_path)
    output = tmp_path / "calibration_v2"

    manifest = build_guideline_calibration(
        pool,
        pilot,
        output,
        sample_size=4,
        seed=17,
        guidelines_path=guidelines,
    )

    a1 = read_csv(output / "annotator_1" / "annotator_1.csv")
    a2 = read_csv(output / "annotator_2" / "annotator_2.csv")
    master = read_csv(output / "admin" / "calibration_master.csv")
    saved_manifest = json.loads(
        (output / "admin" / "selection_manifest.json").read_text(encoding="utf-8")
    )

    ids1 = {row["ticket_id"] for row in a1}
    ids2 = {row["ticket_id"] for row in a2}
    assert len(a1) == len(a2) == len(master) == 4
    assert ids1 == ids2 == {row["ticket_id"] for row in master}
    assert "used_ticket" not in ids1
    assert "new_ticket_1" not in ids1
    assert "new_ticket_2" not in ids1
    assert "new_ticket_8" not in ids1

    for workbook in (a1, a2):
        assert all(row["annotation_guideline_version"] == GUIDELINE_VERSION for row in workbook)
        assert all(row["intent"] == "" and row["urgency"] == "" for row in workbook)
        assert all(row["secondary_intents"] == "" for row in workbook)
        assert all(row["annotation_status"] == "pending" for row in workbook)
        assert all(row["annotation_notes"] == "" for row in workbook)
        assert "ai_assist_intent" not in workbook[0]
        assert "suggested_intent" not in workbook[0]

    pii_row = next(row for row in a1 + a2 if row["ticket_id"] == "new_ticket_4")
    assert "Rajesh" not in pii_row["text"]
    assert "4251" not in pii_row["text"]
    assert "help@example.com" not in pii_row["text"]

    assert saved_manifest["purpose"] == "blind_inter_annotator_guideline_calibration"
    assert saved_manifest["same_ticket_set_for_both_annotators"] is True
    assert saved_manifest["previous_labels_in_workbooks"] is False
    assert saved_manifest["ai_suggestions_in_workbooks"] is False
    assert saved_manifest["sample_size"] == 4
    assert manifest["eligible_unique_conversations"] == 5


def test_refuses_candidate_pool_with_preexisting_or_ai_labels(tmp_path):
    pool, pilot, guidelines = make_inputs(tmp_path)
    rows = read_csv(pool)
    rows[3]["ai_assist_intent"] = "billing"
    write_csv(pool, POOL_FIELDS, rows)

    with pytest.raises(ValueError, match="existing labels or AI suggestions"):
        build_guideline_calibration(
            pool,
            pilot,
            tmp_path / "calibration",
            sample_size=2,
            guidelines_path=guidelines,
        )

    assert not (tmp_path / "calibration").exists()


def test_refuses_insufficient_eligible_records(tmp_path):
    pool, pilot, guidelines = make_inputs(tmp_path)

    with pytest.raises(ValueError, match="only 5 unique eligible conversations"):
        build_guideline_calibration(
            pool,
            pilot,
            tmp_path / "calibration",
            sample_size=6,
            guidelines_path=guidelines,
        )


def test_refuses_overwriting_existing_output(tmp_path):
    pool, pilot, guidelines = make_inputs(tmp_path)
    output = tmp_path / "calibration"
    output.mkdir()
    (output / "keep.txt").write_text("preserve", encoding="utf-8")

    with pytest.raises(FileExistsError):
        build_guideline_calibration(
            pool,
            pilot,
            output,
            sample_size=2,
            guidelines_path=guidelines,
        )

    assert (output / "keep.txt").read_text(encoding="utf-8") == "preserve"


def test_masks_sensitive_patterns_and_uses_guideline_v2(tmp_path):
    pool, pilot, guidelines = make_inputs(tmp_path)
    output = tmp_path / "calibration"
    build_guideline_calibration(
        pool,
        pilot,
        output,
        sample_size=4,
        seed=17,
        guidelines_path=guidelines,
    )
    a1 = read_csv(output / "annotator_1" / "annotator_1.csv")
    row = next(row for row in a1 if row["ticket_id"] == "new_ticket_4")
    assert "[PERSON]" in row["text"]
    assert "[VEHICLE_ID]" in row["text"]
    assert "[EMAIL]" in row["text"]
