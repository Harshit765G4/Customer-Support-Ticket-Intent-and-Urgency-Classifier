"""Schema metadata regression tests for SupportIQ foundation models."""
from __future__ import annotations

from src.supportiq.models import AccountProof, AuthRateLimit, AuthSession, Membership, UserCredential, VerifiedIdentity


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


def test_membership_role_preset_is_fixed_and_checked():
    constraints = {constraint.name for constraint in Membership.__table__.constraints}
    assert "ck_memberships_role_code" in constraints
    assert "uq_memberships_id_user" in constraints
    assert "role_code" in Membership.__table__.columns


def test_account_proofs_and_rate_limits_store_only_digests():
    proof_columns = set(AccountProof.__table__.columns.keys())
    assert "token_hash" in proof_columns
    assert "token" not in proof_columns
    assert "csrf_token" not in proof_columns

    limit_columns = set(AuthRateLimit.__table__.columns.keys())
    assert "key_hash" in limit_columns
    assert "email" not in limit_columns
    assert "source_ip" not in limit_columns
