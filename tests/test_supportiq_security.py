"""Unit tests for SupportIQ security primitives."""
from __future__ import annotations

import pytest

from src.supportiq.security import (
    constant_time_digest_match,
    hash_password,
    new_opaque_token,
    normalize_email,
    password_hash_needs_rehash,
    password_is_blocklisted,
    token_digest,
    verify_password,
)


def test_email_normalization_is_stable_without_provider_alias_rewriting():
    assert normalize_email("  USER@Example.COM ") == "user@example.com"
    assert normalize_email("First.Last+tag@Example.com") == "first.last+tag@example.com"


@pytest.mark.parametrize("value", ["", "no-at-symbol", "@example.com", "user@", "a b@example.com"])
def test_invalid_email_is_rejected(value):
    with pytest.raises(ValueError):
        normalize_email(value)


def test_password_hash_uses_argon2id_and_verifies_without_plaintext_storage():
    candidate_phrase = "blue-sky-river-lantern-4821"
    encoded = hash_password(candidate_phrase)
    assert encoded.startswith("$argon2id$")
    assert encoded != candidate_phrase
    assert verify_password(encoded, candidate_phrase)
    assert not verify_password(encoded, "incorrect-password")
    assert not password_hash_needs_rehash(encoded)


@pytest.mark.parametrize("password", ["short", "x" * 129])
def test_password_bounds_are_enforced_without_truncation(password):
    with pytest.raises(ValueError):
        hash_password(password)


def test_opaque_tokens_are_random_and_only_digest_is_persistable():
    token_a = new_opaque_token()
    token_b = new_opaque_token()
    assert token_a != token_b
    assert len(token_a) >= 40
    digest = token_digest(token_a)
    assert isinstance(digest, bytes)
    assert len(digest) == 32
    assert token_a.encode() not in digest
    assert constant_time_digest_match(digest, token_a)
    assert not constant_time_digest_match(digest, token_b)


@pytest.mark.parametrize("password", ["Password12345", "Qwerty123456", "123456789012"])
def test_common_password_blocklist_rejects_known_weak_passwords(password):
    assert password_is_blocklisted(password)
    with pytest.raises(ValueError):
        hash_password(password)
