"""Run the experimental two-head DistilBERT classifier."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import torch

from src.serving.decision_layer import decide_route
from src.models.multitask_distilbert import MultiTaskDistilBERT
from src.serving.safety import security_escalation_reasons

INTENT_ORDER = ["billing", "technical", "complaint", "general"]
URGENCY_ORDER = ["low", "medium", "high", "critical"]


def predict_ticket(text: str, model_dir: str | Path, *, local_files_only: bool = True) -> dict[str, Any]:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Ticket text must be a non-empty string")
    try:
        from transformers import AutoTokenizer
    except ImportError as exc:
        raise ImportError("Install ML dependencies with: pip install -r requirements-ml.txt") from exc

    model_dir = Path(model_dir)
    required = [model_dir / "encoder", model_dir / "multitask_model.pt", model_dir / "labels.json", model_dir / "training_summary.json"]
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        raise FileNotFoundError(f"Incomplete DistilBERT model directory; missing: {missing}")
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    summary = json.loads((model_dir / "training_summary.json").read_text(encoding="utf-8"))
    tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=local_files_only)
    model = MultiTaskDistilBERT.from_pretrained(model_dir / "encoder", local_files_only=True).to(device)
    checkpoint = torch.load(model_dir / "multitask_model.pt", map_location=device, weights_only=True)
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()
    max_length = int(summary.get("max_length", 128))
    tokens = tokenizer(text, truncation=True, padding="max_length", max_length=max_length, return_tensors="pt")
    tokens = {key: value.to(device) for key, value in tokens.items()}
    with torch.no_grad():
        output = model(input_ids=tokens["input_ids"], attention_mask=tokens["attention_mask"])
        intent_probs = torch.softmax(output["intent_logits"][0], dim=-1).cpu().tolist()
        urgency_logits = output["urgency_logits"][0].clone()
        missing_urgencies = set(summary.get("missing_urgency_classes_in_train", []))
        for index, label in enumerate(URGENCY_ORDER):
            if label in missing_urgencies:
                urgency_logits[index] = -torch.inf
        urgency_probs = torch.softmax(urgency_logits, dim=-1).cpu().tolist()

    intent_probability_map = {label: float(intent_probs[index]) for index, label in enumerate(INTENT_ORDER)}
    urgency_probability_map = {label: float(urgency_probs[index]) for index, label in enumerate(URGENCY_ORDER)}
    routing = decide_route(
        probabilities=intent_probability_map,
        review_threshold=None,
        supported_intents=set(INTENT_ORDER),
        security_escalation_reasons=security_escalation_reasons(text),
    )
    review_reasons = list(routing.review_reasons)
    if missing_urgencies:
        review_reasons.append("urgency_classes_missing_from_training:" + ",".join(sorted(missing_urgencies)))
    review_reasons.append("experimental_model_labels_not_gold")
    urgency_id = int(max(range(len(urgency_probs)), key=lambda index: urgency_probs[index]))

    return {
        "intent": routing.predicted_intent,
        "intent_confidence": routing.intent_confidence,
        "intent_probabilities": intent_probability_map,
        "urgency": {
            "urgency": URGENCY_ORDER[urgency_id],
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
            "intent_classes": INTENT_ORDER,
            "urgency_classes": URGENCY_ORDER,
            "missing_urgency_classes_in_training": sorted(missing_urgencies),
            "untrained_urgency_classes_masked_from_prediction": sorted(missing_urgencies),
            "label_status": "experimental_candidate_and_first_pass_annotations",
            "evaluation_status": "source_specific_validation_only",
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, default=Path("experiments/multitask_distilbert_v1"))
    parser.add_argument("--text", required=True)
    parser.add_argument("--allow-download", action="store_true", help="Allow loading tokenizer files from Hugging Face if not cached locally")
    args = parser.parse_args()
    print(json.dumps(predict_ticket(args.text, args.model_dir, local_files_only=not args.allow_download), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
