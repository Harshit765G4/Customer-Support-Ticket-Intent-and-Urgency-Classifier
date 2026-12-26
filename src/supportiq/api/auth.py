"""Global authentication, browser-session and workspace-context routes.

Workspace provisioning is approval-gated through the operator CLI. There is no
public self-signup or tenant-creation route.
"""
from __future__ import annotations

import hashlib
import hmac
from datetime import datetime, timedelta
from functools import lru_cache
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import case, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.supportiq.api.dependencies import get_db_session
from src.supportiq.database import set_transaction_security_context
from src.supportiq.models import (
    AccountProof,
    AuthRateLimit,
    AuthSession,
    Membership,
    Tenant,
    User,
    UserCredential,
    VerifiedIdentity,
    utc_now,
)
from src.supportiq.security import (
    constant_time_digest_match,
    hash_password,
    new_opaque_token,
    normalize_email,
    password_hash_needs_rehash,
    password_is_blocklisted,
    token_digest,
    verify_password,
)

router = APIRouter(prefix="/api/v1", tags=["authentication"])
SESSION_COOKIE_NAME = "__Host-supportiq_session"
DEVELOPMENT_COOKIE_NAME = "supportiq_session"
RATE_WINDOW_SECONDS = 15 * 60
RATE_LOCK_SECONDS = 15 * 60
IDENTIFIER_FAILURE_LIMIT = 5
SOURCE_FAILURE_LIMIT = 30


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ActivateRequest(StrictModel):
    token: str = Field(min_length=40, max_length=128)
    password: str = Field(min_length=12, max_length=128)


