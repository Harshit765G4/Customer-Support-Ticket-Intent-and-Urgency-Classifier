"""PostgreSQL integration tests for tenant RLS and runtime-role boundaries.

These tests are skipped in the ordinary unit-test job. The dedicated CI job
provides a disposable PostgreSQL database and runs the Alembic migration first.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from src.supportiq.database import set_transaction_security_context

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
def database_engine() -> Engine:
    assert DATABASE_URL is not None
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)

    with engine.begin() as connection:
        connection.exec_driver_sql(
            "DO $$ BEGIN "
            "IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_runtime') THEN "
            "CREATE ROLE app_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
            "NOINHERIT NOBYPASSRLS; "
            "END IF; END $$"
        )
        connection.exec_driver_sql(
            "ALTER ROLE app_runtime NOLOGIN NOSUPERUSER NOCREATEDB "
            "NOCREATEROLE NOINHERIT NOBYPASSRLS"
        )
        support_role_exists = connection.execute(
            text("SELECT 1 FROM pg_roles WHERE rolname = 'supportiq_test_app'")
        ).scalar_one_or_none()
        if support_role_exists is None:
            connection.exec_driver_sql(
                "CREATE ROLE supportiq_test_app NOLOGIN NOSUPERUSER NOCREATEDB "
                "NOCREATEROLE INHERIT NOBYPASSRLS"
            )
        connection.exec_driver_sql(
            "ALTER ROLE supportiq_test_app NOLOGIN NOSUPERUSER NOCREATEDB "
            "NOCREATEROLE INHERIT NOBYPASSRLS"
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
def tenant_fixture(database_engine: Engine) -> dict[str, object]:
    user_a, user_b = uuid4(), uuid4()
    tenant_a, tenant_b, tenant_c = uuid4(), uuid4(), uuid4()
    membership_a, membership_b, membership_c = uuid4(), uuid4(), uuid4()

    with database_engine.begin() as connection:
        for user_id in (user_a, user_b):
            connection.execute(
                text("INSERT INTO users (id, account_status) VALUES (:id, 'active')"),
                {"id": user_id},
            )
        for tenant_id, name in (
            (tenant_a, "Tenant A"),
            (tenant_b, "Tenant B"),
            (tenant_c, "Tenant C"),
        ):
            connection.execute(
                text(
                    "INSERT INTO tenants (id, display_name, status) "
                    "VALUES (:id, :name, 'active')"
                ),
                {"id": tenant_id, "name": name},
            )
        connection.execute(
            text(
                "INSERT INTO memberships (id, tenant_id, user_id, status, joined_at) "
                "VALUES (:id, :tenant, :user, 'active', :joined)"
            ),
            [
                {"id": membership_a, "tenant": tenant_a, "user": user_a,
                 "joined": datetime.now(timezone.utc)},
                {"id": membership_b, "tenant": tenant_b, "user": user_a,
                 "joined": datetime.now(timezone.utc)},
                {"id": membership_c, "tenant": tenant_b, "user": user_b,
                 "joined": datetime.now(timezone.utc)},
            ],
        )

    return {
        "user_a": user_a,
        "user_b": user_b,
        "tenant_a": tenant_a,
        "tenant_b": tenant_b,
        "tenant_c": tenant_c,
        "membership_a": membership_a,
        "membership_b": membership_b,
        "membership_c": membership_c,
    }


def _runtime_session(engine: Engine) -> Session:
    connection = engine.connect()
    session = Session(bind=connection, expire_on_commit=False)
    session.info["test_connection"] = connection
    return session


def _close_session(session: Session) -> None:
    connection = session.info["test_connection"]
    session.close()
    connection.close()


def test_app_runtime_is_not_privileged(database_engine: Engine):
    with database_engine.connect() as connection:
        row = connection.execute(
            text(
                "SELECT rolsuper, rolbypassrls, rolcreaterole, rolinherit "
                "FROM pg_roles WHERE rolname = 'app_runtime'"
            )
        ).one()
        assert row.rolsuper is False
        assert row.rolbypassrls is False
        assert row.rolcreaterole is False
        assert row.rolinherit is False

        app_role = connection.execute(
            text(
                "SELECT rolsuper, rolbypassrls, rolcreaterole, rolinherit "
                "FROM pg_roles WHERE rolname = 'supportiq_test_app'"
            )
        ).one()
        assert app_role.rolsuper is False
        assert app_role.rolbypassrls is False
        assert app_role.rolcreaterole is False
        assert app_role.rolinherit is True

        connection.execute(text("SET ROLE supportiq_test_app"))
        with pytest.raises(Exception):
            connection.execute(text("CREATE TABLE forbidden_runtime_ddl (id integer)"))


def test_pretenant_discovery_returns_only_authenticated_users_memberships(
    database_engine: Engine, tenant_fixture: dict[str, object]
):
    session = _runtime_session(database_engine)
    try:
        with session.begin():
            session.execute(text("SET LOCAL ROLE supportiq_test_app"))
            set_transaction_security_context(
                session, user_id=tenant_fixture["user_a"], tenant_id=None
            )
            membership_rows = session.execute(
                text("SELECT tenant_id FROM memberships ORDER BY tenant_id")
            ).scalars().all()
            tenant_rows = session.execute(
                text("SELECT id FROM tenants ORDER BY id")
            ).scalars().all()

            assert set(membership_rows) == {
                tenant_fixture["tenant_a"], tenant_fixture["tenant_b"]
            }
            assert set(tenant_rows) == {
                tenant_fixture["tenant_a"], tenant_fixture["tenant_b"]
            }
    finally:
        _close_session(session)


def test_selected_tenant_context_filters_memberships_and_other_tenant_inserts(
    database_engine: Engine, tenant_fixture: dict[str, object]
):
    session = _runtime_session(database_engine)
    try:
        with session.begin():
            session.execute(text("SET LOCAL ROLE supportiq_test_app"))
            set_transaction_security_context(
                session,
                user_id=tenant_fixture["user_a"],
                tenant_id=tenant_fixture["tenant_a"],
            )
            visible = session.execute(
                text("SELECT id FROM memberships ORDER BY id")
            ).scalars().all()
            assert visible == [tenant_fixture["membership_a"]]

            with pytest.raises(Exception):
                with session.begin_nested():
                    session.execute(
                        text(
                            "INSERT INTO memberships (id, tenant_id, user_id, status) "
                            "VALUES (:id, :tenant, :user, 'active')"
                        ),
                        {
                            "id": uuid4(),
                            "tenant": tenant_fixture["tenant_b"],
                            "user": tenant_fixture["user_a"],
                        },
                    )
    finally:
        _close_session(session)


def test_transaction_local_tenant_context_does_not_leak_through_connection_pool(
    database_engine: Engine, tenant_fixture: dict[str, object]
):
    connection = database_engine.connect()
    try:
        first = Session(bind=connection)
        with first.begin():
            first.execute(text("SET LOCAL ROLE supportiq_test_app"))
            set_transaction_security_context(
                first,
                user_id=tenant_fixture["user_a"],
                tenant_id=tenant_fixture["tenant_a"],
            )
            assert first.execute(text("SELECT count(*) FROM memberships")).scalar_one() == 1
        first.close()

        second = Session(bind=connection)
        with second.begin():
            second.execute(text("SET LOCAL ROLE supportiq_test_app"))
            rows = second.execute(text("SELECT id FROM memberships")).scalars().all()
            assert rows == []
        second.close()
    finally:
        connection.close()
