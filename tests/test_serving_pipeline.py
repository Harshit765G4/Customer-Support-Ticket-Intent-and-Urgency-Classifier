from __future__ import annotations

from pathlib import Path

import joblib
import pytest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from src.serving.decision_layer import decide_route
from src.serving.predict import predict_ticket
from src.serving.urgency_rules import score_urgency
from src.serving.safety import security_escalation_reasons


def test_reported_unauthorised_transaction_is_high_without_ongoing_harm() -> None:
    result = score_urgency("There is an unauthorized transaction on my account.")
    assert result.urgency == "high"
    assert result.score == 70
    assert "unauthorised_financial_activity_reported" in result.matched_rules
    assert result.matched_cues == result.matched_rules
    payload = result.to_dict()
    assert payload["matched_cues"] == ["unauthorised_financial_activity_reported"]
    assert payload["calibrated"] is False


def test_anger_alone_does_not_make_ticket_critical() -> None:
    result = score_urgency("This is terrible and I am extremely angry with the service.")
    assert result.urgency == "low"
    assert result.matched_rules == ("no_explicit_impact_cue",)


def test_high_urgency_deadline_rule() -> None:
    result = score_urgency("My payment deadline is today and this must be fixed today.")
    assert result.urgency == "high"
    assert result.score == 70
    assert "time_critical_deadline" in result.matched_rules


def test_low_is_provisional_default() -> None:
    result = score_urgency("Please tell me how to update my profile details.")
    assert result.urgency == "low"
    assert result.score == 15
    assert result.requires_validation is True


def test_empty_ticket_is_flagged_with_context_reason() -> None:
    result = score_urgency("   ")
    assert result.urgency == "medium"
    assert result.score == 50
    assert result.matched_rules == ("empty_or_missing_text",)


def test_route_without_threshold_is_review_required() -> None:
    decision = decide_route(
        probabilities={"billing": 0.9, "general": 0.1},
        supported_intents={"billing", "general", "technical"},
    )
    assert decision.suggested_department == "Billing and Payments"
    assert decision.review_required is True
    assert "confidence_threshold_not_configured" in decision.review_reasons
    assert "model_does_not_cover_all_four_intents" in decision.review_reasons


def test_route_with_complete_coverage_and_threshold_can_auto_route() -> None:
    decision = decide_route(
        probabilities={"billing": 0.9, "technical": 0.03, "complaint": 0.02, "general": 0.05},
        review_threshold=0.8,
        supported_intents={"billing", "technical", "complaint", "general"},
    )
    assert decision.suggested_department == "Billing and Payments"
    assert decision.review_required is False


def test_route_flags_low_confidence() -> None:
    decision = decide_route(
        probabilities={"technical": 0.52, "general": 0.48},
        review_threshold=0.7,
        supported_intents={"billing", "technical", "complaint", "general"},
    )
    assert decision.review_required is True
    assert "low_intent_confidence" in decision.review_reasons


def test_security_signal_overrides_an_otherwise_eligible_auto_route() -> None:
    decision = decide_route(
        probabilities={"billing": 0.96, "technical": 0.02, "complaint": 0.01, "general": 0.01},
        review_threshold=0.8,
        supported_intents={"billing", "technical", "complaint", "general"},
        security_escalation_reasons=("account_compromise",),
    )
    assert decision.suggested_department == "Human Review Queue"
    assert decision.review_required is True
    assert "security_or_fraud_escalation:account_compromise" in decision.review_reasons


def test_invalid_threshold_is_rejected() -> None:
    with pytest.raises(ValueError, match="between 0 and 1"):
        decide_route(probabilities={"billing": 1.0}, review_threshold=1.2)


