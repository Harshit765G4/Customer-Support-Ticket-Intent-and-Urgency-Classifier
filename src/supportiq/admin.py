"""Approval-gated operator CLI for workspace onboarding and password resets.

This CLI uses the migration/schema-owner connection and is not exposed as an API.
Only authorized platform operations personnel may issue setup/reset proofs.
"""
from __future__ import annotations

import argparse
import hashlib
from datetime import timedelta

from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from src.supportiq.config import Settings
from src.supportiq.models import AccountProof, Membership, Tenant, User, VerifiedIdentity, utc_now
from src.supportiq.security import new_opaque_token, normalize_email, token_digest


def _operator_engine():
    settings = Settings()
    database_url = settings.migration_database_url
    if not database_url:
        raise SystemExit("SUPPORTIQ_MIGRATION_DATABASE_URL is required for operator provisioning")
    if not make_url(database_url).drivername.startswith("postgresql"):
        raise SystemExit("operator provisioning requires PostgreSQL")
    return create_engine(database_url, pool_pre_ping=True, hide_parameters=True)


def provision_workspace_owner(email: str, workspace_name: str) -> str:
    normalized = normalize_email(email)
    display_name = workspace_name.strip()
    if not 1 <= len(display_name) <= 160:
        raise SystemExit("workspace name must contain 1–160 characters")

    token = new_opaque_token()
    now = utc_now()
    engine = _operator_engine()
    try:
        with Session(engine) as db, db.begin():
            # Serialize competing initial-owner provisioning requests for the
            # same normalized global identity, including unverified identities.
            lock_id = int.from_bytes(
                hashlib.sha256(f"workspace-owner:{normalized}".encode("utf-8")).digest()[:8],
                byteorder="big",
                signed=True,
            )
            db.execute(text("SELECT pg_advisory_xact_lock(:lock_id)"), {"lock_id": lock_id})
            exists = db.scalar(
                select(VerifiedIdentity.id).where(
                    VerifiedIdentity.identity_type == "email",
                    VerifiedIdentity.normalized_value == normalized,
                )
            )
            if exists is not None:
                raise SystemExit(
                    "an identity for this email already exists; use the approved member-invitation workflow"
                )
            user = User(account_status="pending_activation", created_at=now, updated_at=now)
            tenant = Tenant(display_name=display_name, status="pending_activation", created_at=now, updated_at=now)
            db.add_all([user, tenant])
            db.flush()
            identity = VerifiedIdentity(
                user_id=user.id,
                identity_type="email",
                normalized_value=normalized,
                verified_at=None,
                created_at=now,
            )
            membership = Membership(
                tenant_id=tenant.id,
                user_id=user.id,
                role_code="owner",
                status="invited",
                created_at=now,
                updated_at=now,
            )
            db.add_all([identity, membership])
            db.flush()
            db.add(
                AccountProof(
                    user_id=user.id,
                    tenant_id=tenant.id,
                    membership_id=membership.id,
                    purpose="setup",
                    token_hash=token_digest(token),
                    created_at=now,
                    expires_at=now + timedelta(hours=24),
                )
            )
    finally:
        engine.dispose()
    return token


def issue_password_reset(email: str) -> str:
    normalized = normalize_email(email)
    token = new_opaque_token()
    now = utc_now()
    engine = _operator_engine()
    try:
        with Session(engine) as db, db.begin():
            identity = db.scalar(
                select(VerifiedIdentity).where(
                    VerifiedIdentity.identity_type == "email",
                    VerifiedIdentity.normalized_value == normalized,
                    VerifiedIdentity.verified_at.is_not(None),
                )
            )
            if identity is None:
                raise SystemExit("no active verified identity found")
            user = db.scalar(
                select(User).where(User.id == identity.user_id).with_for_update()
            )
            if user is None or user.account_status != "active":
                raise SystemExit("no active verified identity found")
            old_proofs = db.scalars(
                select(AccountProof).where(
                    AccountProof.user_id == user.id,
                    AccountProof.purpose == "password_reset",
                    AccountProof.consumed_at.is_(None),
                )
            ).all()
            for old_proof in old_proofs:
                old_proof.consumed_at = now
            db.add(
                AccountProof(
                    user_id=user.id,
                    purpose="password_reset",
                    token_hash=token_digest(token),
                    created_at=now,
                    expires_at=now + timedelta(minutes=30),
                )
            )
    finally:
        engine.dispose()
    return token


def main() -> None:
    parser = argparse.ArgumentParser(description="SupportIQ approval-gated account operations")
    commands = parser.add_subparsers(dest="command", required=True)

    provision = commands.add_parser(
        "provision-workspace-owner",
        help="create a pending workspace and one-time initial Owner setup proof",
    )
    provision.add_argument("--email", required=True)
    provision.add_argument("--workspace-name", required=True)

    reset = commands.add_parser(
        "issue-password-reset",
        help="issue a single-use, 30-minute password-reset proof",
    )
    reset.add_argument("--email", required=True)

    args = parser.parse_args()
    if args.command == "provision-workspace-owner":
        token = provision_workspace_owner(args.email, args.workspace_name)
        print("One-time setup token (deliver to the verified contact through an approved secure channel):")
        print(token)
        print("Expires in 24 hours. The raw token is not stored in PostgreSQL.")
    elif args.command == "issue-password-reset":
        token = issue_password_reset(args.email)
        print("One-time password-reset token (deliver through an approved secure channel):")
        print(token)
        print("Expires in 30 minutes. The raw token is not stored in PostgreSQL.")


if __name__ == "__main__":
    main()
