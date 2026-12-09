import csv
import json
import sys
from types import SimpleNamespace

import pytest

import src.data.prepare_banking77 as banking


def make_mapping(
    intent,
    status,
    eligible=False,
):
    return {
        "canonical_intent": intent,
        "mapping_status": status,
        "training_eligible": eligible,
        "mapping_rule_id": "test-rule",
        "mapping_version": "test-1.0",
        "urgency_mapping_status": "not_available",
    }


def setup_fake_dataset(monkeypatch, tmp_path, rows):
    labels = ["billing_label", "excluded_label"]

    class FakeDataset(list):
        features = {
            "label": SimpleNamespace(names=labels)
        }

    dataset = FakeDataset(rows)

    monkeypatch.setitem(
        sys.modules,
        "datasets",
        SimpleNamespace(
            load_dataset=lambda *args, **kwargs: dataset
        ),
    )

    metadata_path = tmp_path / "metadata.json"
    metadata_path.write_text(
        json.dumps({
            "source_dataset": "PolyAI/banking77",
            "source_revision": "test-revision",
            "license": "CC-BY-4.0",
        }),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        banking,
        "LEGACY_METADATA",
        metadata_path,
    )

    monkeypatch.setattr(
        banking,
        "load_mapping_config",
        lambda: {
            "activation_status": "not_approved_for_training",
            "sources": {
                "banking77": {
                    "text_column": "text",
                    "source_label_column": "label",
                    "mapping_version": "test-1.0",
                    "candidates": {
                        "billing_label": {}
                    },
                    "excluded": {
                        "excluded_label": {}
                    },
                }
            },
        },
    )

    def fake_map_source_intent(source, label):
        if label == "billing_label":
            return make_mapping(
                "billing",
                "candidate_provisional",
                False,
            )

        return make_mapping(
            None,
            "excluded",
            False,
        )

    monkeypatch.setattr(
        banking,
        "map_source_intent",
        fake_map_source_intent,
    )

    monkeypatch.setattr(
        banking,
        "mask_pii",
        lambda text: (text, []),
    )


def test_dry_run_does_not_write_files(monkeypatch, tmp_path):
    setup_fake_dataset(
        monkeypatch,
        tmp_path,
        [{"text": "Need help with my card", "label": 0}],
    )

    output = tmp_path / "banking77.csv"

    audit = banking.prepare(
        output_path=output,
        apply=False,
    )

    assert audit["write_mode"] == "dry_run"
    assert not output.exists()
    assert not output.with_suffix(".audit.json").exists()


def test_apply_creates_csv_and_audit(monkeypatch, tmp_path):
    setup_fake_dataset(
        monkeypatch,
        tmp_path,
        [{"text": "Need help with my card", "label": 0}],
    )

    output = tmp_path / "banking77.csv"

    audit = banking.prepare(
        output_path=output,
        apply=True,
    )

    audit_path = output.with_suffix(".audit.json")

    assert output.exists()
    assert audit_path.exists()
    assert audit["write_mode"] == "apply"

    saved_audit = json.loads(
        audit_path.read_text(encoding="utf-8")
    )

    assert saved_audit["rows_exported"] == 1


def test_provisional_mapping_never_becomes_training_target(
    monkeypatch,
    tmp_path,
):
    setup_fake_dataset(
        monkeypatch,
        tmp_path,
        [{"text": "Need help with my card", "label": 0}],
    )

    output = tmp_path / "banking77.csv"

    banking.prepare(
        output_path=output,
        apply=True,
    )

    with output.open(
        newline="",
        encoding="utf-8",
    ) as handle:
        record = next(csv.DictReader(handle))

    assert record["intent"] == ""
    assert record["intent_candidate"] == "billing"
    assert record["training_eligible"] == "false"


def test_urgency_is_not_invented(monkeypatch, tmp_path):
    setup_fake_dataset(
        monkeypatch,
        tmp_path,
        [{"text": "Need help with my card", "label": 0}],
    )

    output = tmp_path / "banking77.csv"

    banking.prepare(
        output_path=output,
        apply=True,
    )

    with output.open(
        newline="",
        encoding="utf-8",
    ) as handle:
        record = next(csv.DictReader(handle))

    assert record["urgency"] == ""


