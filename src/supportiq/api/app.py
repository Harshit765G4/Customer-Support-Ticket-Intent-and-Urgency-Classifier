"""Separate SaaS API entrypoint; legacy ML demo remains under src.api.app."""
from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from src.supportiq.config import Settings
from src.supportiq.database import create_database_engine
from src.supportiq.api.auth import router as auth_router

TAXONOMY_VERSION = "supportiq-core-1.0.0"
INTENT_CODES = ("billing", "technical", "complaint", "general")
URGENCY_CODES = ("low", "medium", "high", "critical")
DEPARTMENT_CODES = (
    "billing_finance",
    "technical_support",
    "customer_relations_escalations",
    "general_support",
)


def create_app(
    *,
    settings: Settings | None = None,
    engine: Any | None = None,
) -> FastAPI:
    """Build the product API without loading or enabling the experimental model."""
    configured = settings or Settings()
    application = FastAPI(
        title="SupportIQ API",
        version="1.0.0",
        description=(
            "Multi-tenant support operations API. Model recommendations are "
            "non-authoritative; human review and assignment remain separate."
        ),
        openapi_url="/api/v1/openapi.json",
        docs_url="/api/v1/docs",
        redoc_url=None,
    )
    origins = configured.cors_origin_list
    if origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=True,
            allow_methods=['GET', 'POST', 'PATCH', 'DELETE'],
            allow_headers=['Content-Type', 'X-CSRF-Token', 'If-Match', 'X-Request-ID'],
        )

    application.state.settings = configured
    application.state.database_engine = engine
    application.state.session_factory = None
    application.include_router(auth_router)

    @application.get("/health/live", tags=["health"])
    def live() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/health/ready", tags=["health"])
    def ready() -> dict[str, str]:
        db_engine = application.state.database_engine
        if db_engine is None and configured.database_url:
            db_engine = create_database_engine(configured)
            application.state.database_engine = db_engine
        if db_engine is None:
            raise HTTPException(status_code=503, detail="database_not_configured")
        try:
            with db_engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except Exception as exc:
            raise HTTPException(status_code=503, detail="database_unavailable") from exc
        return {"status": "ready"}

    @application.get("/api/v1/metadata", tags=["metadata"])
    def metadata() -> dict[str, Any]:
        return {
            "api_version": application.version,
            "taxonomy_version": TAXONOMY_VERSION,
            "intent_codes": list(INTENT_CODES),
            "urgency_codes": list(URGENCY_CODES),
            "department_codes": list(DEPARTMENT_CODES),
            "production_model_enabled": False,
            "human_review_required": True,
            "automatic_assignment_enabled": False,
        }

    return application


app = create_app()
