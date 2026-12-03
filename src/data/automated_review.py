
"""
Read-only Ollama review for single-annotator and context-review tickets.

Model outputs are unapproved suggestions. This module never edits the source
annotation CSV or writes adjudicated/gold labels.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import re
import socket
import time
import urllib.error
import urllib.request
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import yaml

from src.data.label_schema import (
    CONFIG_PATH,
    INTENTS,
    URGENCIES,
    SCHEMA_VERSION,
)

PROMPT_VERSION = "automated-review-v1.6"
DEFAULT_BASE_URL = "http://localhost:11434"
DEFAULT_TIMEOUT = 180
DEFAULT_RETRIES = 1

REQUIRED = {
    "ticket_id",
    "conversation_id",
    "text",
    "annotation_status",
    "intent_annotator_1",
    "urgency_annotator_1",
}


# ============================================================
# UTILITIES
# ============================================================

def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_csv(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    if not path.is_file():
        raise FileNotFoundError(path)

    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)

        if not reader.fieldnames:
            raise ValueError(f"CSV has no header: {path}")

        return list(reader), list(reader.fieldnames)


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)

    return digest.hexdigest()


def atomic_write_json(path: Path, value: dict) -> None:
    """Write JSON through a temporary file and atomic replacement."""

    temporary = path.with_name(path.name + ".tmp")

    with temporary.open(
        "w",
        encoding="utf-8",
        newline="\n",
    ) as handle:
        json.dump(
            value,
            handle,
            indent=2,
            ensure_ascii=False,
        )
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())

    temporary.replace(path)


def append_jsonl(path: Path, value: dict) -> None:
    """Append one checkpoint/failure record and request disk persistence."""

    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(
            json.dumps(value, ensure_ascii=False) + "\n"
        )
        handle.flush()
        os.fsync(handle.fileno())


# ============================================================
# TAXONOMY
# ============================================================

def taxonomy_json() -> str:

    if not CONFIG_PATH.is_file():
        raise FileNotFoundError(
            f"Taxonomy file not found: {CONFIG_PATH}"
        )

    with CONFIG_PATH.open("r", encoding="utf-8") as handle:
        config = yaml.safe_load(handle)

    if not isinstance(config, dict):
        raise ValueError(
            "labels.yaml must contain a YAML mapping"
        )

    intents = config.get("intent")
    urgencies = config.get("urgency")

    if not isinstance(intents, list) or not isinstance(urgencies, list):
        raise ValueError(
            "labels.yaml must define intent and urgency lists"
        )

    intent_ids = {
        item.get("id")
        for item in intents
        if isinstance(item, dict)
    }

    urgency_ids = {
        item.get("id")
        for item in urgencies
        if isinstance(item, dict)
    }

    if intent_ids != set(INTENTS):
        raise ValueError(
            "labels.yaml intent taxonomy does not match label_schema.py"
        )

    if urgency_ids != set(URGENCIES):
        raise ValueError(
            "labels.yaml urgency taxonomy does not match label_schema.py"
        )

    try:
        urgencies = sorted(
            urgencies,
            key=lambda item: item["ordinal"],
        )
    except (KeyError, TypeError) as exc:
        raise ValueError(
            "Every urgency entry must have an ordinal"
        ) from exc

    taxonomy = {
        "schema_version": config.get("schema_version"),
        "intent": intents,
        "urgency": urgencies,
    }

    return json.dumps(taxonomy, ensure_ascii=False)


# ============================================================
# INPUT VALIDATION
# ============================================================

def inspect_input(
    rows: list[dict[str, str]],
    fields: list[str],
) -> dict[str, int]:

    missing = REQUIRED - set(fields)

    if missing:
        raise ValueError(
            f"Merged CSV is missing columns: {sorted(missing)}"
        )

    if not rows:
        raise ValueError("Merged CSV has no records")

    seen: set[str] = set()
    statuses: Counter[str] = Counter()

    for line, row in enumerate(rows, start=2):

        ticket_id = (row.get("ticket_id") or "").strip()

        if not ticket_id or ticket_id in seen:
            raise ValueError(
                f"Line {line}: missing or duplicate ticket_id {ticket_id!r}"
            )

        seen.add(ticket_id)

        if not (row.get("conversation_id") or "").strip():
            raise ValueError(
                f"Line {line}: missing conversation_id for {ticket_id}"
            )

        if not (row.get("text") or "").strip():
            raise ValueError(
                f"Line {line}: empty text for {ticket_id}"
            )

        # Validate both annotators when the respective fields exist.
        for number in (1, 2):

            intent = (
                row.get(f"intent_annotator_{number}") or ""
            ).strip()

            urgency = (
                row.get(f"urgency_annotator_{number}") or ""
            ).strip()

            if bool(intent) != bool(urgency):
                raise ValueError(
                    f"Line {line}: annotator {number} "
                    "must provide both labels or neither"
                )

            if intent and intent not in INTENTS:
                raise ValueError(
                    f"Line {line}: invalid annotator "
                    f"{number} intent {intent!r}"
                )

            if urgency and urgency not in URGENCIES:
                raise ValueError(
                    f"Line {line}: invalid annotator "
                    f"{number} urgency {urgency!r}"
                )

        statuses[
            (row.get("annotation_status") or "").strip()
        ] += 1

    return dict(sorted(statuses.items()))


# ============================================================
# TARGET SELECTION
# ============================================================

def select_targets(
    rows: list[dict[str, str]],
) -> list[tuple[str, dict[str, str]]]:

    """Select untouched single-annotator/context-review records."""

    targets = []

    for row in rows:

        # Never send an already-adjudicated row to the model.
        if (
            (row.get("adjudicated_intent") or "").strip()
            or (row.get("adjudicated_urgency") or "").strip()
        ):
            continue

        status = (
            row.get("annotation_status") or ""
        ).strip()

        if status == "annotator_1_complete":
            targets.append(("single_annotator", row))

        elif status == "review_required":
            targets.append(("context_review", row))

    return targets



def select_limited_targets(
    targets: list[tuple[str, dict[str, str]]],
    limit: int | None,
    limit_per_group: int | None,
    seed: int = 42,
) -> list[tuple[str, dict[str, str]]]:
    """Apply reproducible random sampling."""

    if limit is not None and limit_per_group is not None:
        raise ValueError(
            "Use either --limit or --limit-per-group, not both"
        )

    if limit is not None and limit < 1:
        raise ValueError("--limit must be >= 1")

    if limit_per_group is not None and limit_per_group < 1:
        raise ValueError("--limit-per-group must be >= 1")

    rng = random.Random(seed)

    # Random sample across all target groups.
    if limit is not None:
        return rng.sample(
            targets,
            min(limit, len(targets)),
        )

    # Independently sample each group.
    if limit_per_group is not None:
        selected = []

        for group in ("single_annotator", "context_review"):

            group_rows = [
                item for item in targets
                if item[0] == group
            ]

            selected.extend(
                rng.sample(
                    group_rows,
                    min(limit_per_group, len(group_rows)),
                )
            )

        return selected

    return list(targets)


# ============================================================
# MODEL OUTPUT SCHEMA
# ============================================================


def output_schema() -> dict:
    return {
        "type": "object",
        "properties": {
            "status": {
                "type": "string",
                "enum": [
                    "completed",
                    "needs_context",
                    "out_of_scope",
                ],
            },
            "intent": {
                "type": "string",
                "enum": ["", *sorted(INTENTS)],
            },
            "urgency": {
                "type": "string",
                "enum": ["", *URGENCIES],
            },
            "language": {
                "type": "string",
                "maxLength": 24,
            },
            "needs_language_review": {
                "type": "boolean",
            },
            "evidence_quote": {
                "type": "string",
                "minLength": 3,
                "maxLength": 80,
            },
            "rationale": {
                "type": "string",
                "maxLength": 320,
            },
            "missing_context": {
                "type": "string",
                "maxLength": 120,
            },
        },
        "required": [
            "status",
            "intent",
            "urgency",
            "language",
            "needs_language_review",
            "evidence_quote",
            "rationale",
            "missing_context",
        ],
        "additionalProperties": False,
    }


# ============================================================
# PROMPTS
# ============================================================

def system_prompt(group: str, taxonomy: str) -> str:

    if group == "single_annotator":

        task = """