def test_existing_outputs_are_protected(monkeypatch, tmp_path):
    setup_fake_dataset(
        monkeypatch,
        tmp_path,
        [{"text": "Need help with my card", "label": 0}],
    )

    output = tmp_path / "banking77.csv"
    audit_path = output.with_suffix(".audit.json")

    output.write_text("existing data", encoding="utf-8")

    with pytest.raises(FileExistsError):
        banking.prepare(
            output_path=output,
            apply=True,
        )

    assert output.read_text(encoding="utf-8") == "existing data"
    assert not audit_path.exists()


def test_duplicates_and_empty_text_are_counted(
    monkeypatch,
    tmp_path,
):
    setup_fake_dataset(
        monkeypatch,
        tmp_path,
        [
            {"text": "Same ticket", "label": 0},
            {"text": "Same ticket", "label": 0},
            {"text": "   ", "label": 0},
            {"text": "Excluded ticket", "label": 1},
        ],
    )

    output = tmp_path / "banking77.csv"

    audit = banking.prepare(
        output_path=output,
        apply=False,
    )

    assert audit["rows_seen"] == 4
    assert audit["rows_exported"] == 2
    assert audit["rows_duplicate"] == 1
    assert audit["rows_empty_text"] == 1



def test_audit_publish_failure_rolls_back_csv(
    monkeypatch,
    tmp_path,
):
    setup_fake_dataset(
        monkeypatch,
        tmp_path,
        [{"text": "Need help with my card", "label": 0}],
    )

    output = tmp_path / "banking77.csv"
    audit_path = output.with_suffix(".audit.json")

    output.write_text("old csv", encoding="utf-8")
    audit_path.write_text("old audit", encoding="utf-8")

    real_replace = banking.os.replace

    
    def failing_replace(source, destination):
        is_new_audit_publish = (
            str(source) == str(
                audit_path.with_name(audit_path.name + ".tmp")
            )
            and str(destination) == str(audit_path)
        )

        if is_new_audit_publish:
            raise OSError("Simulated audit publish failure")

        return real_replace(source, destination)

    monkeypatch.setattr(
        banking.os,
        "replace",
        failing_replace,
    )

    with pytest.raises(
        OSError,
        match="Simulated audit publish failure",
    ):
        banking.prepare(
            output_path=output,
            apply=True,
            overwrite=True,
        )

    assert output.read_text(encoding="utf-8") == "old csv"
    assert audit_path.read_text(encoding="utf-8") == "old audit"

    assert not output.with_name(
        output.name + ".tmp"
    ).exists()

    assert not audit_path.with_name(
        audit_path.name + ".tmp"
    ).exists()


def test_experimental_candidate_export_requires_explicit_opt_in(
    monkeypatch,
    tmp_path,
):
    setup_fake_dataset(
        monkeypatch,
        tmp_path,
        [{"text": "Need help with my card", "label": 0}],
    )

    default_output = tmp_path / "default.csv"
    banking.prepare(output_path=default_output, apply=True)
    with default_output.open(newline="", encoding="utf-8") as handle:
        default_record = next(csv.DictReader(handle))
    assert default_record["intent_experimental_candidate"] == ""

    experimental_output = tmp_path / "experimental.csv"
    audit = banking.prepare(
        output_path=experimental_output,
        apply=True,
        include_experimental_candidate_labels=True,
    )
    with experimental_output.open(newline="", encoding="utf-8") as handle:
        experimental_record = next(csv.DictReader(handle))

    assert experimental_record["intent"] == ""
    assert experimental_record["intent_candidate"] == "billing"
    assert experimental_record["intent_experimental_candidate"] == "billing"
    assert experimental_record["training_eligible"] == "false"
    assert audit["experimental_candidate_label_use_enabled"] is True


def test_experimental_export_does_not_include_needs_review_labels(
    monkeypatch,
    tmp_path,
):
    setup_fake_dataset(
        monkeypatch,
        tmp_path,
        [{"text": "Needs review", "label": 1}],
    )
    monkeypatch.setattr(
        banking,
        "map_source_intent",
        lambda source, label: make_mapping(None, "needs_review", False),
    )

    output = tmp_path / "experimental.csv"
    banking.prepare(
        output_path=output,
        apply=True,
        include_experimental_candidate_labels=True,
    )
    with output.open(newline="", encoding="utf-8") as handle:
        record = next(csv.DictReader(handle))

    assert record["intent_experimental_candidate"] == ""
    assert record["intent"] == ""
    assert record["training_eligible"] == "false"
