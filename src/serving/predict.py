"""Run the first TF-IDF intent baseline with urgency triage and routing."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import joblib

from src.serving.decision_layer import decide_route
from src.serving.safety import security_escalation_reasons
from src.serving.urgency_rules import score_urgency


def predict_ticket(
    text: str,
    *,
    model_path: str | Path,
    review_threshold: float | None = None,
) -> dict[str, Any]:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Ticket text must be a non-empty string")

    model = joblib.load(model_path)
    if not hasattr(model, "predict_proba") or not hasattr(model, "classes_"):
        raise TypeError("The selected baseline must support predict_proba and classes_")

    probabilities_raw = model.predict_proba([text])[0]
    probabilities = {
        str(label): float(probability)
        for label, probability in zip(model.classes_, probabilities_raw, strict=True)
    }
    supported_intents = set(probabilities)
    routing = decide_route(
        probabilities=probabilities,
        review_threshold=review_threshold,
        supported_intents=supported_intents,
        security_escalation_reasons=security_escalation_reasons(text),
    )
    urgency = score_urgency(text)

    return {
        "intent": routing.predicted_intent,
        "intent_confidence": routing.intent_confidence,
        "intent_probabilities": probabilities,
        "urgency": urgency.to_dict(),
        "department": routing.suggested_department,
        "review_required": routing.review_required,
        "review_reasons": list(routing.review_reasons),
        "model_scope": {
            "model": "tfidf_logistic_regression",
            "classes_available": sorted(supported_intents),
            "four_intent_coverage": supported_intents == {"billing", "technical", "complaint", "general"},
            "label_status": "experimental_candidate_mapping",
            "evaluation_status": "banking77_validation_only",
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=Path("artifacts/intent_tfidf_logreg_banking77_candidate.joblib"))
    parser.add_argument("--text", required=True, help="Customer support ticket text")
    parser.add_argument(
        "--review-threshold",
        type=float,
        default=None,
        help="Optional provisional intent threshold (0-1); leave unset until calibrated.",
    )
    args = parser.parse_args()
    result = predict_ticket(args.text, model_path=args.model, review_threshold=args.review_threshold)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
