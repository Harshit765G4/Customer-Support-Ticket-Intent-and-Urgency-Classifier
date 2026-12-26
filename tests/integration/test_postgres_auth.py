"""PostgreSQL integration coverage for setup, sessions, CSRF and workspace context."""
from __future__ import annotations

import os
from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select, text
from sqlalchemy.orm import Session

from src.supportiq.api.app import create_app
from src.supportiq.config import Settings
from src.supportiq.models import AccountProof, AuthSession, Membership, Tenant, User, VerifiedIdentity, utc_now
from src.supportiq.security import new_opaque_token, token_digest

def _integration_database_url() -> str | None:
    """Only allow destructive PostgreSQL integration fixtures on supportiq_test."""
    value = os.getenv("SUPPORTIQ_DATABASE_URL")
    if not value:
        return None
    from sqlalchemy.engine import make_url

    try:
        database_name = make_url(value).database
    except Exception as exc:
        raise RuntimeError("SUPPORTIQ_DATABASE_URL is not a valid SQLAlchemy URL") from exc
    if database_name != "supportiq_test":
        raise RuntimeError(
            "PostgreSQL integration tests are restricted to the disposable "
            "'supportiq_test' database. Do not point them at the local 'supportiq' "
            "development database or production."
        )
    return value


DATABASE_URL = _integration_database_url()
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="requires disposable PostgreSQL")


@pytest.fixture(scope="module")
def admin_engine():
    assert DATABASE_URL is not None
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "DO $$ BEGIN "
            "IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_runtime') THEN "
            "CREATE ROLE app_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
            "NOINHERIT NOBYPASSRLS; END IF; END $$"
        )
        connection.exec_driver_sql(
            "ALTER ROLE app_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS"
        )
        connection.exec_driver_sql(
            "DO $$ BEGIN "
            "IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'supportiq_test_app') THEN "
            "CREATE ROLE supportiq_test_app NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
            "INHERIT NOBYPASSRLS; END IF; END $$"
        )
        connection.exec_driver_sql(
            "ALTER ROLE supportiq_test_app NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE INHERIT NOBYPASSRLS"
        )
        connection.exec_driver_sql("GRANT app_runtime TO supportiq_test_app")
        connection.exec_driver_sql("GRANT USAGE ON SCHEMA public TO app_runtime")
        connection.exec_driver_sql(
            "GRANT SELECT, INSERT, UPDATE ON users, verified_identities, "
            "user_credentials, auth_sessions TO app_runtime"
        )
        connection.exec_driver_sql("GRANT SELECT ON tenants, memberships TO app_runtime")
        connection.exec_driver_sql("GRANT INSERT, UPDATE ON memberships TO app_runtime")
        connection.exec_driver_sql("GRANT UPDATE ON tenants TO app_runtime")
        connection.exec_driver_sql("GRANT SELECT, UPDATE ON auth_proofs TO app_runtime")
        connection.exec_driver_sql("GRANT SELECT, INSERT, UPDATE ON auth_rate_limits TO app_runtime")
    yield engine
    engine.dispose()


