"""Local FastAPI service for the experimental customer-support classifier.

The model is loaded lazily on the first prediction request and then reused.
Run locally with:
    python -m uvicorn src.api.app:app --host 127.0.0.1 --port 8000
"""
from __future__ import annotations

import logging
import os
import threading
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.serving.decision_layer import DEPARTMENT_BY_INTENT
from src.serving.model_service import (
    DistilBERTTicketPredictor,
    INTENT_ORDER,
    URGENCY_ORDER,
)

logger = logging.getLogger(__name__)


class PredictionRequest(BaseModel):
    """A single customer-support ticket."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=10_000)

    @field_validator("text")
    @classmethod
    def text_must_contain_non_whitespace(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text must contain at least one non-whitespace character")
        return value


class UrgencyPrediction(BaseModel):
    urgency: str
    urgency_confidence: float
    urgency_probabilities: dict[str, float]
    calibrated: bool
    requires_validation: bool


class PredictionResponse(BaseModel):
    model_version: str
    intent: str
    intent_confidence: float
    intent_probabilities: dict[str, float]
    urgency: UrgencyPrediction
    department: str
    review_required: bool
    review_reasons: list[str]
    model_scope: dict[str, Any]


def create_app(
    *,
    predictor: Any | None = None,
    model_dir: str | Path | None = None,
    device: str | None = None,
) -> FastAPI:
    """Create the API app; predictor injection keeps API tests lightweight."""
    application = FastAPI(
        title="Customer Support Intent Classifier API",
        version="0.1.0",
        description=(
            "Experimental multi-task DistilBERT API. Predictions are suggestions; "
            "every ticket requires human review until labels and confidence are validated."
        ),
    )

    application.state.predictor = predictor
    application.state.model_load_lock = threading.Lock()
    configured_model_dir = Path(
        model_dir
        or os.getenv(
            "CUSTOMER_SUPPORT_MODEL_DIR",
            "experiments/multitask_distilbert_v3",
        )
    )
    configured_device = device or os.getenv("CUSTOMER_SUPPORT_DEVICE", "auto")

    origins_raw = os.getenv(
        "CUSTOMER_SUPPORT_CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )
    origins = [origin.strip() for origin in origins_raw.split(",") if origin.strip()]
    if origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=False,
            allow_methods=["GET", "POST"],
            allow_headers=["Content-Type"],
        )

    def get_predictor() -> Any:
        existing = application.state.predictor
        if existing is not None:
            return existing

        with application.state.model_load_lock:
            existing = application.state.predictor
            if existing is not None:
                return existing
            try:
                loaded = DistilBERTTicketPredictor(
                    configured_model_dir,
                    device=configured_device,
                    local_files_only=True,
                )
                application.state.predictor = loaded
                logger.info(
                    "Loaded classifier model version=%s device=%s",
                    loaded.model_version,
                    loaded.device,
                )
                return loaded
            except Exception as exc:
                logger.exception("Unable to load the configured classifier checkpoint")
                raise HTTPException(
                    status_code=503,
                    detail=(
                        "Classifier model is unavailable. Check the model directory, "
                        "ML dependencies and server logs."
                    ),
                ) from exc

    @application.get("/health", tags=["system"])
    def health() -> dict[str, Any]:
        loaded = application.state.predictor is not None
        return {
            "status": "ok",
            "model_loaded": loaded,
            "model_version": (
                application.state.predictor.model_version if loaded else None
            ),
        }

    @application.get("/metadata", tags=["system"])
    def metadata() -> dict[str, Any]:
        loaded = application.state.predictor
        loaded_metadata = loaded.metadata() if loaded is not None else None
        return {
            "api_version": application.version,
            "task": "multi_task_classification",
            "model_version": (
                loaded.model_version if loaded is not None else configured_model_dir.name
            ),
            "model_loaded": loaded is not None,
            "intent_classes": list(INTENT_ORDER),
            "urgency_classes": list(URGENCY_ORDER),
            "department_mapping": DEPARTMENT_BY_INTENT,
            "confidence_calibrated": False,
            "human_review_required": True,
            "experimental_only": True,
            "model_metadata": loaded_metadata,
        }

    @application.post(
        "/predict",
        response_model=PredictionResponse,
        tags=["prediction"],
    )
    def predict(request: PredictionRequest) -> dict[str, Any]:
        loaded = get_predictor()
        try:
            result = loaded.predict(request.text)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except Exception as exc:
            logger.exception("Classifier inference failed")
            raise HTTPException(
                status_code=500,
                detail="Prediction failed. Check server logs for details.",
            ) from exc

        # API-level safety invariant: experimental output is never auto-approved.
        result["review_required"] = True
        return result

    return application


app = create_app()
