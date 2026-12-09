from __future__ import annotations

import csv
from pathlib import Path
from types import SimpleNamespace

import pytest

torch = pytest.importorskip("torch")
from torch import nn
from torch.nn import functional as F

from src.data.build_multitask_dataset import build_dataset
from src.models.multitask_distilbert import MultiTaskDistilBERT


class FakeEncoder(nn.Module):
    def __init__(self, hidden_size: int = 8) -> None:
        super().__init__()
        self.config = SimpleNamespace(hidden_size=hidden_size)
        self.embedding = nn.Embedding(32, hidden_size)

    def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor | None = None):
        return SimpleNamespace(last_hidden_state=self.embedding(input_ids))


def _write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _banking_row(index: int, label: str) -> dict[str, object]:
    return {
        "record_id": f"banking_{index}",
        "source_dataset": "banking77",
        "source_version": "candidate-test",
        "text": f"Banking test message number {index} for {label}",
        "intent": "",
        "intent_experimental_candidate": label,
        "intent_mapping_status": "candidate_provisional",
        "training_eligible": "false",
        "split_group_id": f"banking-group-{index}",
    }


def _twcs_row(index: int, intent: str, urgency: str) -> dict[str, object]:
    return {
        "ticket_id": f"ticket-{index}",
        "conversation_id": f"conversation-{index}",
        "text": f"TWCS support example {index} classified as {intent}",
        "intent": intent,
        "urgency": urgency,
        "annotation_status": "completed",
    }


def test_model_has_two_heads_and_ignores_missing_urgency_labels() -> None:
    model = MultiTaskDistilBERT(FakeEncoder())
    input_ids = torch.randint(0, 32, (3, 6))
    intent_labels = torch.tensor([0, 1, 2])
    urgency_labels = torch.tensor([-100, 1, -100])
    output = model(input_ids=input_ids, intent_labels=intent_labels, urgency_labels=urgency_labels)

    assert output["intent_logits"].shape == (3, 4)
    assert output["urgency_logits"].shape == (3, 4)
    assert output["intent_loss"] is not None
    assert output["urgency_loss"] is not None
    expected = F.cross_entropy(output["urgency_logits"][1:2], torch.tensor([1]))
    assert torch.allclose(output["urgency_loss"], expected)


def test_model_returns_no_urgency_loss_when_every_urgency_is_missing() -> None:
    model = MultiTaskDistilBERT(FakeEncoder())
    input_ids = torch.randint(0, 32, (2, 5))
    output = model(
        input_ids=input_ids,
        intent_labels=torch.tensor([0, 1]),
        urgency_labels=torch.tensor([-100, -100]),
    )
    assert output["intent_loss"] is not None
    assert output["urgency_loss"] is None
    assert output["loss"] is not None


def test_model_returns_none_total_loss_when_both_tasks_are_unlabelled() -> None:
    model = MultiTaskDistilBERT(FakeEncoder())
    output = model(input_ids=torch.randint(0, 32, (2, 5)))
    assert output["loss"] is None


def test_model_rejects_out_of_range_observed_label() -> None:
    model = MultiTaskDistilBERT(FakeEncoder())
    with pytest.raises(ValueError, match="outside the head dimension"):
        model(input_ids=torch.randint(0, 32, (1, 5)), intent_labels=torch.tensor([4]))


def test_multitask_dataset_builder_preserves_masks_and_source_provenance(tmp_path: Path) -> None:
    banking_train = tmp_path / "banking_train.csv"
    banking_validation = tmp_path / "banking_validation.csv"
    twcs = tmp_path / "twcs.csv"
    output = tmp_path / "combined"

    _write_csv(banking_train, [_banking_row(i, label) for i, label in enumerate(["billing", "general", "technical", "billing"])])
    _write_csv(banking_validation, [_banking_row(i + 10, label) for i, label in enumerate(["billing", "general", "technical"])])
    twcs_rows = []
    intents = ["billing", "technical", "complaint", "general"]
    urgencies = ["low", "medium", "high"]
    for index in range(20):
        twcs_rows.append(_twcs_row(index, intents[index % 4], urgencies[index % 3]))
    twcs_rows.append({
        "ticket_id": "needs-context",
        "conversation_id": "needs-context-conversation",
        "text": "This example is not labelled and must not be included",
        "intent": "",
        "urgency": "",
        "annotation_status": "needs_context",
    })
    _write_csv(twcs, twcs_rows)

    manifest = build_dataset(banking_train, banking_validation, twcs, output, seed=13, validation_folds=2)
    with (output / "train.csv").open(encoding="utf-8", newline="") as handle:
        train = list(csv.DictReader(handle))
    with (output / "validation.csv").open(encoding="utf-8", newline="") as handle:
        validation = list(csv.DictReader(handle))

    banking_rows = [row for row in train + validation if row["source_dataset"] == "banking77"]
    assert banking_rows
    assert all(row["urgency_id"] == "-100" for row in banking_rows)
    assert all(row["urgency_label_status"] == "not_provided" for row in banking_rows)
    assert {row["intent_label"] for row in train} == set(intents)
    assert manifest["official_banking77_test_split_loaded"] is False
    assert manifest["missing_urgency_classes_in_train"] == ["critical"]
    assert manifest["twcs"]["annotation_status_counts"]["needs_context"] == 1
    assert len({row["group_id"] for row in train if row["source_dataset"] == "twcs"} & {row["group_id"] for row in validation if row["source_dataset"] == "twcs"}) == 0
    assert not ({row["text_sha256"] for row in train} & {row["text_sha256"] for row in validation})


def test_multitask_dataset_builder_rejects_candidate_rows_with_canonical_intent(tmp_path: Path) -> None:
    banking_train = tmp_path / "banking_train.csv"
    banking_validation = tmp_path / "banking_validation.csv"
    twcs = tmp_path / "twcs.csv"
    _write_csv(banking_train, [_banking_row(1, "billing") | {"intent": "billing"}])
    _write_csv(banking_validation, [_banking_row(2, "billing")])
    _write_csv(twcs, [_twcs_row(i, "billing", "low") for i in range(5)])
    with pytest.raises(ValueError, match="canonical intent must remain blank"):
        build_dataset(banking_train, banking_validation, twcs, tmp_path / "combined", validation_folds=2)
