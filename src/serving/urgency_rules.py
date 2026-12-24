"""Explainable linguistic urgency baseline.

The score is a deterministic severity index (0-100), not a probability,
confidence estimate, SLA, or substitute for human adjudication.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class UrgencyResult:
    urgency: str
    score: int
    method: str
    matched_rules: tuple[str, ...]
    explanation: str
    calibrated: bool = False
    requires_validation: bool = True

    @property
    def matched_cues(self) -> tuple[str, ...]:
        """Stable public name for the cue identifiers used by the heuristic."""
        return self.matched_rules

    def to_dict(self) -> dict[str, object]:
        result = asdict(self)
        result["matched_rules"] = list(self.matched_rules)
        result["matched_cues"] = list(self.matched_cues)
        return result


# A level is selected by the highest supported tier. Multiple independent
# matched cues raise the severity index slightly within that tier.
_RULES: dict[str, tuple[tuple[str, str], ...]] = {
    "critical": (
        (
            "active_account_compromise",
            r"\b(someone (?:is accessing|is logging into) (?:my )?account|"
            r"account (?:is )?(?:currently )?(?:being accessed|under attack)|"
            r"account takeover (?:is )?(?:in progress|ongoing))\b",
        ),
        (
            "ongoing_unauthorised_financial_activity",
            r"\b(unauthori[sz]ed transactions? (?:are )?(?:continuing|still happening|being made)|"
            r"unauthori[sz]ed transfers? (?:are )?(?:continuing|still happening|being made)|"
            r"fraudulent transactions? (?:are )?(?:continuing|still happening)|"
            r"money (?:is )?(?:currently )?(?:being stolen|taken)|"
            r"someone is draining my account|active fraud is continuing)\b",
        ),
    ),
    "high": (
        (
            "account_compromise_reported",
            r"\b(account (?:has been |was |is )?(?:hacked|compromised)|"
            r"someone (?:hacked|accessed|logged into) (?:my )?account|"
            r"account takeover|unauthori[sz]ed access to (?:my )?account|"
            r"(?:unknown|unrecognised|unrecognized) device "
            r"(?:accessed|logged into) (?:my )?account)\b",
        ),
        (
            "unauthorised_financial_activity_reported",
            r"\b(?:unauthori[sz]ed|fraudulent|unrecognised|unrecognized|"
            r"unknown|suspicious) (?:card )?"
            r"(?:transactions?|payments?|withdrawals?|transfers?|charges?|debits?)\b",
        ),
        (
            "suspected_fraud_or_misuse",
            r"\b(?:suspect(?:ed)?|possible|potential) "
            r"(?:fraud|unauthori[sz]ed (?:transaction|payment|activity)|"
            r"card misuse)\b",
        ),
        (
            "identity_theft_reported",
            r"\b(identity theft|my identity was stolen|someone stole my identity)\b",
        ),
        (
            "lost_or_stolen_card_or_device",
            r"\blost my (?:bank )?(?:card|phone|device)\b|"
            r"\bmy (?:bank )?(?:card|phone|device) (?:was|has been|is) "
            r"(?:lost|stolen|missing)\b|"
            r"\b(?:card|phone|device) (?:was|has been) (?:lost|stolen|missing)\b",
        ),
        (
            "complete_service_blockage",
            r"\b(service (?:is )?down|system (?:is )?down|"
            r"completely unable to access|locked out of (?:my )?account)\b",
        ),
        (
            "time_critical_deadline",
            r"\b(deadline (?:is )?(?:today|tomorrow)|payment due today|"
            r"must be (?:fixed|resolved) today|due in the next 24 hours)\b",
        ),
        (
            "no_workaround_or_repeated_failure",
            r"\b(no workaround|nothing works|keeps? failing|"
            r"failed repeatedly|repeatedly (?:fails|failing))\b",
        ),
        (
            "work_or_business_stopped",
            r"\b(cannot work|can't work|business (?:is )?stopped|"
            r"unable to operate)\b",
        ),
    ),
    "medium": (
        (
            "payment_or_transaction_problem",
            r"\b(payment failed|failed payment|charged twice|duplicate charge|"
            r"duplicate payment|transfer (?:failed|pending)|refund not received)\b",
        ),
        (
            "access_or_functionality_problem",
            r"\b(not working|doesn't work|does not work|can't log ?in|"
            r"cannot log ?in|unable to sign in|error message)\b",
        ),
        (
            "delayed_or_missing_service",
            r"\b(delayed|hasn't arrived|has not arrived|not received|"
            r"still waiting|stuck pending)\b",
        ),
    ),
}

_COMPILED: dict[str, tuple[tuple[str, re.Pattern[str]], ...]] = {
    level: tuple(
        (rule_id, re.compile(pattern, re.IGNORECASE))
        for rule_id, pattern in entries
    )
    for level, entries in _RULES.items()
}

_NEGATION_BEFORE_CUE = re.compile(
    r"\b(?:do not|don't|does not|doesn't|did not|didn't|"
    r"not(?:\s+been)?|never(?:\s+been)?|no|"
    r"is not|isn't|was not|wasn't|were not|weren't|"
    r"has not|hasn't|have not|haven't|had not|hadn't|without)"
    r"\s+(?:\w+\s+){0,2}$",
    re.IGNORECASE,
)

_SCORE_BASE = {
    "critical": 90,
    "high": 70,
    "medium": 40,
}
_SCORE_CAP = {
    "critical": 100,
    "high": 89,
    "medium": 64,
}
_METHOD = "linguistic_rules_v1"


def _is_negated(text: str, match_start: int) -> bool:
    """Ignore a cue directly preceded by a short, explicit negation."""
    context = text[max(0, match_start - 48):match_start]
    return bool(_NEGATION_BEFORE_CUE.search(context))


def _matched_rules(text: str, level: str) -> tuple[str, ...]:
    matches: list[str] = []
    for rule_id, pattern in _COMPILED[level]:
        match = pattern.search(text)
        if match and not _is_negated(text, match.start()):
            matches.append(rule_id)
    return tuple(matches)


def _severity_score(level: str, cue_count: int) -> int:
    """Return a deterministic severity index, never a calibrated probability."""
    base = _SCORE_BASE[level]
    return min(base + max(0, cue_count - 1) * 5, _SCORE_CAP[level])


def score_urgency(text: str) -> UrgencyResult:
    """Return a conservative urgency category, score and transparent cue IDs.

    Priority is Critical > High > Medium > Low. Explicit urgency words such as
    "urgent" or "ASAP" are not independent impact cues. Negative sentiment
    alone is not an urgency signal.
    """
    if not isinstance(text, str) or not text.strip():
        return UrgencyResult(
            urgency="medium",
            score=50,
            method=_METHOD,
            matched_rules=("empty_or_missing_text",),
            explanation=(
                "Text is empty; impact cannot be assessed. "
                "Manual review is required."
            ),
        )

    normalized = " ".join(text.split())
    for level in ("critical", "high", "medium"):
        matches = _matched_rules(normalized, level)
        if matches:
            return UrgencyResult(
                urgency=level,
                score=_severity_score(level, len(matches)),
                method=_METHOD,
                matched_rules=matches,
                explanation=(
                    f"Matched {len(matches)} {level}-level impact/time-sensitivity "
                    "cue(s). The score is a heuristic severity index, not a "
                    "calibrated probability; verify context before acting."
                ),
            )

    return UrgencyResult(
        urgency="low",
        score=15,
        method=_METHOD,
        matched_rules=("no_explicit_impact_cue",),
        explanation=(
            "No explicit impact or time-sensitivity cue was found. "
            "Low is a provisional default; verify context before acting."
        ),
    )