You are independently reviewing a customer-support message.
The human labels are hidden from you.

Classify using the message provided.

Do not use needs_context merely because earlier messages are unavailable.

If the request, question, complaint, or problem is identifiable,
classify it.

Examples:

- A routine information or product-options request is generally general.
- A software, hardware, login, access, or connectivity malfunction
  is technical.
- A payment, charge, refund, invoice, or financial-resolution issue
  is billing.
- A service grievance, repeated failure, or escalation request
  is complaint.

Use needs_context only when the message itself is genuinely insufficient
to establish the primary support intent.

Use out_of_scope only when the message does not belong to customer support.
"""

    elif group == "context_review":

        task = """
You are triaging a message previously marked for context review.

You receive only this message, not the conversation thread.

If the primary support need is clear, classify it.

If essential facts, unclear references, prior events, or a missing request
prevent interpretation, use needs_context and specify what is missing.

A URL or [SOCIAL_HANDLE] placeholder alone does not require context.

Do not invent the missing conversation.

A clear routine question may still be classified as general.
"""

    else:
        raise ValueError(f"Unknown review group: {group}")

    return f"""
You are a careful customer-support annotation reviewer.

{task}

PROJECT TAXONOMY:

{taxonomy}

CLASSIFICATION RULES:

1. Assign exactly one primary intent.
2. Assign urgency independently from intent.
3. Never infer urgency from profanity, anger, capital letters,
   punctuation, or emotional wording alone.
4. Critical means active financial harm, account compromise,
   serious security threats, or exceptionally severe ongoing
   service impact.
5. High requires significant disruption or a genuinely
   time-sensitive issue.
6. Medium means noticeable inconvenience or partial functionality
   loss where a workaround may exist.
7. Low means a routine request or minor inconvenience.
8. A feature request is not automatically a technical malfunction.
9. Negative sentiment alone does not establish high or critical urgency.
10. Do not invent facts or force a classification when genuinely unclear.

OUTPUT RULES:

- completed: provide a valid intent and urgency.
- needs_context/out_of_scope: both labels must be empty strings.

EVIDENCE QUOTE RULES (STRICT):