def test_end_to_end_tfidf_prediction(tmp_path: Path) -> None:
    x = [
        "refund transaction payment charge billing",
        "invoice card payment billing refund",
        "app crash login connection technical issue",
        "software error cannot log in technical",
        "how can I update my profile information general",
        "where do I find account settings general",
    ]
    y = ["billing", "billing", "technical", "technical", "general", "general"]
    pipeline = Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2))),
            ("classifier", LogisticRegression(max_iter=200)),
        ]
    ).fit(x, y)
    model_path = tmp_path / "model.joblib"
    joblib.dump(pipeline, model_path)

    result = predict_ticket(
        "I need a refund for a duplicate payment on my card.",
        model_path=model_path,
    )
    assert result["intent"] == "billing"
    assert result["department"] == "Billing and Payments"
    assert result["urgency"]["urgency"] == "medium"
    assert result["review_required"] is True
    assert result["model_scope"]["four_intent_coverage"] is False


def test_tfidf_prediction_sends_fraud_signal_to_human_queue(tmp_path: Path) -> None:
    pipeline = Pipeline(
        [
            ("tfidf", TfidfVectorizer()),
            ("classifier", LogisticRegression(max_iter=200)),
        ]
    ).fit(
        ["payment charge", "refund payment", "login error", "app crash"],
        ["billing", "billing", "technical", "technical"],
    )
    model_path = tmp_path / "model.joblib"
    joblib.dump(pipeline, model_path)

    result = predict_ticket(
        "Someone accessed my account and made an unauthorized payment.",
        model_path=model_path,
        review_threshold=0.0,
    )
    assert result["department"] == "Human Review Queue"
    assert result["review_required"] is True
    assert any(reason.startswith("security_or_fraud_escalation:") for reason in result["review_reasons"])


def test_empty_ticket_rejected_by_predictor(tmp_path: Path) -> None:
    model_path = tmp_path / "missing.joblib"
    with pytest.raises(ValueError, match="non-empty"):
        predict_ticket("", model_path=model_path)



def test_urgent_words_alone_do_not_raise_urgency():
    for text in (
        "Please help ASAP.",
        "This is urgent.",
        "I need this immediately.",
    ):
        result = score_urgency(text)
        assert result.urgency == "low"
        assert result.matched_rules == ("no_explicit_impact_cue",)


def test_suspected_fraud_is_high_not_critical():
    result = score_urgency("This may be suspected fraud and possible card misuse.")
    assert result.urgency == "high"
    assert "suspected_fraud_or_misuse" in result.matched_cues


def test_lost_card_is_high_without_evidence_of_active_financial_harm():
    result = score_urgency("I lost my bank card and I am worried it could be misused.")
    assert result.urgency == "high"
    assert "lost_or_stolen_card_or_device" in result.matched_cues


def test_negated_security_cue_does_not_raise_urgency():
    result = score_urgency(
        "My account was not hacked and this is not an unauthorized transaction."
    )
    assert result.urgency == "low"
    assert result.matched_rules == ("no_explicit_impact_cue",)


def test_multiple_independent_critical_cues_raise_severity_score():
    result = score_urgency(
        "Someone is currently accessing my account and unauthorized transfers are continuing."
    )
    assert result.urgency == "critical"
    assert len(result.matched_cues) >= 2
    assert result.score == 95


@pytest.mark.parametrize(
    ("text", "expected_reason"),
    [
        ("Someone is logging into my account from an unknown device.", "account_compromise"),
        ("There are suspicious withdrawals from my card.", "unauthorised_financial_activity"),
        ("I lost my bank card yesterday.", "theft_or_identity_fraud"),
        ("A caller impersonated my bank and asked me to share my OTP.", "scam_or_phishing"),
        ("I clicked a phishing link and entered my password.", "scam_or_phishing"),
        ("Money is currently being stolen from my account.", "theft_or_identity_fraud"),
    ],
)
def test_security_signals_are_flagged_for_human_review(text, expected_reason):
    reasons = security_escalation_reasons(text)
    assert expected_reason in reasons


def test_security_escalation_ignores_non_text_input():
    assert security_escalation_reasons(None) == ()
