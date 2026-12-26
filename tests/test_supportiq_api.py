"""Contract tests for the initial SupportIQ SaaS API entrypoint."""
from __future__ import annotations

from fastapi.testclient import TestClient

from src.supportiq.api.app import create_app
from src.supportiq.config import Settings


def _test_settings() -> Settings:
    # Keep local developer .env values out of hermetic unit/API tests.
    return Settings(_env_file=None, environment="test")


def test_product_api_metadata_uses_approved_taxonomy_and_never_enables_demo_model():
    client = TestClient(create_app(settings=_test_settings()))
    response = client.get("/api/v1/metadata")
    assert response.status_code == 200
    body = response.json()
    assert body["taxonomy_version"] == "supportiq-core-1.0.0"
    assert body["intent_codes"] == ["billing", "technical", "complaint", "general"]
    assert body["urgency_codes"] == ["low", "medium", "high", "critical"]
    assert body["production_model_enabled"] is False
    assert body["human_review_required"] is True
    assert body["automatic_assignment_enabled"] is False


def test_live_health_is_available_without_database():
    client = TestClient(create_app(settings=_test_settings()))
    assert client.get("/health/live").json() == {"status": "ok"}


def test_readiness_fails_closed_without_database():
    client = TestClient(create_app(settings=_test_settings()))
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["detail"] == "database_not_configured"


def test_readiness_checks_injected_database_engine():
    class Connection:
        def __enter__(self):
            return self
        def __exit__(self, *_args):
            return False
        def execute(self, _statement):
            return 1

    class Engine:
        def connect(self):
            return Connection()

    client = TestClient(create_app(settings=_test_settings(), engine=Engine()))
    assert client.get("/health/ready").json() == {"status": "ready"}


def test_authentication_routes_are_registered_without_public_self_signup():
    client = TestClient(create_app(settings=_test_settings()))
    schema = client.get("/api/v1/openapi.json").json()
    paths = schema["paths"]
    assert "/api/v1/auth/activate" in paths
    assert "/api/v1/auth/login" in paths
    assert "/api/v1/auth/password/reset" in paths
    assert "/api/v1/auth/workspaces" in paths
    assert "/api/v1/workspaces/select" in paths
    assert "/api/v1/auth/logout" in paths
    assert "/api/v1/auth/register" not in paths
