from __future__ import annotations

import pytest

from src.serving.safety import security_escalation_reasons


@pytest.mark.parametrize(
    ("text", "expected_reason"),
    [
        (
            "Someone is logging into my account from an unknown device.",
            "account_compromise",
        ),
        (
            "There are suspicious withdrawals from my card.",
            "unauthorised_financial_activity",
        ),
        (
            "I lost my bank card yesterday.",
            "theft_or_identity_fraud",
        ),
        (
            "A caller impersonated my bank and asked me to share my OTP.",
            "scam_or_phishing",
        ),
        (
            "I clicked a phishing link and entered my password.",
            "scam_or_phishing",
        ),
        (
            "Money is currently being stolen from my account.",
            "theft_or_identity_fraud",
        ),
    ],
)
def test_security_signals_are_flagged_for_human_review(text, expected_reason):
    reasons = security_escalation_reasons(text)
    assert expected_reason in reasons


def test_multiple_security_signals_are_reported_independently():
    reasons = security_escalation_reasons(
        "Someone accessed my account and made an unauthorized payment."
    )
    assert "account_compromise" in reasons
    assert "unauthorised_financial_activity" in reasons


@pytest.mark.parametrize("value", [None, "", "   ", 123, []])
def test_empty_or_non_text_values_do_not_raise(value):
    assert security_escalation_reasons(value) == ()
