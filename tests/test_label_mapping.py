
from collections import Counter

from src.data.label_mapping import (
    load_mapping_config,
    map_source_intent,
)


def test_banking77_yaml_covers_all_77_source_labels():
    config = load_mapping_config()
    banking = config["sources"]["banking77"]

    candidates = banking["candidates"]
    excluded = banking["excluded"]

    assert len(candidates) == 73
    assert len(excluded) == 4
    assert len(set(candidates) | set(excluded)) == 77
    assert set(candidates).isdisjoint(excluded)


def test_banking77_mapping_version_is_v1_0_6_candidate():
    config = load_mapping_config()
    assert config["sources"]["banking77"]["mapping_version"] == "1.0.6-candidate"
    assert config["activation_status"] == "not_approved_for_training"


def test_banking77_mapping_status_counts():
    config = load_mapping_config()
    candidates = config["sources"]["banking77"]["candidates"]

    counts = Counter(
        entry["mapping_status"]
        for entry in candidates.values()
    )

    assert counts == {
        "candidate_provisional": 64,
        "needs_review": 9,
    }


def test_provisional_candidate_is_not_training_eligible():
    result = map_source_intent(
        "banking77",
        "card_payment_fee_charged",
    )

    assert result["canonical_intent"] == "billing"
    assert result["mapping_status"] == "candidate_provisional"
    assert result["training_eligible"] is False


def test_review_required_label_has_no_canonical_target():
    result = map_source_intent(
        "banking77",
        "failed_transfer",
    )

    assert result["canonical_intent"] is None
    assert result["mapping_status"] == "needs_review"
    assert result["training_eligible"] is False


def test_transfer_timing_remains_unresolved():
    result = map_source_intent(
        "banking77",
        "transfer_timing",
    )

    assert result["canonical_intent"] is None
    assert result["mapping_status"] == "needs_review"


def test_excluded_label_has_no_canonical_target():
    result = map_source_intent(
        "banking77",
        "compromised_card",
    )

    assert result["canonical_intent"] is None
    assert result["mapping_status"] == "excluded"
    assert result["training_eligible"] is False


def test_unknown_banking77_label_is_unmapped():
    result = map_source_intent(
        "banking77",
        "unknown_future_intent",
    )

    assert result["canonical_intent"] is None
    assert result["mapping_status"] == "unmapped"
    assert result["training_eligible"] is False


def test_source_label_matching_preserves_exact_spelling():
    result = map_source_intent(
        "banking77",
        "refund_not_showing_up",
    )

    assert result["mapping_status"] == "unmapped"
    assert result["canonical_intent"] is None


def test_banking77_urgency_is_not_invented():
    result = map_source_intent(
        "banking77",
        "card_payment_fee_charged",
    )

    assert result["canonical_urgency"] is None
    assert result["urgency_mapping_status"] == "not_provided"


def test_unknown_source_is_unmapped():
    result = map_source_intent(
        "unknown_dataset",
        "some_label",
    )

    assert result["canonical_intent"] is None
    assert result["mapping_status"] == "unmapped"
    assert result["training_eligible"] is False


def test_apple_pay_or_google_pay_remains_unresolved_due_to_mixed_intents():
    result = map_source_intent("banking77", "apple_pay_or_google_pay")

    assert result["canonical_intent"] is None
    assert result["mapping_status"] == "needs_review"


def test_automatic_top_up_is_provisional_general_guidance():
    result = map_source_intent("banking77", "automatic_top_up")

    assert result["canonical_intent"] == "general"
    assert result["mapping_status"] == "candidate_provisional"


def test_top_up_limits_is_provisional_general_guidance():
    result = map_source_intent("banking77", "top_up_limits")

    assert result["canonical_intent"] == "general"
    assert result["mapping_status"] == "candidate_provisional"


def test_get_physical_card_retains_general_mapping():
    result = map_source_intent("banking77", "get_physical_card")

    assert result["canonical_intent"] == "general"
    assert result["mapping_status"] == "candidate_provisional"

def test_transfer_into_account_is_provisional_general_guidance():
    result = map_source_intent("banking77", "transfer_into_account")

    assert result["canonical_intent"] == "general"
    assert result["mapping_status"] == "candidate_provisional"

def test_v106_receiving_money_is_provisional_general_guidance():
    result = map_source_intent("banking77", "receiving_money")

    assert result["canonical_intent"] == "general"
    assert result["mapping_status"] == "candidate_provisional"
    assert result["training_eligible"] is False


def test_v106_top_up_by_cash_or_cheque_is_provisional_general_guidance():
    result = map_source_intent("banking77", "top_up_by_cash_or_cheque")

    assert result["canonical_intent"] == "general"
    assert result["mapping_status"] == "candidate_provisional"
    assert result["training_eligible"] is False


def test_v106_verify_top_up_is_provisional_general_guidance():
    result = map_source_intent("banking77", "verify_top_up")

    assert result["canonical_intent"] == "general"
    assert result["mapping_status"] == "candidate_provisional"
    assert result["training_eligible"] is False


def test_v106_direct_debit_not_recognised_is_held_for_review():
    result = map_source_intent("banking77", "direct_debit_payment_not_recognised")

    assert result["canonical_intent"] is None
    assert result["mapping_status"] == "needs_review"
    assert result["training_eligible"] is False


def test_v106_topping_up_by_card_is_held_for_review():
    result = map_source_intent("banking77", "topping_up_by_card")

    assert result["canonical_intent"] is None
    assert result["mapping_status"] == "needs_review"
    assert result["training_eligible"] is False


def test_v106_passcode_and_pin_blocked_remain_technical():
    for label in ("passcode_forgotten", "pin_blocked"):
        result = map_source_intent("banking77", label)

        assert result["canonical_intent"] == "technical"
        assert result["mapping_status"] == "candidate_provisional"
        assert result["training_eligible"] is False

