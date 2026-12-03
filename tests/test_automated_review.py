import csv
import json

import pytest

import src.data.automated_review as review


CUSTOMER_TEXT = "Please refund my order."


def make_prediction(**overrides):
    prediction = {
        "status": "completed",
        "intent": "billing",
        "urgency": "low",
        "language": "en",
        "needs_language_review": False,
        "evidence_quote": "refund",
        "rationale": "The customer explicitly requests a refund.",
        "missing_context": "",
    }

    prediction.update(overrides)
    return prediction


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def mock_ollama_response(monkeypatch, payload):
    def fake_urlopen(request, timeout):
        return FakeResponse(payload)

    monkeypatch.setattr(
        review.urllib.request,
        "urlopen",
        fake_urlopen,
    )


# ============================================================
# PREDICTION VALIDATION
# ============================================================


def test_valid_prediction_passes_validation():
    result = review.validate_prediction(
        make_prediction(),
        CUSTOMER_TEXT,
    )

    assert result["evidence_valid"] is True
    assert result["intent"] == "billing"
    assert result["urgency"] == "low"
    assert result["evidence_quote_model"] == "refund"
    assert result["evidence_quote"] == "refund"
    assert result["evidence_match_method"] == "exact"


def test_prediction_rejects_invalid_field_type():
    prediction = make_prediction(intent=["billing"])

    with pytest.raises(ValueError, match="intent must be a string"):
        review.validate_prediction(
            prediction,
            CUSTOMER_TEXT,
        )


def test_prediction_rejects_non_boolean_language_flag():
    prediction = make_prediction(
        needs_language_review="false"
    )

    with pytest.raises(
        ValueError,
        match="needs_language_review must be boolean",
    ):
        review.validate_prediction(
            prediction,
            CUSTOMER_TEXT,
        )


def test_prediction_rejects_inexact_evidence():
    prediction = make_prediction(
        evidence_quote="I want a refund immediately"
    )

    with pytest.raises(
        ValueError,
        match="exact substring",
    ):
        review.validate_prediction(
            prediction,
            CUSTOMER_TEXT,
        )


def test_needs_context_prediction_requires_explanation():
    prediction = make_prediction(
        status="needs_context",
        intent="",
        urgency="",
        missing_context="",
        evidence_quote="",
    )

    with pytest.raises(
        ValueError,
        match="explain what information is missing",
    ):
        review.validate_prediction(
            prediction,
            CUSTOMER_TEXT,
        )


# ============================================================
# REVIEW ROUTING
# ============================================================


def test_language_review_has_priority_in_routing():
    prediction = review.validate_prediction(
        make_prediction(needs_language_review=True),
        CUSTOMER_TEXT,
    )

    route = review.route_prediction(
        "single_annotator",
        {
            "intent_annotator_1": "billing",
            "urgency_annotator_1": "low",
        },
        prediction,
    )

    assert route == "language_review_required"


def test_routing_ignores_label_capitalization():
    prediction = review.validate_prediction(
        make_prediction(
            intent="billing",
            urgency="low",
        ),
        CUSTOMER_TEXT,
    )

    route = review.route_prediction(
        "single_annotator",
        {
            "intent_annotator_1": " BILLING ",
            "urgency_annotator_1": "LOW",
        },
        prediction,
    )

    assert route == "candidate_model_human_agreement_not_gold"


# ============================================================
# OLLAMA RESPONSE HANDLING
# ============================================================


def test_call_ollama_accepts_valid_json_response(monkeypatch):
    mock_ollama_response(
        monkeypatch,
        {
            "message": {
                "content": '{"status": "completed"}',
            },
            "done": True,
            "done_reason": "stop",
        },
    )

    result = review.call_ollama(
        base_url="http://localhost:11434",
        model="qwen2.5:3b",
        prompt="Test prompt",
        text=CUSTOMER_TEXT,
        schema={},
        timeout=10,
    )

    assert result == {"status": "completed"}