class LoginRequest(StrictModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class PasswordResetRequest(StrictModel):
    token: str = Field(min_length=40, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class WorkspaceSelectionRequest(StrictModel):
    membership_id: UUID


class SessionIssued(StrictModel):
    user_id: UUID
    csrf_token: str
    expires_at: datetime
    must_change_password: bool = False


class CurrentUserResponse(StrictModel):
    user_id: UUID
    email: str
    active_tenant_id: UUID | None
    active_membership_id: UUID | None


class WorkspaceItem(StrictModel):
    membership_id: UUID
    tenant_id: UUID
    display_name: str
    role_code: str


class WorkspaceListResponse(StrictModel):
    workspaces: list[WorkspaceItem]


class StatusResponse(StrictModel):
    status: str


def _hash_new_password(password: str) -> str:
    if password_is_blocklisted(password):
        raise HTTPException(status_code=422, detail="password_policy_failed")
    try:
        return hash_password(password)
    except ValueError:
        raise HTTPException(status_code=422, detail="password_policy_failed") from None


def _cookie_name(settings) -> str:
    # The __Host- prefix requires Secure. Local HTTP uses a distinct cookie;
    # production configuration always uses the approved __Host- cookie.
    return SESSION_COOKIE_NAME if settings.cookie_secure else DEVELOPMENT_COOKIE_NAME


def _set_session_cookie(response: Response, settings, token: str, expires_at: datetime) -> None:
    max_age = max(0, int((expires_at - utc_now()).total_seconds()))
    response.set_cookie(
        key=_cookie_name(settings),
        value=token,
        max_age=max_age,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


def _clear_session_cookie(response: Response, settings) -> None:
    response.delete_cookie(
        key=_cookie_name(settings),
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )


def _issue_session(
    db: Session,
    response: Response,
    settings,
    *,
    user_id: UUID,
    active_tenant_id: UUID | None = None,
    active_membership_id: UUID | None = None,
    rotated_from_session_id: UUID | None = None,
    mfa_verified_at: datetime | None = None,
    mfa_method: str | None = None,
    must_change_password: bool = False,
) -> SessionIssued:
    now = utc_now()
    token = new_opaque_token()
    csrf_token = new_opaque_token()
    expires_at = now + timedelta(seconds=settings.session_absolute_timeout_seconds)
    db.add(
        AuthSession(
            user_id=user_id,
            token_hash=token_digest(token),
            csrf_token_hash=token_digest(csrf_token),
            active_tenant_id=active_tenant_id,
            active_membership_id=active_membership_id,
            created_at=now,
            last_seen_at=now,
            expires_at=expires_at,
            rotated_from_session_id=rotated_from_session_id,
            mfa_verified_at=mfa_verified_at,
            mfa_method=mfa_method,
        )
    )
    db.commit()
    _set_session_cookie(response, settings, token, expires_at)
    return SessionIssued(
        user_id=user_id,
        csrf_token=csrf_token,
        expires_at=expires_at,
        must_change_password=must_change_password,
    )



def _revoke_existing_cookie_session(
    db: Session,
    request: Request,
    settings,
    *,
    new_user_id: UUID,
) -> UUID | None:
    """Revoke the browser's prior session before issuing a new authenticated one."""
    raw_token = request.cookies.get(_cookie_name(settings))
    if not raw_token or len(raw_token) > 128:
        return None
    previous = db.scalar(
        select(AuthSession)
        .where(AuthSession.token_hash == token_digest(raw_token))
        .with_for_update()
    )
    if previous is None or previous.revoked_at is not None:
        return None
    same_user = previous.user_id == new_user_id
    previous_id = previous.id if same_user else None
    previous.revoked_at = utc_now()
    db.commit()
    return previous_id


def get_current_session(
    request: Request,
    db: Session = Depends(get_db_session),
) -> AuthSession:
    settings = request.app.state.settings
    raw_token = request.cookies.get(_cookie_name(settings))
    if not raw_token or len(raw_token) > 128:
        raise HTTPException(status_code=401, detail="authentication_required")

    now = utc_now()
    auth_session = db.scalar(
        select(AuthSession)
        .where(AuthSession.token_hash == token_digest(raw_token))
        .with_for_update()
    )
    if auth_session is None or auth_session.revoked_at is not None:
        raise HTTPException(status_code=401, detail="authentication_required")

    idle_expired = (
        now - auth_session.last_seen_at
    ).total_seconds() > settings.session_idle_timeout_seconds
    if auth_session.expires_at <= now or idle_expired:
        auth_session.revoked_at = now
        db.commit()
        raise HTTPException(status_code=401, detail="session_expired")

    user = db.get(User, auth_session.user_id)
    if user is None or user.account_status != "active":
        auth_session.revoked_at = now
        db.commit()
        raise HTTPException(status_code=401, detail="authentication_required")

    auth_session.last_seen_at = now
    db.commit()
    return auth_session


def _require_csrf(auth_session: AuthSession, supplied: str | None) -> None:
    if (
        not supplied
        or auth_session.csrf_token_hash is None
        or not constant_time_digest_match(auth_session.csrf_token_hash, supplied)
    ):
        raise HTTPException(status_code=403, detail="csrf_validation_failed")


def _rate_limit_digest(settings, scope: str, value: str) -> bytes:
    pepper = settings.rate_limit_pepper or "supportiq-local-only-rate-limit-pepper-change-before-deployment"
    return hmac.new(
        pepper.encode("utf-8"),
        f"{scope}:{value}".encode("utf-8"),
        hashlib.sha256,
    ).digest()


def _is_rate_limited(db: Session, key_digests: list[bytes]) -> bool:
    now = utc_now()
    rows = db.scalars(
        select(AuthRateLimit).where(AuthRateLimit.key_hash.in_(key_digests))
    ).all()
    return any(row.locked_until is not None and row.locked_until > now for row in rows)


def _record_login_failure(db: Session, key_digest: bytes, threshold: int) -> None:
    now = utc_now()
    window_expired = AuthRateLimit.window_started_at <= now - timedelta(seconds=RATE_WINDOW_SECONDS)
    count_after = case(
        (window_expired, 1),
        else_=AuthRateLimit.attempt_count + 1,
    )
    blocked_after = case(
        (count_after >= threshold, now + timedelta(seconds=RATE_LOCK_SECONDS)),
        else_=AuthRateLimit.locked_until,
    )
    statement = pg_insert(AuthRateLimit).values(
        key_hash=key_digest,
        attempt_count=1,
        window_started_at=now,
        locked_until=(now + timedelta(seconds=RATE_LOCK_SECONDS) if threshold <= 1 else None),
        updated_at=now,
    )
    statement = statement.on_conflict_do_update(
        index_elements=[AuthRateLimit.key_hash],
        set_={
            "window_started_at": case(
                (window_expired, now),
                else_=AuthRateLimit.window_started_at,
            ),
            "attempt_count": count_after,
            "locked_until": blocked_after,
            "updated_at": now,
        },
    )
    db.execute(statement)


@lru_cache(maxsize=1)
def _dummy_password_hash() -> str:
    # Equalize the expensive password verification path for unknown identities.
    return hash_password("SupportIQ-NonAccount-Dummy-Password-9347")


@router.post("/auth/activate", response_model=SessionIssued)
def activate_account(
    payload: ActivateRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db_session),
) -> SessionIssued:
    now = utc_now()
    proof = db.scalar(
        select(AccountProof)
        .where(
            AccountProof.token_hash == token_digest(payload.token),
            AccountProof.purpose == "setup",
        )
        .with_for_update()
    )
    if (
        proof is None
        or proof.consumed_at is not None
        or proof.expires_at <= now
        or proof.tenant_id is None
        or proof.membership_id is None
    ):
        raise HTTPException(status_code=400, detail="setup_link_invalid")

    user = db.get(User, proof.user_id)
    if user is None or user.account_status != "pending_activation":
        raise HTTPException(status_code=400, detail="setup_link_invalid")

    set_transaction_security_context(
        db,
        user_id=proof.user_id,
        tenant_id=proof.tenant_id,
    )
    membership = db.scalar(
        select(Membership).where(
            Membership.id == proof.membership_id,
            Membership.tenant_id == proof.tenant_id,
            Membership.user_id == proof.user_id,
            Membership.status == "invited",
        )
    )
    tenant = db.get(Tenant, proof.tenant_id)
    identity = db.scalar(
        select(VerifiedIdentity).where(
            VerifiedIdentity.user_id == proof.user_id,
            VerifiedIdentity.identity_type == "email",
        )
    )
    existing_credential = db.get(UserCredential, proof.user_id)
    if (
        membership is None
        or tenant is None
        or tenant.status not in ("pending_activation", "active")
        or identity is None
        or identity.verified_at is not None
        or existing_credential is not None
    ):
        raise HTTPException(status_code=400, detail="setup_link_invalid")

    user.account_status = "active"
    user.updated_at = now
    identity.verified_at = now
    membership.status = "active"
    membership.joined_at = now
    membership.updated_at = now
    tenant.status = "active"
    tenant.updated_at = now
    proof.consumed_at = now
    db.add(
        UserCredential(
            user_id=user.id,
            password_hash=_hash_new_password(payload.password),
            password_changed_at=now,
            credential_version=1,
            must_change_password=False,
            updated_at=now,
        )
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="setup_link_invalid") from None

    # Privileged Owner/Admin memberships remain global-only until MFA is verified.
    previous_session_id = _revoke_existing_cookie_session(
        db,
        request,
        request.app.state.settings,
        new_user_id=user.id,
    )
    return _issue_session(
        db,
        response,
        request.app.state.settings,
        user_id=user.id,
        rotated_from_session_id=previous_session_id,
    )


@router.post("/auth/login", response_model=SessionIssued)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db_session),
) -> SessionIssued:
    settings = request.app.state.settings
    try:
        normalized = normalize_email(payload.email)
    except (TypeError, ValueError):
        normalized = payload.email.strip().casefold()

    source = request.client.host if request.client else "unknown"
    identifier_key = _rate_limit_digest(settings, "identifier", normalized)
    source_key = _rate_limit_digest(settings, "source", source)
    if _is_rate_limited(db, [identifier_key, source_key]):
        db.rollback()
        raise HTTPException(status_code=429, detail="login_temporarily_unavailable")

    identity = None
    if "@" in normalized:
        identity = db.scalar(
            select(VerifiedIdentity).where(
                VerifiedIdentity.identity_type == "email",
                VerifiedIdentity.normalized_value == normalized,
                VerifiedIdentity.verified_at.is_not(None),
            )
        )
    user = db.get(User, identity.user_id) if identity is not None else None
    credential = db.get(UserCredential, user.id) if user is not None else None
    eligible = user is not None and user.account_status == "active" and credential is not None
    stored_hash = credential.password_hash if credential is not None else _dummy_password_hash()
    password_ok = verify_password(stored_hash, payload.password)
    if not eligible or not password_ok:
        _record_login_failure(db, identifier_key, IDENTIFIER_FAILURE_LIMIT)
        _record_login_failure(db, source_key, SOURCE_FAILURE_LIMIT)
        db.commit()
        raise HTTPException(status_code=401, detail="invalid_credentials")

    if password_hash_needs_rehash(credential.password_hash):
        try:
            credential.password_hash = hash_password(payload.password)
            credential.updated_at = utc_now()
        except ValueError:
            # Preserve access for an existing account whose password is now on
            # the local denylist; a separate reset must replace it.
            credential.must_change_password = True
            credential.updated_at = utc_now()
    db.execute(
        update(AuthRateLimit)
        .where(AuthRateLimit.key_hash == identifier_key)
        .values(
            attempt_count=0,
            locked_until=None,
            window_started_at=utc_now(),
            updated_at=utc_now(),
        )
    )
    db.commit()
    previous_session_id = _revoke_existing_cookie_session(
        db,
        request,
        settings,
        new_user_id=user.id,
    )
    return _issue_session(
        db,
        response,
        settings,
        user_id=user.id,
        rotated_from_session_id=previous_session_id,
        must_change_password=credential.must_change_password,
    )