- evidence_quote MUST be one short, contiguous, verbatim substring
  of customer_message.
- Prefer 3–8 consecutive words.
- Maximum evidence length is 80 characters.
- Copy the original characters exactly.
- Preserve capitalization, including lowercase words at the
  beginning of an extracted fragment.
- NEVER capitalize the first word merely because the evidence
  quote begins a new JSON string.
- Do not correct spelling, punctuation or grammar.
- Do not paraphrase or reconstruct any part of the message.
- Do not add quotation marks that are absent from the source.
- Before returning JSON, verify that evidence_quote exists
  character-for-character in customer_message.

Example:
Customer: "Nope, not good enough. If this happens again..."

Valid: "not good enough."
Valid: "If this happens again"
Invalid: "Not good enough."

Example:
Customer: "This is wrong! I was outside?!?"

Valid: "This is wrong!"
Valid: "I was outside"
Invalid: "I was outside?!!"

OTHER OUTPUT RULES:

- Do not use a masking placeholder as the sole evidence for an issue.
- Identify the language.
- Set needs_language_review=true if you cannot confidently interpret it.
- Keep rationale to 1-2 complete, concise sentences, preferably
  around 20-40 words. Do not end mid-sentence.
- For needs_context, state what information is missing.
- Suggestions are never approved labels or gold labels.

