
"""Shared utilities for Phase 1 data preparation."""
from __future__ import annotations

import hashlib
import re
import unicodedata
from typing import Iterable


# ============================================================
# PII DETECTION PATTERNS
# ============================================================

EMAIL_RE = re.compile(
    r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
    re.IGNORECASE
)

URL_RE = re.compile(
    r"\b(?:https?://|www\.)\S+",
    re.IGNORECASE
)

HANDLE_RE = re.compile(
    r"(?<!\w)@[A-Za-z0-9_]{2,}"
)

IPV4_RE = re.compile(
    r"\b(?:\d{1,3}\.){3}\d{1,3}\b"
)

CARD_RE = re.compile(
    r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)"
)

ACCOUNT_RE = re.compile(
    r"\b(account|acct|iban|routing|sort\s+code)"
    r"\s*(?:number|no\.?|#|:)?\s*[:#-]?\s*[A-Z0-9-]{6,34}\b",
    re.IGNORECASE
)

PHONE_CANDIDATE_RE = re.compile(
    r"(?<!\w)(?:\+?\d[\d().\s-]{7,}\d)(?!\w)"
)


# ============================================================
# INTENT AND URGENCY REVIEW CUES
# These are annotation hints, NOT automatic labels.
# ============================================================

INTENT_SIGNAL_GROUPS = {
    "billing_signal": re.compile(
        r"\b(pay|payment|paid|charge|charged|bill|invoice|refund|"
        r"transaction|transfer|withdrawal|top.?up|fee)\b",
        re.IGNORECASE
    ),

    "technical_signal": re.compile(
        r"\b(app|application|crash|crashing|bug|error|login|log in|"
        r"sign in|password|not loading|won't open|doesn't work|"
        r"not working)\b",
        re.IGNORECASE
    ),

    "complaint_signal": re.compile(
        r"\b(complaint|escalate|escalation|still unresolved|"
        r"no one has helped|third time|again and again|"
        r"terrible service)\b",
        re.IGNORECASE
    ),
}

URGENCY_CUE_RE = re.compile(
    r"\b(urgent|immediately|right now|asap|today|locked out|"
    r"unauthori[sz]ed|fraud|stolen|danger|emergency|critical)\b",
    re.IGNORECASE
)


# ============================================================
# PII MASKING
# ============================================================

def mask_pii(text: str) -> tuple[str, list[str]]:
    """
    Mask common direct identifiers.

    Returns:
        masked_text:
            PII-masked message.

        categories_found:
            Unique categories detected in the message.

    Note:
        This is not certified de-identification.
        Manual privacy review remains necessary.
    """

    if not isinstance(text, str):
        text = "" if text is None else str(text)

    found: list[str] = []

    def sub(
        pattern: re.Pattern,
        replacement: str,
        category: str,
        value: str
    ) -> str:

        updated, count = pattern.subn(replacement, value)

        if count:
            found.append(category)

        return updated

    # Apply specific patterns first.
    text = sub(
        EMAIL_RE,
        "[EMAIL]",
        "email",
        text
    )

    text = sub(
        URL_RE,
        "[URL]",
        "url",
        text
    )

    text = sub(
        IPV4_RE,
        "[IP_ADDRESS]",
        "ip_address",
        text
    )

    text = sub(
        ACCOUNT_RE,
        "[ACCOUNT_ID]",
        "account_id",
        text
    )

    text = sub(
        CARD_RE,
        "[CARD_NUMBER]",
        "card_number",
        text
    )

    # Do not expose usernames or company handles.
    # Preserve the fact that a handle appeared.
    text = sub(
        HANDLE_RE,
        "[SOCIAL_HANDLE]",
        "social_handle",
        text
    )

    # Phone masking.
    def mask_phone(match: re.Match) -> str:

        candidate = match.group(0)
        digits = re.sub(r"\D", "", candidate)

        # Avoid masking short order numbers, dates and references.
        if len(digits) >= 10:
            found.append("phone")
            return "[PHONE]"

        return candidate

    text = PHONE_CANDIDATE_RE.sub(mask_phone, text)

    # Normalize whitespace after masking.
    text = re.sub(r"\s+", " ", text).strip()

    return text, sorted(set(found))


# ============================================================
# TEXT HASHING
# ============================================================

def raw_text_sha256(text: str) -> str:
    """
    Hash the original, unmasked message.

    Used for exact duplicate detection.

    No case folding, URL removal or whitespace normalization
    is performed.

    The resulting hash is for internal processing only.
    Do not export raw message hashes to the annotation dataset.
    """

    if not isinstance(text, str):
        text = "" if text is None else str(text)

    return hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()


def normalize_for_hash(text: str) -> str:
    """
    Normalize text for non-destructive similarity/audit checks.

    This must never be used as model input.
    """

    text = unicodedata.normalize(
        "NFKC",
        text or ""
    ).casefold()

    text = URL_RE.sub(
        " [url] ",
        text
    )

    text = re.sub(
        r"\s+",
        " ",
        text
    ).strip()

    return text


def text_sha256(text: str) -> str:
    """
    Generate a hash of normalized text.

    This is separate from exact raw-text duplicate detection.
    """

    normalized = normalize_for_hash(text)

    return hashlib.sha256(
        normalized.encode("utf-8")
    ).hexdigest()


# ============================================================
# STABLE IDENTIFIERS
# ============================================================

def stable_id(
    namespace: str,
    value: str,
    length: int = 16
) -> str:
    """
    Generate deterministic, non-reversible identifiers
    for tickets and conversations.
    """

    digest = hashlib.sha256(
        f"{namespace}\0{value}".encode("utf-8")
    ).hexdigest()

    return digest[:length]


# ============================================================
# ANNOTATION REVIEW FLAGS
# ============================================================

def review_flags(
    text: str,
    pii_categories: Iterable[str] = ()
) -> str:
    """
    Generate annotation review hints.

    These flags do not assign intent or urgency labels.
    """

    flags: list[str] = []

    # Short messages may lack context.
    if len(text.split()) <= 4:
        flags.append("short_text_review")

    # Potential urgency wording.
    if URGENCY_CUE_RE.search(text):
        flags.append("urgency_cue_review")

    # Multiple intent signal groups.
    active = [
        name
        for name, pattern in INTENT_SIGNAL_GROUPS.items()
        if pattern.search(text)
    ]

    if len(active) >= 2:
        flags.append("possible_multi_intent_review")

    if "complaint_signal" in active:
        flags.append("complaint_wording_review")

    if pii_categories:
        flags.append("pii_mask_applied_review")

    return ";".join(flags)