@router.post("/auth/password/reset", response_model=StatusResponse)
def reset_password(
    payload: PasswordResetRequest,
    db: Session = Depends(get_db_session),
) -> StatusResponse:
    now = utc_now()
    proof = db.scalar(
        select(AccountProof)
        .where(
            AccountProof.token_hash == token_digest(payload.token),
            AccountProof.purpose == "password_reset",
        )
        .with_for_update()
    )
    if (
        proof is None
        or proof.consumed_at is not None
        or proof.expires_at <= now
        or proof.tenant_id is not None
        or proof.membership_id is not None
    ):
        raise HTTPException(status_code=400, detail="password_reset_link_invalid")

    credential = db.get(UserCredential, proof.user_id)
    user = db.get(User, proof.user_id)
    if credential is None or user is None or user.account_status != "active":
        raise HTTPException(status_code=400, detail="password_reset_link_invalid")

    credential.password_hash = _hash_new_password(payload.new_password)
    credential.password_changed_at = now
    credential.credential_version += 1
    credential.must_change_password = False
    credential.updated_at = now
    proof.consumed_at = now
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == proof.user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.commit()
    return StatusResponse(status="password_reset")


@router.get("/auth/csrf")
def bootstrap_csrf(
    auth_session: AuthSession = Depends(get_current_session),
    db: Session = Depends(get_db_session),
) -> dict[str, str]:
    token = new_opaque_token()
    auth_session.csrf_token_hash = token_digest(token)
    db.commit()
    return {"csrf_token": token}


