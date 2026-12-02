from src.data.common import mask_pii, normalize_for_hash, review_flags


def test_mask_pii_masks_common_identifiers():
    text = "Email me at alex@example.com or call +1 (212) 555-0199. Account number: 123456789012"
    masked, categories = mask_pii(text)
    assert "alex@example.com" not in masked
    assert "[EMAIL]" in masked
    assert "[PHONE]" in masked
    assert "[ACCOUNT_ID]" in masked
    assert {"email", "phone", "account_id"}.issubset(set(categories))


def test_mask_pii_does_not_mask_short_reference_numbers():
    masked, categories = mask_pii("My order is 12345 and the date is 2026-11-23")
    assert "12345" in masked
    assert "2026-11-23" in masked
    assert "phone" not in categories


def test_hash_normalization_is_case_and_whitespace_insensitive():
    assert normalize_for_hash("  I NEED HELP  ") == normalize_for_hash("i need help")


def test_review_flags_are_hints_not_labels():
    flags = review_flags("Urgent! My payment page is crashing and I need a refund now")
    assert "urgency_cue_review" in flags
    assert "possible_multi_intent_review" in flags
    assert "billing_signal" not in flags  # no labels are returned, only review flags
