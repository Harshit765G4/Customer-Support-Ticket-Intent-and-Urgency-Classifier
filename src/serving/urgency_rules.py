"""Conservative, explainable urgency heuristic for the first prototype.

This is a weak baseline only. It does not create training labels and its
outputs are not calibrated probabilities. Human impact/context can override it.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Iterable


@dataclass(frozen=True)
class UrgencyResult:
    urgency: str
    method: str
    matched_rules: tuple[str, ...]
    explanation: str
    calibrated: bool = False
    requires_validation: bool = True

    def to_dict(self) -> dict[str, object]:
        result = asdict(self)
        result["matched_rules"] = list(self.matched_rules)
        return result


_RULES: dict[str, tuple[tuple[str, ...], ...]] = {
    "critical": (
        (
            "account_compromise",
            r"\b(account (?:has been )?(?:hacked|compromised)|someone (?:hacked|accessed) my account|account takeover)\b",
        ),
        (
            "unauthorised_financial_activity",
            r"\b(unauthori[sz]ed|fraudulent|unknown) (?:transaction|payment|withdrawal|transfer)\b",
        ),
        (
            "active_fraud_or_theft",
            r"\b(money (?:is )?(?:being stolen|missing due to fraud)|card (?:was )?stolen|identity theft|ongoing fraud|security breach)\b",
        ),
    ),
    "high": (
        (
            "complete_service_blockage",
            r"\b(service (?:is )?down|system (?:is )?down|completely unable to access|locked out of (?:my )?account)\b",
        ),
        (
            "time_critical_deadline",
            r"\b(deadline (?:is )?(?:today|tomorrow)|payment due today|must be (?:fixed|resolved) today)\b",
        ),
        (
            "urgent_explicit_request",
            r"\b(urgent(?:ly)?|immediately|asap|right away|emergency)\b",
        ),
        (
            "no_workaround_or_repeated_failure",
            r"\b(no workaround|nothing works|keeps? failing|failed repeatedly|repeatedly (?:fails|failing))\b",
        ),
        (
            "work_or_business_stopped",
            r"\b(cannot work|can't work|business (?:is )?stopped|unable to operate)\b",
        ),
    ),
    "medium": (
        (
            "payment_or_transaction_problem",
            r"\b(payment failed|failed payment|charged twice|duplicate charge|duplicate payment|transfer (?:failed|pending)|refund not received)\b",
        ),
        (
            "access_or_functionality_problem",
            r"\b(not working|doesn't work|does not work|can't log ?in|cannot log ?in|unable to sign in|error message)\b",
        ),
        (
            "delayed_or_missing_service",
            r"\b(delayed|hasn't arrived|has not arrived|not received|still waiting|stuck pending)\b",
        ),
    ),
}

_COMPILED: dict[str, tuple[tuple[str, re.Pattern[str]], ...]] = {
    level: tuple((rule_id, re.compile(pattern, re.IGNORECASE)) for rule_id, pattern in entries)
    for level, entries in _RULES.items()
}


def score_urgency(text: str) -> UrgencyResult:
    """Return a conservative urgency category with transparent rule evidence.

    Priority is critical > high > medium > low. Negative sentiment alone is
    deliberately not considered an urgency signal.
    """
    if not isinstance(text, str) or not text.strip():
        return UrgencyResult(
            urgency="medium",
            method="linguistic_rules_v0",
            matched_rules=("empty_or_missing_text",),
            explanation="Text is empty; context is insufficient, so manual review is required.",
        )

    normalized = " ".join(text.split())
    for level in ("critical", "high", "medium"):
        matches = tuple(
            rule_id for rule_id, pattern in _COMPILED[level] if pattern.search(normalized)
        )
        if matches:
            return UrgencyResult(
                urgency=level,
                method="linguistic_rules_v0",
                matched_rules=matches,
                explanation=(
                    f"Matched {len(matches)} {level}-level impact/time-sensitivity cue(s). "
                    "This is a heuristic prediction, not a validated urgency label."
                ),
            )

    return UrgencyResult(
        urgency="low",
        method="linguistic_rules_v0",
        matched_rules=("no_explicit_impact_cue",),
        explanation=(
            "No explicit high-impact or time-sensitive cue was found. "
            "Low is a provisional default; verify context before acting."
        ),
    )
