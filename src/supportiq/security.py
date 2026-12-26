"""Small, testable security primitives for SupportIQ authentication."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import unicodedata

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

# Parameters are explicit so upgrades can be reviewed and benchmarked.
_PASSWORD_HASHER = PasswordHasher(
    time_cost=3,
    memory_cost=65_536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)
SESSION_TOKEN_BYTES = 32

# Minimal local denylist hook. Production must add a maintained breached/common
# password corpus in the deployment's approved security boundary.
_BLOCKED_PASSWORDS = frozenset({
    "password12345",
    "password123456",
    "qwerty123456",
    "123456789012",
    "1234567890123",
    "letmein123456",
    "admin12345678",
})


def password_is_blocklisted(password: str) -> bool:
    """Return whether a candidate exactly matches a known weak local entry."""
    return password.casefold() in _BLOCKED_PASSWORDS


def normalize_email(value: str) -> str:
    """Normalize an email identifier without provider-specific alias rewriting."""
    if not isinstance(value, str):
        raise TypeError("email must be a string")
    normalized = unicodedata.normalize("NFKC", value).strip().casefold()
    if len(normalized) > 254 or normalized.count("@") != 1:
        raise ValueError("invalid email address")
    local, domain = normalized.rsplit("@", 1)
    if not local or not domain or "." not in domain:
        raise ValueError("invalid email address")
    if any(character.isspace() for character in normalized):
        raise ValueError("invalid email address")
    return normalized


def hash_password(password: str, *, minimum_length: int = 12) -> str:
    """Return an Argon2id hash; never truncate or normalize the password."""
    if not isinstance(password, str):
        raise TypeError("password must be a string")
    if not minimum_length <= len(password) <= 128:
        raise ValueError(f"password length must be between {minimum_length} and 128")
    if password_is_blocklisted(password):
        raise ValueError("password is present in the local common-password blocklist")
    return _PASSWORD_HASHER.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Verify a password while treating malformed hashes as failed authentication."""
    try:
        return _PASSWORD_HASHER.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError, TypeError):
        return False


def password_hash_needs_rehash(password_hash: str) -> bool:
    """Check whether a stored hash should be upgraded to current parameters."""
    try:
        return _PASSWORD_HASHER.check_needs_rehash(password_hash)
    except (VerificationError, InvalidHashError, TypeError):
        return True


def new_opaque_token() -> str:
    """Generate a 256-bit URL-safe opaque token for a browser session or CSRF proof."""
    return secrets.token_urlsafe(SESSION_TOKEN_BYTES)


def token_digest(token: str) -> bytes:
    """Hash an opaque token before persistence; never persist the raw token."""
    if not isinstance(token, str) or not token:
        raise ValueError("token must be a non-empty string")
    return hashlib.sha256(token.encode("utf-8")).digest()


def constant_time_digest_match(expected_digest: bytes, candidate_token: str) -> bool:
    """Compare a presented raw token to a persisted digest without timing leakage."""
    try:
        return hmac.compare_digest(expected_digest, token_digest(candidate_token))
    except (TypeError, ValueError):
        return False
