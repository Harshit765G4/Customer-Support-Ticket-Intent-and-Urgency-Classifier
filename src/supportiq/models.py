"""Initial SQLAlchemy 2.x identity and workspace persistence models."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index,
    Integer, LargeBinary, String, Text, UniqueConstraint, text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import Uuid


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Declarative metadata for SupportIQ-owned tables."""


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "account_status IN ('active', 'disabled', 'locked', 'pending_activation')",
            name="ck_users_account_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    account_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending_activation")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class VerifiedIdentity(Base):
    __tablename__ = "verified_identities"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_verified_identities_id_user"),
        CheckConstraint("identity_type IN ('email', 'mobile')", name="ck_verified_identities_type"),
        Index(
            "uq_verified_identity_type_value",
            "identity_type",
            "normalized_value",
            unique=True,
            postgresql_where=text("verified_at IS NOT NULL"),
        ),
        Index("ix_verified_identities_user_id", "user_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False)
    identity_type: Mapped[str] = mapped_column(String(16), nullable=False)
    normalized_value: Mapped[str] = mapped_column(String(254), nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class UserCredential(Base):
    __tablename__ = "user_credentials"
    __table_args__ = (
        CheckConstraint("credential_version > 0", name="ck_user_credentials_version_positive"),
    )

    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), primary_key=True)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    credential_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    must_change_password: Mapped[bool] = mapped_column(nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class Tenant(Base):
    __tablename__ = "tenants"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending_activation', 'active', 'suspended', 'closed')",
            name="ck_tenants_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending_activation")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class Membership(Base):
    __tablename__ = "memberships"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_memberships_tenant_id"),
        UniqueConstraint("tenant_id", "id", "user_id", name="uq_memberships_tenant_id_user"),
        UniqueConstraint("id", "user_id", name="uq_memberships_id_user"),
        CheckConstraint("role_code IN ('owner', 'admin', 'supervisor', 'agent', 'viewer')", name="ck_memberships_role_code"),
        UniqueConstraint("tenant_id", "user_id", name="uq_memberships_tenant_user"),
        CheckConstraint(
            "status IN ('active', 'invited', 'suspended', 'removed')",
            name="ck_memberships_status",
        ),
        Index("ix_memberships_tenant_status", "tenant_id", "status"),
        Index("ix_memberships_user_status", "user_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="invited")
    role_code: Mapped[str] = mapped_column(String(24), nullable=False, default="viewer", server_default=text("'viewer'"))
    joined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_auth_sessions_token_hash"),
        UniqueConstraint("id", "user_id", name="uq_auth_sessions_id_user"),
        ForeignKeyConstraint(
            ["active_tenant_id", "active_membership_id", "user_id"],
            ["memberships.tenant_id", "memberships.id", "memberships.user_id"],
            name="fk_auth_sessions_active_membership_user",
        ),
        ForeignKeyConstraint(
            ["rotated_from_session_id", "user_id"],
            ["auth_sessions.id", "auth_sessions.user_id"],
            name="fk_auth_sessions_rotated_same_user",
        ),
        CheckConstraint(
            "(active_tenant_id IS NULL AND active_membership_id IS NULL) OR "
            "(active_tenant_id IS NOT NULL AND active_membership_id IS NOT NULL)",
            name="ck_auth_sessions_active_context_pair",
        ),
        CheckConstraint("expires_at > created_at", name="ck_auth_sessions_expiry"),
        CheckConstraint(
            "(mfa_verified_at IS NULL AND mfa_method IS NULL) OR "
            "(mfa_verified_at IS NOT NULL AND mfa_method IN ('totp', 'recovery_code'))",
            name="ck_auth_sessions_mfa_pair",
        ),
        Index("ix_auth_sessions_user_lifecycle", "user_id", "revoked_at", "expires_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False)
    token_hash: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    csrf_token_hash: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    active_tenant_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    active_membership_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rotated_from_session_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    mfa_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    mfa_method: Mapped[str | None] = mapped_column(String(24))


class AccountProof(Base):
    """Single-use, hash-only setup and password-reset proof."""

    __tablename__ = "auth_proofs"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_auth_proofs_token_hash"),
        ForeignKeyConstraint(
            ["tenant_id", "membership_id", "user_id"],
            ["memberships.tenant_id", "memberships.id", "memberships.user_id"],
            name="fk_auth_proofs_membership_user_tenant",
        ),
        CheckConstraint("purpose IN ('setup', 'password_reset')", name="ck_auth_proofs_purpose"),
        CheckConstraint("expires_at > created_at", name="ck_auth_proofs_expiry"),
        CheckConstraint(
            "(purpose = 'setup' AND tenant_id IS NOT NULL AND membership_id IS NOT NULL) OR "
            "(purpose = 'password_reset' AND tenant_id IS NULL AND membership_id IS NULL)",
            name="ck_auth_proofs_scope",
        ),
        Index("ix_auth_proofs_user_purpose", "user_id", "purpose", "consumed_at", "expires_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False)
    tenant_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    membership_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    purpose: Mapped[str] = mapped_column(String(24), nullable=False)
    token_hash: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuthRateLimit(Base):
    """HMAC-keyed login failure counters; raw identifiers and IP addresses are not stored."""

    __tablename__ = "auth_rate_limits"
    __table_args__ = (
        CheckConstraint("attempt_count >= 0", name="ck_auth_rate_limits_attempt_count"),
    )

    key_hash: Mapped[bytes] = mapped_column(LargeBinary(32), primary_key=True)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    window_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
