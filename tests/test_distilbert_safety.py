
import json
import sys
from types import ModuleType

import torch

from src.serving import predict_multitask_distilbert as predictor


class FakeTokenizer:
    def __call__(
        self,
        text,
        truncation,
        padding,
        max_length,
        return_tensors,
    ):
        return {
            "input_ids": torch.ones((1, max_length), dtype=torch.long),
            "attention_mask": torch.ones((1, max_length), dtype=torch.long),
        }


class FakeAutoTokenizer:
    @classmethod
    def from_pretrained(cls, *args, **kwargs):
        return FakeTokenizer()


class FakeModel:
    def to(self, device):
        return self

    def load_state_dict(self, state_dict):
        return None

    def eval(self):
        return self

    def __call__(self, input_ids, attention_mask):
        batch_size = input_ids.shape[0]

        # Intentionally give billing a very high confidence.
        return {
            "intent_logits": torch.tensor(
                [[9.0, 0.0, 0.0, 0.0]]
            ).repeat(batch_size, 1),
            "urgency_logits": torch.tensor(
                [[0.0, 9.0, 0.0, 0.0]]
            ).repeat(batch_size, 1),
        }


class FakeMultiTaskDistilBERT:
    @classmethod
    def from_pretrained(cls, *args, **kwargs):
        return FakeModel()


def test_distilbert_security_signal_overrides_high_confidence_route(
    tmp_path,
    monkeypatch,
):
    model_dir = tmp_path / "fake_distilbert"
    encoder_dir = model_dir / "encoder"

    encoder_dir.mkdir(parents=True)

    (model_dir / "multitask_model.pt").write_bytes(b"fake checkpoint")
    (model_dir / "labels.json").write_text("{}", encoding="utf-8")
    (model_dir / "training_summary.json").write_text(
        json.dumps({
            "max_length": 16,
            "missing_urgency_classes_in_train": [],
        }),
        encoding="utf-8",
    )

    # Mock tokenizer import and model loading. No real model download
    # or checkpoint is needed for this routing integration test.
    fake_transformers = ModuleType("transformers")
    fake_transformers.AutoTokenizer = FakeAutoTokenizer
    monkeypatch.setitem(sys.modules, "transformers", fake_transformers)

    monkeypatch.setattr(
        predictor,
        "MultiTaskDistilBERT",
        FakeMultiTaskDistilBERT,
    )
    monkeypatch.setattr(
        predictor.torch,
        "load",
        lambda *args, **kwargs: {"state_dict": {}},
    )
    monkeypatch.setattr(
        predictor.torch.cuda,
        "is_available",
        lambda: False,
    )

    result = predictor.predict_ticket(
        "Someone accessed my account and made an unauthorized payment.",
        model_dir,
    )

    # Model predicts billing with very high confidence, but the
    # security signal must override the department suggestion.
    assert result["intent"] == "billing"
    assert result["intent_confidence"] > 0.9
    assert result["department"] == "Human Review Queue"
    assert result["review_required"] is True
    assert any(
        reason.startswith("security_or_fraud_escalation:")
        for reason in result["review_reasons"]
    )
