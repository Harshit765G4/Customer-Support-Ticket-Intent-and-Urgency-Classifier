"""PostgreSQL connection and transaction-local security context helpers."""
from __future__ import annotations

from collections.abc import Generator
from uuid import UUID

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.engine import make_url

from src.supportiq.config import Settings


def create_database_engine(settings: Settings) -> Engine:
    """Create a PostgreSQL engine; SQLite is not a tenant-isolation test substitute."""
    if not settings.database_url:
        raise ValueError("SUPPORTIQ_DATABASE_URL is not configured")
    driver = make_url(settings.database_url).drivername
    if not driver.startswith("postgresql"):
        raise ValueError("SupportIQ persistence requires PostgreSQL")
    return create_engine(
        settings.database_url,
        pool_pre_ping=True,
        pool_recycle=1800,
        hide_parameters=True,
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create non-autocommit sessions; callers own transaction boundaries."""
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def set_transaction_security_context(
    session: Session,
    *,
    user_id: UUID,
    tenant_id: UUID | None,
) -> None:
    """Set user and tenant GUCs for the current transaction only.

    This must run after a transaction has begun. PostgreSQL's third set_config
    argument is true (transaction-local), so pooled connections do not leak a
    previous request's tenant context after commit or rollback.
    """
    if not session.in_transaction():
        raise RuntimeError("security context requires an active database transaction")

    session.execute(
        text(
            "SELECT "
            "set_config('app.user_id', :user_id, true), "
            "set_config('app.tenant_id', :tenant_id, true)"
        ),
        {
            "user_id": str(user_id),
            "tenant_id": str(tenant_id) if tenant_id is not None else "",
        },
    )


def get_db_session(factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    """FastAPI dependency that closes the session and rolls back abandoned work."""
    session = factory()
    try:
        yield session
    finally:
        if session.in_transaction():
            session.rollback()
        session.close()
