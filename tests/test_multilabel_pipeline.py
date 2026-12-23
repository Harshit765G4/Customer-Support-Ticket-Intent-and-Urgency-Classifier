import csv
import json

import pytest

from src.data.build_multilabel_dataset import build_dataset
from src.data.split_multilabel_gold import create_splits


def _write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _gold_rows(groups_per_label=7):
    rows = []
    intents = ["billing", "technical", "complaint", "general"]
    for label in intents:
        for index in range(groups_per_label):
            rows.append({
                "ticket_id": f"{label}_{index}",
                "conversation_id": f"{label}_conversation_{index}",
                "text": f"I need help with {label} issue {index}",
                "intent": label,
                "secondary_intents": "technical" if label == "billing" else "",
                "urgency": "medium",
                "source": "test",
                "label_quality": "gold_human",
            })
    return rows


def test_multilabel_dataset_builder_and_group_split(tmp_path):
    gold = tmp_path / "gold.csv"
    _write_csv(gold, _gold_rows())
    dataset = tmp_path / "multilabel.csv"
    manifest = build_dataset(gold, dataset)
    assert manifest["rows"] == 28
    assert manifest["rows_with_secondary_intents"] == 7
    assert manifest["secondary_intent_counts"] == {"technical": 7}

    split_dir = tmp_path / "split"
    split_manifest = create_splits(dataset, split_dir, seed=42)
    assert split_manifest["conversation_group_overlap"] is False
    assert split_manifest["all_labels_present_in_each_split"] is True
    assert split_manifest["test_set_frozen"] is True
    assert json.loads((split_dir / "manifest.json").read_text())["split_sha256"] == split_manifest["split_sha256"]

    with (split_dir / "train.csv").open(newline="", encoding="utf-8") as handle:
        train_rows = list(csv.DictReader(handle))
    assert all(row["label_quality"] == "gold_human" for row in train_rows)


def test_multilabel_builder_rejects_non_gold_rows(tmp_path):
    source = tmp_path / "input.csv"
    rows = _gold_rows(1)
    rows[0]["label_quality"] = "silver"
    _write_csv(source, rows)
    with pytest.raises(ValueError, match="Non-gold row"):
        build_dataset(source, tmp_path / "out.csv")


def test_multilabel_builder_rejects_primary_repeated_as_secondary(tmp_path):
    source = tmp_path / "input.csv"
    rows = _gold_rows(1)
    rows[0]["secondary_intents"] = rows[0]["intent"]
    _write_csv(source, rows)
    with pytest.raises(ValueError, match="repeat the primary"):
        build_dataset(source, tmp_path / "out.csv")


def test_multilabel_split_refuses_overwrite(tmp_path):
    source = tmp_path / "input.csv"
    rows = _gold_rows()
    # Builder-compatible format.
    _write_csv(source, [{
        "ticket_id": row["ticket_id"], "conversation_id": row["conversation_id"],
        "text": row["text"], "primary_intent": row["intent"],
        "secondary_intents": row["secondary_intents"], "intent_labels": row["intent"],
        "label_quality": row["label_quality"], "source": row["source"],
    } for row in rows])
    output = tmp_path / "split"
    create_splits(source, output)
    with pytest.raises(FileExistsError):
        create_splits(source, output)
