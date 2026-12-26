"""Tests for SupportIQ configuration and PostgreSQL context boundaries."""
from __future__ import annotations

from unittest.mock import Mock
from uuid import uuid4

import pytest

from src.supportiq.config import Settings
from src.supportiq.database import create_database_engine, set_transaction_security_context


def test_production_requires_secure_cookie_and_postgres_database():
    with pytest.raises(ValueError):
        Settings(environment="production", database_url="postgresql://localhost/app",
                 cookie_secure=False)
    with pytest.raises(ValueError):
        Settings(environment="production", database_url="sqlite:///./bad.db")


def test_engine_rejects_non_postgresql_database():
    settings = Settings(database_url="sqlite:///./bad.db")
    with pytest.raises(ValueError):
        create_database_engine(settings)


def test_tenant_security_context_requires_active_transaction():
    session = Mock()
    session.in_transaction.return_value = False
    with pytest.raises(RuntimeError):
        set_transaction_security_context(session, user_id=uuid4(), tenant_id=uuid4())
    session.execute.assert_not_called()


def test_security_context_is_transaction_local_and_clears_tenant_for_global_session():
    session = Mock()
    session.in_transaction.return_value = True
    user_id = uuid4()
    set_transaction_security_context(session, user_id=user_id, tenant_id=None)
    statement, params = session.execute.call_args.args
    assert "set_config('app.user_id', :user_id, true)" in str(statement)
    assert "set_config('app.tenant_id', :tenant_id, true)" in str(statement)
    assert params == {"user_id": str(user_id), "tenant_id": ""}


def test_production_requires_explicit_https_cors_origins():
    base = {
        "environment": "production",
        "database_url": "postgresql://localhost/supportiq",
        "cookie_secure": True,
        "rate_limit_pepper": "production-test-pepper-0123456789abcdef",
    }
    without_pepper = dict(base)
    without_pepper.pop("rate_limit_pepper")
    with pytest.raises(ValueError):
        Settings(**without_pepper, cors_origins="https://app.example.com")
    with pytest.raises(ValueError):
        Settings(**base, cors_origins="*")
    with pytest.raises(ValueError):
        Settings(**base, cors_origins="http://localhost:5173")
    configured = Settings(**base, cors_origins="https://app.example.com")
    assert configured.cors_origin_list == ["https://app.example.com"]