@pytest.fixture()
def runtime_engine(admin_engine):
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)

    @event.listens_for(engine, "connect")
    def set_runtime_role(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("SET ROLE supportiq_test_app")
        dbapi_connection.commit()
        cursor.close()

    yield engine
    engine.dispose()


def _provision_setup_proof(admin_engine, role_code: str):
    now = utc_now()
    token = new_opaque_token()
    email = f"{uuid4().hex}@example.test"
    with Session(admin_engine) as db, db.begin():
        user = User(account_status="pending_activation", created_at=now, updated_at=now)
        tenant = Tenant(
            display_name=f"Workspace {uuid4().hex[:8]}",
            status="pending_activation",
            created_at=now,
            updated_at=now,
        )
        db.add_all([user, tenant])
        db.flush()
        identity = VerifiedIdentity(
            user_id=user.id,
            identity_type="email",
            normalized_value=email,
            verified_at=None,
            created_at=now,
        )
        membership = Membership(
            tenant_id=tenant.id,
            user_id=user.id,
            role_code=role_code,
            status="invited",
            created_at=now,
            updated_at=now,
        )
        db.add_all([identity, membership])
        db.flush()
        proof = AccountProof(
            user_id=user.id,
            tenant_id=tenant.id,
            membership_id=membership.id,
            purpose="setup",
            token_hash=token_digest(token),
            created_at=now,
            expires_at=now + timedelta(hours=24),
        )
        db.add(proof)
        user_id = user.id
        membership_id = membership.id
    return token, email, user_id, membership_id


def _client(runtime_engine):
    settings = Settings(
        _env_file=None,
        environment="test",
        cookie_secure=False,
        database_url=DATABASE_URL,
        rate_limit_pepper="integration-test-pepper-0123456789",
    )
    app = create_app(settings=settings, engine=runtime_engine)
    return TestClient(app)


def test_setup_proof_activation_csrf_workspace_selection_and_session_rotation(
    admin_engine, runtime_engine
):
    token, email, user_id, membership_id = _provision_setup_proof(admin_engine, "agent")
    client = _client(runtime_engine)
    initial_pw = "Correct-Horse-Battery-55"
    activated = client.post(
        "/api/v1/auth/activate",
        json={"token": token, "password": initial_pw},
    )
    assert activated.status_code == 200
    assert activated.json()["user_id"] == str(user_id)
    csrf = activated.json()["csrf_token"]

    workspaces = client.get("/api/v1/auth/workspaces")
    assert workspaces.status_code == 200
    assert len(workspaces.json()["workspaces"]) == 1
    assert workspaces.json()["workspaces"][0]["membership_id"] == str(membership_id)

    missing_csrf = client.post(
        "/api/v1/workspaces/select",
        json={"membership_id": str(membership_id)},
    )
    assert missing_csrf.status_code == 403

    selected = client.post(
        "/api/v1/workspaces/select",
        json={"membership_id": str(membership_id)},
        headers={"X-CSRF-Token": csrf},
    )
    assert selected.status_code == 200
    assert selected.json()["role_code"] == "agent"

    rotated = client.post(
        "/api/v1/auth/session/rotate",
        headers={"X-CSRF-Token": csrf},
    )
    assert rotated.status_code == 200
    new_csrf = rotated.json()["csrf_token"]
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == email
    assert me.json()["active_tenant_id"] is not None

    logged_out = client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": new_csrf},
    )
    assert logged_out.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.post(
        "/api/v1/auth/activate",
        json={"token": token, "password": initial_pw},
    ).status_code == 400


def test_owner_cannot_select_workspace_before_mfa(admin_engine, runtime_engine):
    token, _email, _user_id, membership_id = _provision_setup_proof(admin_engine, "owner")
    client = _client(runtime_engine)
    initial_pw = "Correct-Horse-Battery-56"
    activated = client.post(
        "/api/v1/auth/activate",
        json={"token": token, "password": initial_pw},
    )
    assert activated.status_code == 200
    response = client.post(
        "/api/v1/workspaces/select",
        json={"membership_id": str(membership_id)},
        headers={"X-CSRF-Token": activated.json()["csrf_token"]},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "mfa_verification_required"


def test_password_reset_consumes_proof_and_revokes_existing_sessions(admin_engine, runtime_engine):
    token, email, user_id, _membership_id = _provision_setup_proof(admin_engine, "agent")
    client = _client(runtime_engine)
    initial_pw = "Correct-Horse-Battery-57"
    activated = client.post(
        "/api/v1/auth/activate",
        json={"token": token, "password": initial_pw},
    )
    assert activated.status_code == 200
    now = utc_now()
    reset_token = new_opaque_token()
    with Session(admin_engine) as db, db.begin():
        db.add(
            AccountProof(
                user_id=user_id,
                purpose="password_reset",
                token_hash=token_digest(reset_token),
                created_at=now,
                expires_at=now + timedelta(minutes=30),
            )
        )

    reset_pw = "New-Correct-Horse-Battery-58"
    reset = client.post(
        "/api/v1/auth/password/reset",
        json={"token": reset_token, "new_password": reset_pw},
    )
    assert reset.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": reset_pw},
    )
    assert login.status_code == 200
    other_pw = "Another-Correct-Horse-59"
    replay = client.post(
        "/api/v1/auth/password/reset",
        json={"token": reset_token, "new_password": other_pw},
    )
    assert replay.status_code == 400


