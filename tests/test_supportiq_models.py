"""Schema metadata regression tests for SupportIQ foundation models."""
from __future__ import annotations

from src.supportiq.models import AuthSession, Membership, UserCredential, VerifiedIdentity


def test_auth_session_has_same_user_membership_and_rotation_constraints():
    constraints = {constraint.name for constraint in AuthSession.__table__.constraints}
    assert "fk_auth_sessions_active_membership_user" in constraints
    assert "fk_auth_sessions_rotated_same_user" in constraints
    assert "ck_auth_sessions_active_context_pair" in constraints
    assert "ck_auth_sessions_mfa_pair" in constraints


def test_membership_has_tenant_aware_candidate_keys():
    constraints = {constraint.name for constraint in Membership.__table__.constraints}
    assert "uq_memberships_tenant_id" in constraints
    assert "uq_memberships_tenant_id_user" in constraints
    assert "uq_memberships_tenant_user" in constraints


def test_security_tables_use_hashes_and_no_plaintext_tokens():
    session_columns = set(AuthSession.__table__.columns.keys())
    assert "token_hash" in session_columns
    assert "csrf_token_hash" in session_columns
    assert "session_token" not in session_columns
    assert "csrf_token" not in session_columns
    assert "password_hash" in UserCredential.__table__.columns
    assert "normalized_value" in VerifiedIdentity.__table__.columns
