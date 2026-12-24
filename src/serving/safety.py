"""High-recall human-escalation checks for security and fraud signals.

These rules do not classify intent or create urgency labels. They prevent
automatic department routing when a message contains a possible security,
fraud, theft, phishing or account-compromise signal. Human review resolves
ambiguous matches; false-positive escalation is preferred to unsafe routing.
"""

from __future__ import annotations

import re


_SECURITY_ESCALATION_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "account_compromise",
        re.compile(
            r"\b(account (?:has been )?(?:hacked|compromised)|"
            r"someone (?:hacked|accessed|logged into|is accessing|is logging into) "
            r"(?:my )?account|account takeover|"
            r"unauthori[sz]ed access to (?:my )?account|"
            r"(?:unknown|unrecognised|unrecognized) device "
            r"(?:accessed|logged into) (?:my )?account|"
            r"login from an? (?:unknown|unrecognised|unrecognized) device)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "unauthorised_financial_activity",
        re.compile(
            r"\b(?:unauthori[sz]ed|fraudulent|unknown|suspicious|"
            r"unrecognised|unrecognized) (?:card )?"
            r"(?:transactions?|payments?|withdrawals?|transfers?|charges?|debits?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "theft_or_identity_fraud",
        re.compile(
            r"\b(?:(?:my )?(?:bank )?(?:card|phone|device) "
            r"(?:(?:was|has been) )?(?:lost|stolen|missing)|"
            r"lost my (?:bank )?(?:card|phone|device)|"
            r"identity theft|(?:ongoing|active) fraud|"
            r"money (?:is )?(?:currently )?(?:being stolen|taken)|"
            r"someone is draining my account|"
            r"unauthori[sz]ed transactions? (?:are )?continuing)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "scam_or_phishing",
        re.compile(
            r"\b(phishing|phishing link|"
            r"(?:someone|a person|a caller) impersonat(?:ing|ed) "
            r"(?:my )?(?:bank|support|the bank)|"
            r"(?:bank|support) impersonation|"
            r"tricked me into sharing (?:my )?(?:otp|one[- ]time password|pin)|"
            r"asked me to share (?:my )?(?:otp|one[- ]time password|pin)|"
            r"scam(?:med)? (?:call|message|text|link))\b",
            re.IGNORECASE,
        ),
    ),
)


def security_escalation_reasons(text: str) -> tuple[str, ...]:
    """Return matched cue IDs that require human triage.

    This is intentionally a high-recall guard, not a fraud determination.
    A non-empty result must always block autonomous department routing and
    must never be interpreted as a model-derived urgency label.
    """
    if not isinstance(text, str) or not text.strip():
        return ()
    return tuple(
        rule_id
        for rule_id, pattern in _SECURITY_ESCALATION_RULES
        if pattern.search(text)
    )