Return only JSON matching the supplied schema.
"""


# ============================================================
# OLLAMA CONNECTION
# ============================================================


def check_ollama_model(
    base_url: str,
    model: str,
    timeout: int = 15,
) -> None:
    """Verify Ollama is running and the exact model is installed."""

    request = urllib.request.Request(
        base_url.rstrip("/") + "/api/tags",
        headers={"Accept": "application/json"},
        method="GET",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=timeout,
        ) as response:
            raw_body = response.read()

    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(
            "utf-8",
            errors="replace",
        )

        raise RuntimeError(
            f"Ollama model-list request failed "
            f"(HTTP {exc.code}): {detail}"
        ) from exc

    except (
        urllib.error.URLError,
        TimeoutError,
        socket.timeout,
    ) as exc:
        raise RuntimeError(
            f"Cannot reach Ollama at {base_url}. "
            f"Start Ollama. Details: {exc}"
        ) from exc

    try:
        body = json.loads(raw_body.decode("utf-8"))

    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(
            "Ollama returned an invalid model-list response."
        ) from exc

    if not isinstance(body, dict):
        raise RuntimeError(
            "Ollama model-list response must be a JSON object."
        )

    models = body.get("models")

    if not isinstance(models, list):
        raise RuntimeError(
            "Ollama model-list response does not contain "
            "a valid models array."
        )

    installed = set()

    for item in models:
        if not isinstance(item, dict):
            continue

        name = item.get("name") or item.get("model")

        if isinstance(name, str) and name.strip():
            installed.add(name.strip())

    if model not in installed:
        names = ", ".join(sorted(installed)) or "none found"

        raise ValueError(
            f"Model {model!r} is not installed. "
            f"Available models: {names}"
        )


# ============================================================
# OLLAMA API
# ============================================================

def call_ollama(
    *,
    base_url: str,
    model: str,
    prompt: str,
    text: str,
    schema: dict,
    timeout: int,
) -> dict[str, Any]:
    """Send a structured prediction request to Ollama."""

    payload = {
        "model": model,

        "messages": [
            {
                "role": "system",
                "content": prompt,
            },
            {
                "role": "user",
                "content": json.dumps(
                    {"customer_message": text},
                    ensure_ascii=False,
                ),
            },
        ],

        "stream": False,
        "format": schema,
        "keep_alive": "10m",

        "options": {
            "temperature": 0,
            "num_predict": 768,
            "num_ctx": 4096,
        },
    }

    request = urllib.request.Request(
        base_url.rstrip("/") + "/api/chat",

        data=json.dumps(
            payload,
            ensure_ascii=False,
        ).encode("utf-8"),

        headers={
            "Content-Type": "application/json",
        },

        method="POST",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=timeout,
        ) as response:
            raw_body = response.read()

    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(
            "utf-8",
            errors="replace",
        )

        raise RuntimeError(
            f"Ollama HTTP {exc.code}: {detail}"
        ) from exc

    except (
        urllib.error.URLError,
        TimeoutError,
        socket.timeout,
    ) as exc:
        raise TimeoutError(
            f"Ollama request timed out or could not connect "
            f"within {timeout}s: {exc}"
        ) from exc

    try:
        body = json.loads(raw_body.decode("utf-8"))

    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(
            "Ollama returned an invalid API response."
        ) from exc

    if not isinstance(body, dict):
        raise ValueError(
            "Ollama API response must be a JSON object."
        )

    if body.get("error"):
        raise RuntimeError(
            f"Ollama returned an API error: {body['error']}"
        )

    message = body.get("message")

    if not isinstance(message, dict):
        raise ValueError(
            "Ollama response is missing a valid message object."
        )

    content = message.get("content")

    if not isinstance(content, str) or not content.strip():
        raise ValueError(
            "Ollama returned empty or invalid message content."
        )

    done_reason = body.get("done_reason")
    eval_count = body.get("eval_count")

    if done_reason == "length":
        raise ValueError(
            "Ollama reached its output token limit. "
            f"done_reason={done_reason!r}, "
            f"eval_count={eval_count}, "
            f"content_length={len(content)}. "
            "Increase num_predict if this occurs repeatedly."
        )

    if body.get("done") is False:
        raise ValueError(
            "Ollama response indicates generation was not completed."
        )

    try:
        result = json.loads(content)

    except json.JSONDecodeError as exc:
        tail = content[-500:].replace("\n", " ")

        raise ValueError(
            "Ollama returned invalid or incomplete JSON. "
            f"done_reason={done_reason!r}, "
            f"eval_count={eval_count}, "
            f"content_length={len(content)}, "
            f"response_tail={tail!r}"
        ) from exc

    if not isinstance(result, dict):
        raise ValueError(
            "Ollama prediction must be a JSON object."
        )

    return result




def normalize_evidence_with_positions(
    value: str,
) -> tuple[str, list[int]]:
    """
    Normalize evidence while retaining character positions.

    Normalization:
        - Unicode NFKC
        - Case folding
        - Removal of whitespace and punctuation

    The position mapping allows us to reconstruct the exact
    original substring after a successful match.
    """
    normalized_chars = []
    positions = []

    for index, original_char in enumerate(value):
        normalized = unicodedata.normalize(
            "NFKC",
            original_char,
        ).casefold()

        for char in normalized:
            if char.isalnum():
                normalized_chars.append(char)
                positions.append(index)

    return "".join(normalized_chars), positions


def align_evidence_quote(
    evidence_hint: str,
    source_text: str,
) -> tuple[str, str]:
    """
    Align model-selected evidence to the original message.

    Returns:
        (exact_source_quote, match_method)

    Match methods:
        exact
        normalized_unique

    Rejects missing, short, ambiguous or non-contiguous matches.
    """

    if not evidence_hint.strip():
        raise ValueError(
            "Evidence quote cannot be empty."
        )

    # Prefer an exact match without any transformation.
    if evidence_hint in source_text:
        return evidence_hint, "exact"

    normalized_hint, _ = normalize_evidence_with_positions(
        evidence_hint
    )

    normalized_source, positions = (
        normalize_evidence_with_positions(source_text)
    )

    if len(normalized_hint) < 3:
        raise ValueError(
            "Evidence hint is too short for safe source alignment."
        )

    # Find every normalized occurrence.
    matches = []
    offset = 0

    while True:
        position = normalized_source.find(
            normalized_hint,
            offset,
        )

        if position == -1:
            break

        original_start = positions[position]
        original_end = positions[
            position + len(normalized_hint) - 1
        ] + 1

        # Do not accept a match that starts or ends inside
        # an ordinary alphanumeric word.
        starts_at_boundary = (
            original_start == 0
            or not source_text[original_start - 1].isalnum()
        )

        ends_at_boundary = (
            original_end == len(source_text)
            or not source_text[original_end].isalnum()
        )

        if starts_at_boundary and ends_at_boundary:
            matches.append(
                (original_start, original_end)
            )

        offset = position + 1

    if not matches:
        raise ValueError(
            "Evidence hint could not be aligned to a unique "
            "exact substring of the original message."
        )

    if len(matches) > 1:
        raise ValueError(
            "Evidence hint is ambiguous after normalization."
        )

    start, end = matches[0]

    # If the model omitted the opening bracket of a masked
    # placeholder, restore it from the original source.
    if (
        start > 0
        and source_text[start - 1] == "["
        and "]" in source_text[start:end]
    ):
        start -= 1

    # Preserve punctuation immediately following the matched text.
    while (
        end < len(source_text)
        and unicodedata.category(source_text[end]).startswith("P")
    ):
        end += 1

    exact_quote = source_text[start:end]

    # Final non-negotiable source-integrity check.
    if not exact_quote or exact_quote not in source_text:
        raise ValueError(
            "Source-aligned evidence failed exact substring validation."
        )

    return exact_quote, "normalized_unique"


# ============================================================
# PREDICTION VALIDATION
# ============================================================


def validate_prediction(
    pred: dict,
    text: str,
) -> dict:
    """
    Validate the model prediction before routing.

    Checks:
        - Required fields
        - Field data types
        - Allowed status, intent and urgency values
        - Evidence alignment with the original customer message
        - Language-review boolean
        - Required rationale and context explanation

    Evidence handling:
        - Preserve the original model-generated evidence.
        - Align the evidence to the original source text.
        - Reject missing or ambiguous evidence.
        - Store only an exact source substring as canonical evidence.
    """

    if not isinstance(pred, dict):
        raise ValueError(
            "Model prediction must be a JSON object."
        )

    if not isinstance(text, str):
        raise TypeError(
            "Customer message must be a string."
        )

    required = {
        "status",
        "intent",
        "urgency",
        "language",
        "needs_language_review",
        "evidence_quote",
        "rationale",
        "missing_context",
    }

    missing = required - set(pred)

    if missing:
        raise ValueError(
            f"Missing model fields: {sorted(missing)}"
        )

    # ---------------------------------------------------------
    # 1. Validate field data types
    # ---------------------------------------------------------

    string_fields = (
        "status",
        "intent",
        "urgency",
        "language",
        "evidence_quote",
        "rationale",
        "missing_context",
    )

    for key in string_fields:
        if not isinstance(pred[key], str):
            raise ValueError(
                f"{key} must be a string, "
                f"received {type(pred[key]).__name__}"
            )

    if not isinstance(pred["needs_language_review"], bool):
        raise ValueError(
            "needs_language_review must be boolean."
        )

    # ---------------------------------------------------------
    # 2. Extract original model prediction
    # ---------------------------------------------------------

    status = pred["status"]
    intent = pred["intent"]
    urgency = pred["urgency"]

    raw_evidence_quote = pred["evidence_quote"]

    # Defaults for records that do not require completed evidence.
    canonical_evidence_quote = raw_evidence_quote
    evidence_match_method = "not_applicable"

    # ---------------------------------------------------------
    # 3. Validate model status
    # ---------------------------------------------------------

    if status not in {
        "completed",
        "needs_context",
        "out_of_scope",
    }:
        raise ValueError(
            f"Invalid model status: {status!r}"
        )

    # ---------------------------------------------------------
    # 4. Validate intent, urgency and evidence
    # ---------------------------------------------------------

    if status == "completed":

        if intent not in INTENTS or urgency not in URGENCIES:
            raise ValueError(
                "Completed response must contain valid "
                "intent and urgency."
            )

        if not raw_evidence_quote.strip():
            raise ValueError(
                "Completed response must contain evidence_quote."
            )

        # Align the model's evidence hint against the original text.
        # The alignment function must return an exact source substring
        # or raise ValueError when the match is missing or ambiguous.
        (
            canonical_evidence_quote,
            evidence_match_method,
        ) = align_evidence_quote(
            raw_evidence_quote,
            text,
        )

        # Final source-integrity verification.
        if (
            not canonical_evidence_quote
            or canonical_evidence_quote not in text
        ):
            raise ValueError(
                "Canonical evidence is not an exact substring "
                "of the customer message."
            )

    elif intent != "" or urgency != "":
        raise ValueError(
            "Non-completed response must leave both "
            "intent and urgency empty."
        )

    # ---------------------------------------------------------
    # 5. Validate rationale
    # ---------------------------------------------------------

    if not pred["rationale"].strip():
        raise ValueError(
            "Model rationale cannot be empty."
        )

    # ---------------------------------------------------------
    # 6. Validate missing context
    # ---------------------------------------------------------

    if (
        status == "needs_context"
        and not pred["missing_context"].strip()
    ):
        raise ValueError(
            "needs_context must explain what information is missing."
        )

    # ---------------------------------------------------------
    # 7. Return validated prediction with evidence audit trail
    # ---------------------------------------------------------

    return {
        **pred,

        # Original model-generated evidence, preserved for auditing.
        "evidence_quote_model": raw_evidence_quote,

        # Exact quotation aligned to the original customer message.
        "evidence_quote": canonical_evidence_quote,

        # Evidence must always be verified against the source.
        "evidence_valid": (
            status == "completed"
            and bool(canonical_evidence_quote)
            and canonical_evidence_quote in text
        ),

        # exact or normalized_unique, depending on alignment.
        "evidence_match_method": evidence_match_method,
    }


# ============================================================
# REVIEW ROUTING
# ============================================================

def route_prediction(
    group: str,
    row: dict[str, str],
    pred: dict,
) -> str:
    """Determine the review route for a validated prediction."""

    if pred["needs_language_review"]:
        return "language_review_required"

    if pred["status"] == "needs_context":
        return "context_required"

    if pred["status"] == "out_of_scope":
        return "scope_review_required"

    if not pred["evidence_valid"]:
        return "evidence_check_required"

    if group == "context_review":
        return "message_only_candidate_context_not_verified"

    # Normalize labels so capitalization and surrounding spaces
    # do not create artificial disagreements.
    human_intent = str(
        row.get("intent_annotator_1") or ""
    ).strip().lower()

    human_urgency = str(
        row.get("urgency_annotator_1") or ""
    ).strip().lower()

    model_intent = pred["intent"].strip().lower()
    model_urgency = pred["urgency"].strip().lower()

    intent_matches = model_intent == human_intent
    urgency_matches = model_urgency == human_urgency

    if intent_matches and urgency_matches:
        return "candidate_model_human_agreement_not_gold"

    return "label_disagreement_review"


# ============================================================
# CHECKPOINT UTILITIES
# ============================================================

def fingerprint_targets(targets) -> str:

    material = "\n".join(
        f"{group}\0{row['ticket_id']}"
        for group, row in targets
    )

    return hashlib.sha256(
        material.encode("utf-8")
    ).hexdigest()



def load_jsonl(
    path: Path,
    require_gold_false: bool = False,
) -> dict[str, dict]:
    """Load completed checkpoint records and reject duplicates."""

    records = {}

    if not path.exists():
        return records

    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue

            try:
                item = json.loads(line)

            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid JSONL at {path}:{line_number}"
                ) from exc

            if not isinstance(item, dict):
                raise ValueError(
                    f"Expected a JSON object at "
                    f"{path}:{line_number}"
                )

            ticket_id = item.get("ticket_id")

            if not isinstance(ticket_id, str) or not ticket_id.strip():
                raise ValueError(
                    f"Missing or invalid ticket_id "
                    f"at {path}:{line_number}"
                )

            ticket_id = ticket_id.strip()

            if ticket_id in records:
                raise ValueError(
                    f"Duplicate ticket_id "
                    f"{ticket_id} at {path}:{line_number}"
                )

            if (
                require_gold_false
                and item.get("is_gold_label") is not False
            ):
                raise ValueError(
                    f"Checkpoint record {ticket_id} "
                    "has an invalid gold-label flag"
                )

            records[ticket_id] = item

    return records



def load_failure_history(path: Path) -> dict[str, dict]:
    """Load append-only failure history, retaining the latest failure."""

    latest = {}

    if not path.exists():
        return latest

    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue

            try:
                item = json.loads(line)

            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid failure history "
                    f"at {path}:{line_number}"
                ) from exc

            if not isinstance(item, dict):
                raise ValueError(
                    f"Expected a JSON object in failure history "
                    f"at {path}:{line_number}"
                )

            ticket_id = item.get("ticket_id")

            if not isinstance(ticket_id, str) or not ticket_id.strip():
                raise ValueError(
                    f"Missing or invalid ticket_id "
                    f"at {path}:{line_number}"
                )

            ticket_id = ticket_id.strip()
            latest[ticket_id] = item

    return latest


# ============================================================
# SUMMARY
# ============================================================

def build_summary(
    source,
    source_hash,
    model,
    targets,
    completed,
    failures,
    input_unchanged,
    source_statuses,
):

    group_counts = Counter()
    route_counts = Counter()
    model_status_counts = Counter()

    for record in completed.values():

        group_counts[record["source_group"]] += 1
        route_counts[record["route"]] += 1
        model_status_counts[record["model_status"]] += 1

    target_ids = {
        row["ticket_id"]
        for _, row in targets
    }

    pending = sorted(
        target_ids - set(completed)
    )

    unresolved = sorted(
        set(failures) & set(pending)
    )

    return {

        "input": str(source),
        "input_sha256": source_hash,

        "model": model,
        "prompt_version": PROMPT_VERSION,
        "taxonomy_schema_version": SCHEMA_VERSION,

        "source_annotation_status_counts": source_statuses,

        "total_targets": len(targets),
        "processed_records": len(completed),
        "remaining_records": len(pending),

        "pending_ticket_ids": pending,
        "unresolved_failure_ticket_ids": unresolved,

        "processed_by_group": dict(
            sorted(group_counts.items())
        ),

        "model_status_counts": dict(
            sorted(model_status_counts.items())
        ),

        "routing_counts": dict(
            sorted(route_counts.items())
        ),

        "predictions_file": "model_review.jsonl",
        "failure_history_file": "failures.jsonl",

        "input_csv_unchanged": input_unchanged,
        "gold_labels_written": False,

        "run_complete": not pending,
        "updated_at_utc": utc_now(),
    }


# ============================================================
# AUTOMATED REVIEW ENGINE
# ============================================================

def run_review(
    input_path: Path,
    out_dir: Path,
    *,
    model: str,
    seed: int = 42,
    base_url: str = DEFAULT_BASE_URL,
    timeout: int = DEFAULT_TIMEOUT,
    limit: int | None = None,
    limit_per_group: int | None = None,
    retries: int = DEFAULT_RETRIES,
    resume: bool = False,
    caller: Callable[..., dict[str, Any]] | None = None,
) -> dict:

    if timeout < 1:
        raise ValueError(
            "--timeout must be >= 1 second"
        )

    if retries < 0:
        raise ValueError(
            "--retries cannot be negative"
        )

    if not model.strip():
        raise ValueError(
            "--model cannot be empty"
        )

    source = input_path.resolve()
    destination = out_dir.resolve()

    if not source.is_file():
        raise FileNotFoundError(source)

    if (
        destination == source
        or source.is_relative_to(destination)
    ):
        raise ValueError(
            "Output directory cannot contain or replace the source CSV"
        )

    if destination.exists() and not destination.is_dir():
        raise NotADirectoryError(destination)

    if destination.exists() and not resume:
        raise FileExistsError(
            f"Output exists: {destination}. "
            "Choose a new directory or use --resume."
        )

    if resume and not destination.exists():
        raise FileNotFoundError(
            f"Cannot resume; output directory does not exist: {destination}"
        )

    source_hash_before_read = file_hash(source)

    rows, fields = read_csv(source)

    source_hash = file_hash(source)

    if source_hash != source_hash_before_read:
        raise RuntimeError(
            "Source CSV changed while it was being read. "
            "Aborting to protect data integrity."
        )

    source_statuses = inspect_input(rows, fields)

    targets = select_limited_targets(
    select_targets(rows),
    limit,
    limit_per_group,
    seed,
)

    if not targets:
        raise ValueError(
            "No eligible records found for automated review"
        )

    target_hash = fingerprint_targets(targets)

    taxonomy = taxonomy_json()
    schema = output_schema()

    manifest_path = destination / "manifest.json"
    predictions_path = destination / "model_review.jsonl"
    failures_path = destination / "failures.jsonl"
    summary_path = destination / "summary.json"

    expected_manifest = {

        "input": str(source),
        "input_sha256": source_hash,

        "model_provider": "local_ollama",
        "model": model,
        "base_url": base_url,

        "prompt_version": PROMPT_VERSION,
        "taxonomy_schema_version": SCHEMA_VERSION,

        "target_ids_sha256": target_hash,
        "target_count": len(targets),

        "mode": "read_only_model_suggestions",
        "gold_labels_written": False,
    }

    # --------------------------------------------------------
    # NEW RUN OR RESUME
    # --------------------------------------------------------

    if resume:

        if not manifest_path.is_file():
            raise FileNotFoundError(
                f"Cannot resume; missing {manifest_path}"
            )

        old_manifest = json.loads(
            manifest_path.read_text(encoding="utf-8")
        )

        for key, value in expected_manifest.items():

            if old_manifest.get(key) != value:
                raise ValueError(
                    f"Cannot resume: manifest mismatch for {key}. "
                    "Use a new output directory."
                )

    else:

        destination.mkdir(
            parents=True,
            exist_ok=False,
        )

        atomic_write_json(
            manifest_path,
            {
                **expected_manifest,
                "started_at_utc": utc_now(),
            },
        )

    # Load successful checkpoint records.
    completed = load_jsonl(
        predictions_path,
        require_gold_false=True,
    )

    # Load previous failures.
    failures = load_failure_history(failures_path)

    target_ids = {
        row["ticket_id"]
        for _, row in targets
    }

    if set(completed) - target_ids:
        raise ValueError(
            "Checkpoint contains ticket IDs outside the current target set"
        )

    for ticket_id, record in completed.items():

        if record.get("model") != model:
            raise ValueError(
                f"Checkpoint model mismatch for {ticket_id}"
            )

        if record.get("prompt_version") != PROMPT_VERSION:
            raise ValueError(
                f"Checkpoint prompt version mismatch for {ticket_id}"
            )

    # Skip network validation when a test/mock caller is injected.
    active_caller = caller or call_ollama

    if caller is None:
        check_ollama_model(base_url, model)

    # --------------------------------------------------------
    # SUMMARY WRITER
    # --------------------------------------------------------

    def save_summary() -> dict:

        unchanged = file_hash(source) == source_hash

        summary = build_summary(
            source,
            source_hash,
            model,
            targets,
            completed,
            failures,
            unchanged,
            source_statuses,
        )

        atomic_write_json(
            summary_path,
            summary,
        )

        return summary

    # --------------------------------------------------------
    # PROCESS TICKETS
    # --------------------------------------------------------

    try:

        for index, (group, row) in enumerate(targets, 1):

            ticket_id = row["ticket_id"]

            # Skip successfully processed records after a resume.
            if ticket_id in completed:

                print(
                    f"[{index}/{len(targets)}] "
                    f"{ticket_id} -> checkpoint; skipping",
                    flush=True,
                )

                continue

            prediction = None
            last_error = None
            attempts_used = 0

            # ------------------------------------------------
            # RETRY FAILED MODEL REQUESTS
            # ------------------------------------------------

            for attempt in range(1, retries + 2):

                attempts_used = attempt

                try:

                    raw_prediction = active_caller(
                        base_url=base_url,
                        model=model,
                        prompt=system_prompt(group, taxonomy),
                        text=row["text"],
                        schema=schema,
                        timeout=timeout,
                    )

                    prediction = validate_prediction(
                        raw_prediction,
                        row["text"],
                    )

                    last_error = None
                    break

                except Exception as exc:

                    last_error = (
                        f"{type(exc).__name__}: {exc}"
                    )

                    print(
                        f"Ticket {ticket_id}: "
                        f"attempt {attempt}/{retries + 1} failed: "
                        f"{last_error}",
                        flush=True,
                    )

                    if attempt <= retries:
                        time.sleep(
                            min(3 * attempt, 12)
                        )

            # ------------------------------------------------
            # RECORD PERMANENT FAILURE AND CONTINUE
            # ------------------------------------------------

            if prediction is None:

                failure = {

                    "ticket_id": ticket_id,
                    "source_group": group,

                    "attempts": attempts_used,
                    "error": last_error or "Unknown model error",

                    "recorded_at_utc": utc_now(),
                }

                append_jsonl(
                    failures_path,
                    failure,
                )

                failures[ticket_id] = failure

                save_summary()
                continue

            # ------------------------------------------------
            # ROUTING
            # ------------------------------------------------

            route = route_prediction(
                group,
                row,
                prediction,
            )

            human_intent = (
                row.get("intent_annotator_1") or ""
            ).strip()

            human_urgency = (
                row.get("urgency_annotator_1") or ""
            ).strip()

            comparison = None

            if group == "single_annotator":

                intent_match = (
                    prediction["intent"].strip().casefold()
                    == human_intent.strip().casefold()
                )

                urgency_match = (
                    prediction["urgency"].strip().casefold()
                    == human_urgency.strip().casefold()
                )

                comparison = {

                    "intent_match": intent_match,
                    "urgency_match": urgency_match,

                    "both_match": (
                        intent_match and urgency_match
                    ),
                }

            # ------------------------------------------------
            # BUILD INDEPENDENT MODEL RECORD
            # ------------------------------------------------

            record = {

                "ticket_id": ticket_id,
                "conversation_id": row["conversation_id"],

                "source_group": group,

                "source_annotation_status": row.get(
                    "annotation_status",
                    "",
                ),

                "annotator_1_intent": human_intent,
                "annotator_1_urgency": human_urgency,

                "annotator_2_intent": (
                    row.get("intent_annotator_2") or ""
                ).strip(),

                "annotator_2_urgency": (
                    row.get("urgency_annotator_2") or ""
                ).strip(),

                "model_intent": prediction["intent"],
                "model_urgency": prediction["urgency"],

                "model_status": prediction["status"],

                "language": prediction["language"],

                "needs_language_review": prediction[
                    "needs_language_review"
                ],

                # Preserve the original model-generated evidence.
                "evidence_quote_model": prediction["evidence_quote_model"],

                # Preserve the canonical source-aligned quotation.
                "evidence_quote": prediction["evidence_quote"],

                # Record how the evidence was aligned.
                "evidence_match_method": prediction["evidence_match_method"],

                # Store the validation outcome.
                "evidence_valid": prediction["evidence_valid"],

                "rationale": prediction["rationale"],
                "missing_context": prediction["missing_context"],

                "human_comparison": comparison,

                "route": route,

                "approval_status": "not_approved",
                "is_gold_label": False,

                "model": model,
                "prompt_version": PROMPT_VERSION,

                "processed_at_utc": utc_now(),
            }

            # ------------------------------------------------
            # SAVE CHECKPOINT IMMEDIATELY
            # ------------------------------------------------

            append_jsonl(
                predictions_path,
                record,
            )

            completed[ticket_id] = record

            # A previous failed attempt is no longer unresolved.
            failures.pop(ticket_id, None)

            print(
                f"[{index}/{len(targets)}] "
                f"{ticket_id} -> {route}",
                flush=True,
            )

            # Keep summary current after every successful ticket.
            save_summary()

    except KeyboardInterrupt:

        save_summary()

        print(
            "\nInterrupted. Completed tickets are checkpointed. "
            "Rerun with --resume.",
            flush=True,
        )

        raise

    # --------------------------------------------------------
    # FINAL AUDIT
    # --------------------------------------------------------

    report = save_summary()

    attempt_finished_at = utc_now()
    report["attempt_finished_at_utc"] = attempt_finished_at
    report["completed_at_utc"] = (
        attempt_finished_at if report["run_complete"] else None
    )

    atomic_write_json(
        summary_path,
        report,
    )

    if not report["input_csv_unchanged"]:
        raise RuntimeError(
            "Source CSV hash changed during review. "
            "Results are not trusted."
        )

    return report


# ============================================================
# PLAN COMMAND
# ============================================================

def plan(input_path: Path) -> dict:

    rows, fields = read_csv(input_path)

    statuses = inspect_input(rows, fields)

    targets = select_targets(rows)

    counts = Counter(
        group for group, _ in targets
    )

    return {

        "input": str(input_path.resolve()),

        "total_rows": len(rows),

        "status_counts": statuses,

        "target_counts": dict(
            sorted(counts.items())
        ),

        "planned_total": len(targets),

        "input_will_be_modified": False,
        "gold_labels_will_be_written": False,

        "note": (
            "Context-review predictions use the message only; "
            "they cannot verify missing conversation-thread context."
        ),
    }


# ============================================================
# COMMAND-LINE INTERFACE
# ============================================================

def main() -> None:

    parser = argparse.ArgumentParser(
        description=__doc__
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
    )

    # --------------------------------------------------------
    # PLAN
    # --------------------------------------------------------

    plan_parser = subparsers.add_parser(
        "plan",
        help="Read-only target count; no model call",
    )

    plan_parser.add_argument(
        "input",
        type=Path,
    )

    # --------------------------------------------------------
    # RUN
    # --------------------------------------------------------

    run_parser = subparsers.add_parser(
        "run",
        help="Create separate unapproved model suggestions",
    )

    run_parser.add_argument(
        "input",
        type=Path,
    )

    run_parser.add_argument(
        "--out-dir",
        type=Path,
        required=True,
    )

    run_parser.add_argument(
        "--model",
        required=True,
    )

    run_parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
    )

    run_parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT,
    )

    run_parser.add_argument(
        "--retries",
        type=int,
        default=DEFAULT_RETRIES,
    )

    run_parser.add_argument(
        "--limit",
        type=int,
        default=None,
    )

    run_parser.add_argument(
        "--limit-per-group",
        type=int,
        default=None,
    )

    run_parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Sampling seed; same seed reproduces the same sample",
    )

    run_parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume matching run from its JSONL checkpoint",
    )

    # --------------------------------------------------------
    # EXECUTION
    # --------------------------------------------------------

    args = parser.parse_args()

    if args.command == "plan":

        result = plan(args.input)

    else:

        result = run_review(
            args.input,
            args.out_dir,

            model=args.model,
            base_url=args.base_url,

            timeout=args.timeout,
            retries=args.retries,

            limit=args.limit,
            limit_per_group=args.limit_per_group,

            seed=args.seed,

            resume=args.resume,
        )

    print(
        json.dumps(
            result,
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