def test_call_ollama_rejects_non_object_api_response(monkeypatch):
    mock_ollama_response(
        monkeypatch,
        [],
    )

    with pytest.raises(
        ValueError,
        match="API response must be a JSON object",
    ):
        review.call_ollama(
            base_url="http://localhost:11434",
            model="qwen2.5:3b",
            prompt="Test prompt",
            text=CUSTOMER_TEXT,
            schema={},
            timeout=10,
        )


def test_call_ollama_rejects_token_limit_response(monkeypatch):
    mock_ollama_response(
        monkeypatch,
        {
            "message": {
                "content": '{"status": "completed"}',
            },
            "done": True,
            "done_reason": "length",
            "eval_count": 768,
        },
    )

    with pytest.raises(
        ValueError,
        match="output token limit",
    ):
        review.call_ollama(
            base_url="http://localhost:11434",
            model="qwen2.5:3b",
            prompt="Test prompt",
            text=CUSTOMER_TEXT,
            schema={},
            timeout=10,
        )


def test_call_ollama_rejects_invalid_prediction_json(monkeypatch):
    mock_ollama_response(
        monkeypatch,
        {
            "message": {
                "content": "not valid JSON",
            },
            "done": True,
            "done_reason": "stop",
        },
    )

    with pytest.raises(
        ValueError,
        match="invalid or incomplete JSON",
    ):
        review.call_ollama(
            base_url="http://localhost:11434",
            model="qwen2.5:3b",
            prompt="Test prompt",
            text=CUSTOMER_TEXT,
            schema={},
            timeout=10,
        )


# ============================================================
# CHECKPOINT AND FAILURE-HISTORY HANDLING
# ============================================================


def test_load_jsonl_rejects_non_object_records(tmp_path):
    path = tmp_path / "model_review.jsonl"
    path.write_text("[]\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Expected a JSON object"):
        review.load_jsonl(path)


def test_load_jsonl_rejects_duplicate_ticket_ids(tmp_path):
    path = tmp_path / "model_review.jsonl"

    record = {
        "ticket_id": "ticket-1",
        "is_gold_label": False,
    }

    path.write_text(
        json.dumps(record) + "\n" +
        json.dumps(record) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Duplicate ticket_id"):
        review.load_jsonl(path, require_gold_false=True)


def test_load_failure_history_rejects_non_object_records(tmp_path):
    path = tmp_path / "failures.jsonl"
    path.write_text("null\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Expected a JSON object"):
        review.load_failure_history(path)


def test_load_failure_history_retains_latest_failure(tmp_path):
    path = tmp_path / "failures.jsonl"

    first = {
        "ticket_id": "ticket-1",
        "error": "First failure",
    }

    second = {
        "ticket_id": "ticket-1",
        "error": "Second failure",
    }

    path.write_text(
        json.dumps(first) + "\n" +
        json.dumps(second) + "\n",
        encoding="utf-8",
    )

    result = review.load_failure_history(path)

    assert result["ticket-1"]["error"] == "Second failure"


def test_append_jsonl_writes_valid_record_and_newline(tmp_path):
    path = tmp_path / "checkpoint.jsonl"

    record = {
        "ticket_id": "ticket-1",
        "is_gold_label": False,
    }

    review.append_jsonl(path, record)

    content = path.read_text(encoding="utf-8")

    assert content.endswith("\n")
    assert json.loads(content)["ticket_id"] == "ticket-1"


# ============================================================
# CHECKPOINT / RESUME INTEGRATION
# ============================================================


def test_run_review_resume_skips_completed_ticket(tmp_path):
    """A resumed run must skip the ticket already in its checkpoint."""

    source = tmp_path / "annotations.csv"
    output_dir = tmp_path / "review_run"

    intent = sorted(review.INTENTS)[0]
    urgency = sorted(review.URGENCIES)[0]

    row = {
        "ticket_id": "test_ticket_001",
        "conversation_id": "test_conversation_001",
        "text": "Please refund my order.",
        "annotation_status": "annotator_1_complete",
        "intent_annotator_1": intent,
        "urgency_annotator_1": urgency,
    }

    with source.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(row.keys()),
        )
        writer.writeheader()
        writer.writerow(row)

    original_hash = review.file_hash(source)
    model_calls = []

    def fake_caller(**kwargs):
        model_calls.append(kwargs["text"])

        return {
            "status": "completed",
            "intent": intent,
            "urgency": urgency,
            "language": "en",
            "needs_language_review": False,
            "evidence_quote": "refund",
            "rationale": "The customer explicitly requests a refund.",
            "missing_context": "",
        }

    first_result = review.run_review(
        input_path=source,
        out_dir=output_dir,
        model="test-model",
        retries=0,
        caller=fake_caller,
    )

    assert len(model_calls) == 1
    assert first_result["processed_records"] == 1
    assert first_result["remaining_records"] == 0
    assert first_result["run_complete"] is True

    second_result = review.run_review(
        input_path=source,
        out_dir=output_dir,
        model="test-model",
        retries=0,
        resume=True,
        caller=fake_caller,
    )

    assert len(model_calls) == 1
    assert second_result["processed_records"] == 1
    assert second_result["remaining_records"] == 0
    assert second_result["run_complete"] is True

    checkpoint = review.load_jsonl(
        output_dir / "model_review.jsonl",
        require_gold_false=True,
    )

    assert len(checkpoint) == 1
    assert "test_ticket_001" in checkpoint
    assert checkpoint["test_ticket_001"]["is_gold_label"] is False

    assert review.file_hash(source) == original_hash
    assert second_result["input_csv_unchanged"] is True
    assert second_result["gold_labels_written"] is False

    saved = checkpoint["test_ticket_001"]

    assert saved["evidence_quote_model"] == "refund"
    assert saved["evidence_quote"] == "refund"
    assert saved["evidence_match_method"] == "exact"
    assert saved["evidence_valid"] is True