@router.get("/auth/me", response_model=CurrentUserResponse)
def current_user(
    auth_session: AuthSession = Depends(get_current_session),
    db: Session = Depends(get_db_session),
) -> CurrentUserResponse:
    identity = db.scalar(
        select(VerifiedIdentity).where(
            VerifiedIdentity.user_id == auth_session.user_id,
            VerifiedIdentity.identity_type == "email",
            VerifiedIdentity.verified_at.is_not(None),
        )
    )
    if identity is None:
        raise HTTPException(status_code=401, detail="authentication_required")
    return CurrentUserResponse(
        user_id=auth_session.user_id,
        email=identity.normalized_value,
        active_tenant_id=auth_session.active_tenant_id,
        active_membership_id=auth_session.active_membership_id,
    )


@router.get("/auth/workspaces", response_model=WorkspaceListResponse)
def list_workspaces(
    auth_session: AuthSession = Depends(get_current_session),
    db: Session = Depends(get_db_session),
) -> WorkspaceListResponse:
    with db.begin():
        set_transaction_security_context(db, user_id=auth_session.user_id, tenant_id=None)
        rows = db.execute(
            select(
                Membership.id,
                Membership.tenant_id,
                Tenant.display_name,
                Membership.role_code,
            )
            .join(Tenant, Tenant.id == Membership.tenant_id)
            .where(
                Membership.user_id == auth_session.user_id,
                Membership.status == "active",
                Tenant.status == "active",
            )
            .order_by(Tenant.display_name, Membership.id)
        ).all()
    return WorkspaceListResponse(
        workspaces=[
            WorkspaceItem(
                membership_id=row.id,
                tenant_id=row.tenant_id,
                display_name=row.display_name,
                role_code=row.role_code,
            )
            for row in rows
        ]
    )


