"""Conservative safety checks for high-risk support tickets.

These checks do not classify intent or create urgency labels.  They only
prevent an automated department route when text includes an explicit
security, fraud, theft, or account-compromise signal outside the current
four-intent taxonomy.
"""

from __future__ import annotations

import re


_SECURITY_ESCALATION_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "account_compromise",
        re.compile(
            r"\b(account (?:has been )?(?:hacked|compromised)|"
            r"someone (?:hacked|accessed) my account|account takeover)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "unauthorised_financial_activity",
        re.compile(
            r"\b(unauthori[sz]ed|fraudulent|unknown) "
            r"(?:transaction|payment|withdrawal|transfer)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "theft_or_identity_fraud",
        re.compile(
            r"\b(?:card (?:was )?(?:lost|stolen)|identity theft|"
            r"(?:ongoing|active) fraud|money (?:is )?(?:being )?stolen|"
            r"security breach)\b",
            re.IGNORECASE,
        ),
    ),
)


def security_escalation_reasons(text: str) -> tuple[str, ...]:
    """Return matched high-risk cues that require human triage.

    The function intentionally favors recall over autonomous routing.  A
    non-empty result must never be treated as a model-derived urgency label.
    """
    if not isinstance(text, str):
        return ()
    return tuple(
        rule_id for rule_id, pattern in _SECURITY_ESCALATION_RULES
        if pattern.search(text)
    )
