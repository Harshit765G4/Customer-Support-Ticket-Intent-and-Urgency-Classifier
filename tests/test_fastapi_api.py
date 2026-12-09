"""Contract tests for the optional FastAPI layer; no model checkpoint required."""
from __future__ import annotations

import pytest

fastapi = pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from src.api.app import create_app  # noqa: E402


class FakePredictor:
    model_version = "multitask_distilbert_v3"
    device = "cpu"

    def metadata(self):
        return {
            "model_version": self.model_version,
            "device": "cpu",
            "confidence_calibrated": False,
            "human_review_required": True,
            "experimental_only": True,
        }

    def predict(self, text: str):
        return {
            "model_version": self.model_version,
            "intent": "complaint",
            "intent_confidence": 0.73,
            "intent_probabilities": {
                "billing": 0.05,
                "technical": 0.12,
                "complaint": 0.73,
                "general": 0.10,
            },
            "urgency": {
                "urgency": "medium",
                "urgency_confidence": 0.8,
                "urgency_probabilities": {
                    "low": 0.1,
                    "medium": 0.8,
                    "high": 0.1,
                    "critical": 0.0,
                },
                "calibrated": False,
                "requires_validation": True,
            },
            "department": "Customer Experience and Escalations",
            "review_required": False,  # API must force this to True.
            "review_reasons": ["experimental_model_labels_not_gold"],
            "model_scope": {"experimental_only": True},
        }


def test_health_and_metadata_with_injected_predictor():
    client = TestClient(create_app(predictor=FakePredictor()))

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["model_loaded"] is True
    assert health.json()["model_version"] == "multitask_distilbert_v3"

    metadata = client.get("/metadata")
    assert metadata.status_code == 200
    assert metadata.json()["human_review_required"] is True
    assert metadata.json()["intent_classes"] == [
        "billing", "technical", "complaint", "general"
    ]


def test_predict_returns_structured_result_and_forces_review():
    client = TestClient(create_app(predictor=FakePredictor()))
    response = client.post(
        "/predict",
        json={"text": "I have contacted support repeatedly without a resolution."},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["intent"] == "complaint"
    assert body["department"] == "Customer Experience and Escalations"
    assert body["review_required"] is True
    assert body["urgency"]["calibrated"] is False


def test_predict_rejects_blank_text():
    client = TestClient(create_app(predictor=FakePredictor()))
    response = client.post("/predict", json={"text": "   "})
    assert response.status_code == 422


def test_predict_rejects_extra_fields():
    client = TestClient(create_app(predictor=FakePredictor()))
    response = client.post(
        "/predict",
        json={"text": "I need help", "unexpected": "not allowed"},
    )
    assert response.status_code == 422


def test_predict_handles_inference_validation_error():
    class InvalidPredictor(FakePredictor):
        def predict(self, text: str):
            raise ValueError("invalid ticket")

    client = TestClient(create_app(predictor=InvalidPredictor()))
    response = client.post("/predict", json={"text": "valid text"})
    assert response.status_code == 422
    assert response.json()["detail"] == "invalid ticket"
