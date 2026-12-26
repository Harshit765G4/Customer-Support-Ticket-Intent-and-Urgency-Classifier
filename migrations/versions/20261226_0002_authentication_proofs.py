"""Add membership role preset, account proofs and login rate limits.

Revision ID: 20261226_0002
Revises: 20261226_0001
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261226_0002"
down_revision = "20261226_0001"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.add_column(
        "memberships",
        sa.Column("role_code", sa.String(length=24), nullable=False, server_default="viewer"),
    )
    op.create_check_constraint(
        "ck_memberships_role_code", "memberships",
        "role_code IN ('owner', 'admin', 'supervisor', 'agent', 'viewer')",
    )
    op.create_unique_constraint("uq_memberships_id_user", "memberships", ["id", "user_id"])
    op.create_table(
        "auth_proofs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("membership_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("purpose", sa.String(length=24), nullable=False),
        sa.Column("token_hash", sa.LargeBinary(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("token_hash", name="uq_auth_proofs_token_hash"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "membership_id", "user_id"],
            ["memberships.tenant_id", "memberships.id", "memberships.user_id"],
            name="fk_auth_proofs_membership_user_tenant",
        ),
        sa.CheckConstraint("purpose IN ('setup', 'password_reset')", name="ck_auth_proofs_purpose"),
        sa.CheckConstraint("expires_at > created_at", name="ck_auth_proofs_expiry"),
        sa.CheckConstraint(
            "(purpose = 'setup' AND tenant_id IS NOT NULL AND membership_id IS NOT NULL) OR "
            "(purpose = 'password_reset' AND tenant_id IS NULL AND membership_id IS NULL)",
            name="ck_auth_proofs_scope",
        ),
    )
    op.create_index(
        "ix_auth_proofs_user_purpose", "auth_proofs",
        ["user_id", "purpose", "consumed_at", "expires_at"],
    )
    op.create_table(
        "auth_rate_limits",
        sa.Column("key_hash", sa.LargeBinary(length=32), primary_key=True, nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("attempt_count >= 0", name="ck_auth_rate_limits_attempt_count"),
    )

def downgrade() -> None:
    op.drop_table("auth_rate_limits")
    op.drop_index("ix_auth_proofs_user_purpose", table_name="auth_proofs")
    op.drop_table("auth_proofs")
    op.drop_constraint("uq_memberships_id_user", "memberships", type_="unique")
    op.drop_constraint("ck_memberships_role_code", "memberships", type_="check")
    op.drop_column("memberships", "role_code")
