"""Request-scoped SQLAlchemy session dependency for SupportIQ."""
from __future__ import annotations
from collections.abc import Generator
from fastapi import HTTPException, Request
from sqlalchemy.orm import Session
from src.supportiq.database import create_database_engine, create_session_factory

def get_db_session(request: Request) -> Generator[Session, None, None]:
    application = request.app
    engine = application.state.database_engine
    if engine is None:
        settings = application.state.settings
        if not settings.database_url:
            raise HTTPException(status_code=503, detail="database_not_configured")
        engine = create_database_engine(settings)
        application.state.database_engine = engine
    factory = application.state.session_factory
    if factory is None:
        factory = create_session_factory(engine)
        application.state.session_factory = factory
    session = factory()
    try:
        yield session
    finally:
        if session.in_transaction():
            session.rollback()
        session.close()