@router.post("/workspaces/select", response_model=WorkspaceItem)
def select_workspace(
    payload: WorkspaceSelectionRequest,
    auth_session: AuthSession = Depends(get_current_session),
    db: Session = Depends(get_db_session),
    csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
) -> WorkspaceItem:
    _require_csrf(auth_session, csrf_token)
    with db.begin():
        set_transaction_security_context(db, user_id=auth_session.user_id, tenant_id=None)
        row = db.execute(
            select(
                Membership.id,
                Membership.tenant_id,
                Tenant.display_name,
                Membership.role_code,
            )
            .join(Tenant, Tenant.id == Membership.tenant_id)
            .where(
                Membership.id == payload.membership_id,
                Membership.user_id == auth_session.user_id,
                Membership.status == "active",
                Tenant.status == "active",
            )
        ).one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="workspace_membership_not_found")
        if row.role_code in ("owner", "admin") and auth_session.mfa_verified_at is None:
            raise HTTPException(status_code=403, detail="mfa_verification_required")
        auth_session.active_tenant_id = row.tenant_id
        auth_session.active_membership_id = row.id
    return WorkspaceItem(
        membership_id=row.id,
        tenant_id=row.tenant_id,
        display_name=row.display_name,
        role_code=row.role_code,
    )


@router.post("/auth/session/rotate", response_model=SessionIssued)
def rotate_session(
    request: Request,
    response: Response,
    auth_session: AuthSession = Depends(get_current_session),
    db: Session = Depends(get_db_session),
    csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
) -> SessionIssued:
    _require_csrf(auth_session, csrf_token)
    old_id = auth_session.id
    user_id = auth_session.user_id
    active_tenant_id = auth_session.active_tenant_id
    active_membership_id = auth_session.active_membership_id
    mfa_verified_at = auth_session.mfa_verified_at
    mfa_method = auth_session.mfa_method
    auth_session.revoked_at = utc_now()
    db.commit()
    return _issue_session(
        db,
        response,
        request.app.state.settings,
        user_id=user_id,
        active_tenant_id=active_tenant_id,
        active_membership_id=active_membership_id,
        rotated_from_session_id=old_id,
        mfa_verified_at=mfa_verified_at,
        mfa_method=mfa_method,
    )


@router.post("/auth/logout", response_model=StatusResponse)
def logout(
    response: Response,
    request: Request,
    auth_session: AuthSession = Depends(get_current_session),
    db: Session = Depends(get_db_session),
    csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
) -> StatusResponse:
    _require_csrf(auth_session, csrf_token)
    auth_session.revoked_at = utc_now()
    db.commit()
    _clear_session_cookie(response, request.app.state.settings)
    return StatusResponse(status="logged_out")