# ============================================================
# EVIDENCE ALIGNMENT
# ============================================================


def test_evidence_alignment_recovers_missing_whitespace():
    message = (
        "very upset [SOCIAL_HANDLE] and [SOCIAL_HANDLE] "
        "I preordered #reputation in August"
    )

    hint = (
        "very upset [SOCIAL_HANDLE] and [SOCIAL_HANDLE] "
        "I preordered #reputation inAugust"
    )

    result = review.validate_prediction(
        make_prediction(evidence_quote=hint),
        message,
    )

    assert result["evidence_quote_model"] == hint
    assert result["evidence_quote"] == message
    assert result["evidence_quote"] in message
    assert result["evidence_valid"] is True
    assert result["evidence_match_method"] == "normalized_unique"


def test_evidence_alignment_recovers_missing_placeholder_brackets():
    message = (
        "[SOCIAL_HANDLE] Comcast his having major outages today. "
        "I have been up and down all day."
    )

    hint = "SOCIAL_HANDLE Comcast his having major outages today."

    result = review.validate_prediction(
        make_prediction(evidence_quote=hint),
        message,
    )

    expected = (
        "[SOCIAL_HANDLE] Comcast his having major outages today."
    )

    assert result["evidence_quote_model"] == hint
    assert result["evidence_quote"] == expected
    assert result["evidence_quote"] in message
    assert result["evidence_valid"] is True
    assert result["evidence_match_method"] == "normalized_unique"


def test_evidence_alignment_rejects_ambiguous_match():
    message = "ref!und requested. ref?und requested."
    hint = "refund requested"

    with pytest.raises(ValueError, match="ambiguous"):
        review.align_evidence_quote(hint, message)


def test_evidence_preserves_original_capitalization():
    message = (
        "[SOCIAL_HANDLE] Nope, not good enough. "
        "If this happens again I’m done with Uber eats"
    )

    model_hint = "Not good enough."

    result = review.validate_prediction(
        make_prediction(evidence_quote=model_hint),
        message,
    )

    assert result["evidence_quote_model"] == model_hint
    assert result["evidence_quote"] == "not good enough."
    assert result["evidence_quote"] in message
    assert result["evidence_valid"] is True
    assert result["evidence_match_method"] == "normalized_unique"