def test_login_errors_are_generic_for_unknown_and_known_accounts(admin_engine, runtime_engine):
    token, email, _user_id, _membership_id = _provision_setup_proof(admin_engine, "agent")
    client = _client(runtime_engine)
    initial_pw = "Correct-Horse-Battery-60"
    wrong_pw = "Mauve-River-Maple-61"
    activated = client.post(
        "/api/v1/auth/activate",
        json={"token": token, "password": initial_pw},
    )
    assert activated.status_code == 200

    unknown = client.post(
        "/api/v1/auth/login",
        json={"email": "missing-account@example.test", "password": wrong_pw},
    )
    known = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": wrong_pw},
    )
    assert unknown.status_code == known.status_code == 401
    assert unknown.json() == known.json() == {"detail": "invalid_credentials"}


def test_login_rate_limit_blocks_correct_credentials_after_five_failures(admin_engine, runtime_engine):
    token, email, _user_id, _membership_id = _provision_setup_proof(admin_engine, "agent")
    client = _client(runtime_engine)
    initial_pw = "Correct-Horse-Battery-62"
    wrong_pw = "Teal-Quartz-Cloud-63"
    activated = client.post(
        "/api/v1/auth/activate",
        json={"token": token, "password": initial_pw},
    )
    assert activated.status_code == 200

    for _ in range(5):
        failed = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": wrong_pw},
        )
        assert failed.status_code == 401

    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": initial_pw},
    )
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == "login_temporarily_unavailable"


def test_blocklisted_setup_password_does_not_consume_setup_proof(admin_engine, runtime_engine):
    token, _email, _user_id, _membership_id = _provision_setup_proof(admin_engine, "agent")
    client = _client(runtime_engine)

    blocklisted_pw = "Pass" + "word12345"
    rejected = client.post(
        "/api/v1/auth/activate",
        json={"token": token, "password": blocklisted_pw},
    )
    assert rejected.status_code == 422
    assert rejected.json()["detail"] == "password_policy_failed"

    accepted_pw = "Safe-Correct-Horse-64"
    accepted = client.post(
        "/api/v1/auth/activate",
        json={"token": token, "password": accepted_pw},
    )
    assert accepted.status_code == 200


def test_expired_session_is_rejected_and_revoked(admin_engine, runtime_engine):
    token, _email, _user_id, _membership_id = _provision_setup_proof(admin_engine, "agent")
    client = _client(runtime_engine)
    initial_pw = "Safe-Correct-Horse-65"
    activated = client.post(
        "/api/v1/auth/activate",
        json={"token": token, "password": initial_pw},
    )
    assert activated.status_code == 200

    raw_session_token = client.cookies.get("supportiq_session")
    assert raw_session_token
    with Session(admin_engine) as db, db.begin():
        session = db.scalar(
            select(AuthSession).where(AuthSession.token_hash == token_digest(raw_session_token))
        )
        assert session is not None
        now = utc_now()
        session.created_at = now - timedelta(hours=1)
        session.expires_at = now - timedelta(seconds=1)

    expired = client.get("/api/v1/auth/me")
    assert expired.status_code == 401
    assert expired.json()["detail"] == "session_expired"
