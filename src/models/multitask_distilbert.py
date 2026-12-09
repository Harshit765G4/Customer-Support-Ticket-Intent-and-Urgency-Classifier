"""Shared-encoder DistilBERT with independent intent and urgency heads."""
from __future__ import annotations

from typing import Any

import torch
from torch import nn
from torch.nn import functional as F


class MultiTaskDistilBERT(nn.Module):
    """A DistilBERT encoder with four-way intent and urgency classifiers.

    Labels use ``-100`` to represent a missing target. Each head computes
    its loss only over rows with an observed label, so Banking77 rows can
    train the intent head without contributing artificial urgency labels.
    """

    def __init__(
        self,
        encoder: nn.Module,
        *,
        num_intents: int = 4,
        num_urgencies: int = 4,
        dropout: float = 0.2,
    ) -> None:
        super().__init__()
        if num_intents < 2 or num_urgencies < 2:
            raise ValueError("Both classification heads require at least two classes")
        config = getattr(encoder, "config", None)
        hidden_size = getattr(config, "hidden_size", None)
        if not isinstance(hidden_size, int) or hidden_size <= 0:
            raise ValueError("Encoder must expose config.hidden_size")
        self.encoder = encoder
        self.dropout = nn.Dropout(dropout)
        self.intent_head = nn.Linear(hidden_size, num_intents)
        self.urgency_head = nn.Linear(hidden_size, num_urgencies)

    @staticmethod
    def _masked_cross_entropy(
        logits: torch.Tensor,
        labels: torch.Tensor | None,
        class_weights: torch.Tensor | None = None,
    ) -> torch.Tensor | None:
        if labels is None:
            return None
        if labels.ndim != 1 or labels.shape[0] != logits.shape[0]:
            raise ValueError("Labels must be a one-dimensional tensor matching the batch size")
        valid_mask = labels.ne(-100)
        if not torch.any(valid_mask):
            return None
        valid_labels = labels[valid_mask].long()
        if torch.any(valid_labels < 0) or torch.any(valid_labels >= logits.shape[-1]):
            raise ValueError("Observed labels contain a class index outside the head dimension")
        weights = class_weights.to(logits.device, dtype=logits.dtype) if class_weights is not None else None
        return F.cross_entropy(logits[valid_mask], valid_labels, weight=weights)

    def forward(
        self,
        input_ids: torch.Tensor,
        attention_mask: torch.Tensor | None = None,
        intent_labels: torch.Tensor | None = None,
        urgency_labels: torch.Tensor | None = None,
        intent_class_weights: torch.Tensor | None = None,
        urgency_class_weights: torch.Tensor | None = None,
    ) -> dict[str, torch.Tensor | None]:
        encoder_output: Any = self.encoder(input_ids=input_ids, attention_mask=attention_mask)
        if hasattr(encoder_output, "last_hidden_state"):
            hidden_states = encoder_output.last_hidden_state
        elif isinstance(encoder_output, (tuple, list)) and encoder_output:
            hidden_states = encoder_output[0]
        else:
            raise TypeError("Encoder output must expose last_hidden_state or tuple[0]")
        pooled = self.dropout(hidden_states[:, 0, :])
        intent_logits = self.intent_head(pooled)
        urgency_logits = self.urgency_head(pooled)
        intent_loss = self._masked_cross_entropy(intent_logits, intent_labels, intent_class_weights)
        urgency_loss = self._masked_cross_entropy(urgency_logits, urgency_labels, urgency_class_weights)
        available_losses = [loss for loss in (intent_loss, urgency_loss) if loss is not None]
        total_loss = torch.stack(available_losses).sum() if available_losses else None
        return {
            "loss": total_loss,
            "intent_loss": intent_loss,
            "urgency_loss": urgency_loss,
            "intent_logits": intent_logits,
            "urgency_logits": urgency_logits,
        }

    @classmethod
    def from_pretrained(
        cls,
        model_name_or_path: str,
        *,
        num_intents: int = 4,
        num_urgencies: int = 4,
        dropout: float = 0.2,
        local_files_only: bool = False,
    ) -> "MultiTaskDistilBERT":
        try:
            from transformers import AutoModel
        except ImportError as exc:  # pragma: no cover - exercised on ML environment
            raise ImportError(
                "Install the optional ML dependencies with: pip install -r requirements-ml.txt"
            ) from exc
        encoder = AutoModel.from_pretrained(
            model_name_or_path,
            local_files_only=local_files_only,
        )
        return cls(encoder, num_intents=num_intents, num_urgencies=num_urgencies, dropout=dropout)
