"""Translate model outputs into routes and human-review decisions."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Iterable, Mapping


DEPARTMENT_BY_INTENT: dict[str, str] = {
    "billing": "Billing and Payments",
    "technical": "Technical Support",
    "complaint": "Customer Experience and Escalations",
    "general": "General Support",
}


@dataclass(frozen=True)
class RoutingDecision:
    predicted_intent: str
    intent_confidence: float
    suggested_department: str
    review_required: bool
    review_reasons: tuple[str, ...]
    threshold_status: str

    def to_dict(self) -> dict[str, object]:
        result = asdict(self)
        result["review_reasons"] = list(self.review_reasons)
        return result


def decide_route(
    *,
    probabilities: Mapping[str, float],
    review_threshold: float | None = None,
    supported_intents: set[str] | None = None,
    unsupported_language: bool = False,
    needs_context: bool = False,
    security_escalation_reasons: Iterable[str] = (),
) -> RoutingDecision:
    """Choose a department suggestion and decide whether to flag for review.

    No threshold is assumed. Until a validation-derived threshold is passed,
    every prediction is explicitly marked for review.
    """
    if not probabilities:
        raise ValueError("probabilities must contain at least one intent score")
    if any(not isinstance(value, (float, int)) or value < 0 for value in probabilities.values()):
        raise ValueError("probabilities must be non-negative numeric values")
    if review_threshold is not None and not 0.0 <= review_threshold <= 1.0:
        raise ValueError("review_threshold must be between 0 and 1")

    predicted_intent = max(probabilities, key=probabilities.get)
    confidence = float(probabilities[predicted_intent])
    if not 0.0 <= confidence <= 1.0:
        raise ValueError("intent probabilities must be between 0 and 1")

    reasons: list[str] = []
    security_reasons = tuple(security_escalation_reasons)
    if review_threshold is None:
        reasons.append("confidence_threshold_not_configured")
    elif confidence < review_threshold:
        reasons.append("low_intent_confidence")

    if supported_intents is not None and set(DEPARTMENT_BY_INTENT) - supported_intents:
        reasons.append("model_does_not_cover_all_four_intents")
    if predicted_intent not in DEPARTMENT_BY_INTENT:
        reasons.append("predicted_intent_has_no_department_mapping")
    if unsupported_language:
        reasons.append("unsupported_or_uncertain_language")
    if needs_context:
        reasons.append("missing_or_ambiguous_context")
    if security_reasons:
        reasons.append(
            "security_or_fraud_escalation:" + ",".join(security_reasons)
        )

    department = (
        "Human Review Queue"
        if security_reasons
        else DEPARTMENT_BY_INTENT.get(predicted_intent, "Human Review Queue")
    )
    return RoutingDecision(
        predicted_intent=predicted_intent,
        intent_confidence=confidence,
        suggested_department=department,
        review_required=bool(reasons),
        review_reasons=tuple(reasons),
        threshold_status="not_configured" if review_threshold is None else "provisional_or_validation_configured",
    )
