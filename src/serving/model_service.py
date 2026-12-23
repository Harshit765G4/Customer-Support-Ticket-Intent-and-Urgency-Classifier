"""Load a saved multi-task DistilBERT checkpoint once and serve ticket predictions."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import torch

from src.models.multitask_distilbert import MultiTaskDistilBERT
from src.serving.decision_layer import decide_route
from src.serving.safety import security_escalation_reasons

INTENT_ORDER = ["billing", "technical", "complaint", "general"]
URGENCY_ORDER = ["low", "medium", "high", "critical"]


class DistilBERTTicketPredictor:
    """Stateful inference service for one saved experiment checkpoint.

    The tokenizer, encoder and task heads are loaded once when this object is
    constructed. Repeated API requests reuse them instead of reloading files.
    """

    def __init__(
        self,
        model_dir: str | Path,
        *,
        device: str = "auto",
        local_files_only: bool = True,
    ) -> None:
        self.model_dir = Path(model_dir)
        required = [
            self.model_dir / "encoder",
            self.model_dir / "multitask_model.pt",
            self.model_dir / "labels.json",
            self.model_dir / "training_summary.json",
        ]
        missing = [str(path) for path in required if not path.exists()]
        if missing:
            raise FileNotFoundError(
                f"Incomplete DistilBERT model directory; missing: {missing}"
            )

        if device == "auto":
            self.device = torch.device(
                "cuda" if torch.cuda.is_available() else "cpu"
            )
        elif device == "cuda":
            if not torch.cuda.is_available():
                raise RuntimeError("CUDA was requested but is not available")
            self.device = torch.device("cuda")
        elif device == "cpu":
            self.device = torch.device("cpu")
        else:
            raise ValueError("device must be one of: auto, cpu, cuda")

        try:
            from transformers import AutoTokenizer
        except ImportError as exc:  # pragma: no cover - depends on optional ML install
            raise ImportError(
                "Install model dependencies with: pip install -r requirements-ml.txt"
            ) from exc

        self.summary: dict[str, Any] = json.loads(
            (self.model_dir / "training_summary.json").read_text(encoding="utf-8")
        )
        labels = json.loads(
            (self.model_dir / "labels.json").read_text(encoding="utf-8")
        )
        self.intent_order = labels.get("intent_order", INTENT_ORDER)
        self.urgency_order = labels.get("urgency_order", URGENCY_ORDER)
        if self.intent_order != INTENT_ORDER or self.urgency_order != URGENCY_ORDER:
            raise ValueError(
                "Checkpoint label order does not match the API's supported taxonomy"
            )

        self.tokenizer = AutoTokenizer.from_pretrained(
            self.model_dir,
            local_files_only=local_files_only,
        )
        self.model = MultiTaskDistilBERT.from_pretrained(
            self.model_dir / "encoder",
            local_files_only=True,
        ).to(self.device)
        checkpoint = torch.load(
            self.model_dir / "multitask_model.pt",
            map_location=self.device,
            weights_only=True,
        )
        self.model.load_state_dict(checkpoint["state_dict"])
        self.model.eval()

        self.max_length = int(self.summary.get("max_length", 128))
        if self.max_length < 8:
            raise ValueError("Checkpoint max_length is implausibly small")
        self.missing_urgencies = set(
            self.summary.get("missing_urgency_classes_in_train", [])
        )
        self.model_version = self.model_dir.name
        self.experiment = self.summary.get("experiment", "experimental_multitask_distilbert")

    def metadata(self) -> dict[str, Any]:
        """Return safe model metadata without exposing filesystem paths."""
        return {
            "model_version": self.model_version,
            "experiment": self.experiment,
            "device": str(self.device),
            "intent_classes": list(self.intent_order),
            "urgency_classes": [
                label for label in self.urgency_order
                if label not in self.missing_urgencies
            ],
            "masked_urgency_classes": sorted(self.missing_urgencies),
            "confidence_calibrated": False,
            "human_review_required": True,
            "experimental_only": True,
        }

    def predict(self, text: str) -> dict[str, Any]:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Ticket text must be a non-empty string")
        if len(text) > 10_000:
            raise ValueError("Ticket text exceeds the 10000-character limit")

        tokens = self.tokenizer(
            text,
            truncation=True,
            padding="max_length",
            max_length=self.max_length,
            return_tensors="pt",
        )
        tokens = {key: value.to(self.device) for key, value in tokens.items()}

        with torch.inference_mode():
            output = self.model(
                input_ids=tokens["input_ids"],
                attention_mask=tokens["attention_mask"],
            )
            intent_probs = torch.softmax(
                output["intent_logits"][0], dim=-1
            ).cpu().tolist()
            urgency_logits = output["urgency_logits"][0].clone()
            for index, label in enumerate(self.urgency_order):
                if label in self.missing_urgencies:
                    urgency_logits[index] = -torch.inf
            if not torch.isfinite(urgency_logits).any():
                raise RuntimeError("No urgency classes are available for prediction")
            urgency_probs = torch.softmax(urgency_logits, dim=-1).cpu().tolist()

        intent_probability_map = {
            label: float(intent_probs[index])
            for index, label in enumerate(self.intent_order)
        }
        urgency_probability_map = {
            label: float(urgency_probs[index])
            for index, label in enumerate(self.urgency_order)
        }

        # No validation-derived confidence threshold exists yet. The decision
        # layer therefore flags every result for a human decision.
        routing = decide_route(
            probabilities=intent_probability_map,
            review_threshold=None,
            supported_intents=set(self.intent_order),
            security_escalation_reasons=security_escalation_reasons(text),
        )
        review_reasons = list(routing.review_reasons)
        if self.missing_urgencies:
            review_reasons.append(
                "urgency_classes_missing_from_training:"
                + ",".join(sorted(self.missing_urgencies))
            )
        review_reasons.append("experimental_model_labels_not_gold")

        urgency_id = max(
            range(len(urgency_probs)),
            key=lambda index: urgency_probs[index],
        )
        return {
            "model_version": self.model_version,
            "intent": routing.predicted_intent,
            "intent_confidence": routing.intent_confidence,
            "intent_probabilities": intent_probability_map,
            "urgency": {
                "urgency": self.urgency_order[urgency_id],
                "urgency_confidence": float(urgency_probs[urgency_id]),
                "urgency_probabilities": urgency_probability_map,
                "calibrated": False,
                "requires_validation": True,
            },
            "department": routing.suggested_department,
            "review_required": True,
            "review_reasons": review_reasons,
            "model_scope": {
                "model": "distilbert_shared_encoder_multitask_experimental",
                "experiment": self.experiment,
                "intent_classes": list(self.intent_order),
                "urgency_classes": list(self.urgency_order),
                "missing_urgency_classes_in_training": sorted(self.missing_urgencies),
                "untrained_urgency_classes_masked_from_prediction": sorted(
                    self.missing_urgencies
                ),
                "label_status": "experimental_ai_weak_labels_and_first_pass_annotations",
                "evaluation_status": "source_specific_validation_only",
            },
        }
