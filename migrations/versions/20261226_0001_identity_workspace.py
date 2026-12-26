"""Initial global identity, sessions and tenant membership schema.

Revision ID: 20261226_0001
Revises:
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261226_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("account_status", sa.String(length=32), nullable=False, server_default="pending_activation"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "account_status IN ('active', 'disabled', 'locked', 'pending_activation')",
            name="ck_users_account_status",
        ),
    )
    op.create_table(
        "verified_identities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("identity_type", sa.String(length=16), nullable=False),
        sa.Column("normalized_value", sa.String(length=254), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("id", "user_id", name="uq_verified_identities_id_user"),
        sa.CheckConstraint("identity_type IN ('email', 'mobile')", name="ck_verified_identities_type"),
    )
    op.create_index("ix_verified_identities_user_id", "verified_identities", ["user_id"])
    op.create_index(
        "uq_verified_identity_type_value",
        "verified_identities",
        ["identity_type", "normalized_value"],
        unique=True,
        postgresql_where=sa.text("verified_at IS NOT NULL"),
    )
    op.create_table(
        "user_credentials",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("password_changed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("credential_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("must_change_password", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("credential_version > 0", name="ck_user_credentials_version_positive"),
    )
    op.create_table(
        "tenants",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("display_name", sa.String(length=160), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending_activation"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "status IN ('pending_activation', 'active', 'suspended', 'closed')",
            name="ck_tenants_status",
        ),
    )
    op.create_table(
        "memberships",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="invited"),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("tenant_id", "id", name="uq_memberships_tenant_id"),
        sa.UniqueConstraint("tenant_id", "id", "user_id", name="uq_memberships_tenant_id_user"),
        sa.UniqueConstraint("tenant_id", "user_id", name="uq_memberships_tenant_user"),
        sa.CheckConstraint(
            "status IN ('active', 'invited', 'suspended', 'removed')",
            name="ck_memberships_status",
        ),
    )
    op.create_index("ix_memberships_tenant_status", "memberships", ["tenant_id", "status"])
    op.create_index("ix_memberships_user_status", "memberships", ["user_id", "status"])
    op.create_table(
        "auth_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("token_hash", sa.LargeBinary(32), nullable=False),
        sa.Column("csrf_token_hash", sa.LargeBinary(32), nullable=True),
        sa.Column("active_tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("active_membership_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rotated_from_session_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("mfa_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("mfa_method", sa.String(length=24), nullable=True),
        sa.UniqueConstraint("token_hash", name="uq_auth_sessions_token_hash"),
        sa.UniqueConstraint("id", "user_id", name="uq_auth_sessions_id_user"),
        sa.ForeignKeyConstraint(
            ["active_tenant_id", "active_membership_id", "user_id"],
            ["memberships.tenant_id", "memberships.id", "memberships.user_id"],
            name="fk_auth_sessions_active_membership_user",
        ),
        sa.ForeignKeyConstraint(
            ["rotated_from_session_id", "user_id"],
            ["auth_sessions.id", "auth_sessions.user_id"],
            name="fk_auth_sessions_rotated_same_user",
        ),
        sa.CheckConstraint(
            "(active_tenant_id IS NULL AND active_membership_id IS NULL) OR "
            "(active_tenant_id IS NOT NULL AND active_membership_id IS NOT NULL)",
            name="ck_auth_sessions_active_context_pair",
        ),
        sa.CheckConstraint("expires_at > created_at", name="ck_auth_sessions_expiry"),
        sa.CheckConstraint(
            "(mfa_verified_at IS NULL AND mfa_method IS NULL) OR "
            "(mfa_verified_at IS NOT NULL AND mfa_method IN ('totp', 'recovery_code'))",
            name="ck_auth_sessions_mfa_pair",
        ),
    )
    op.create_index(
        "ix_auth_sessions_user_lifecycle",
        "auth_sessions",
        ["user_id", "revoked_at", "expires_at"],
    )

    op.execute("ALTER TABLE tenants ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tenants FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY tenants_selected_workspace ON tenants "
        "FOR SELECT USING (id = NULLIF(current_setting('app.tenant_id', true), '')::uuid "
        "OR id IN (SELECT tenant_id FROM memberships "
        "WHERE user_id = NULLIF(current_setting('app.user_id', true), '')::uuid "
        "AND status = 'active'))"
    )
    op.execute(
        "CREATE POLICY tenants_insert_pending ON tenants FOR INSERT "
        "WITH CHECK (status = 'pending_activation')"
    )
    op.execute(
        "CREATE POLICY tenants_update_selected ON tenants FOR UPDATE "
        "USING (id = NULLIF(current_setting('app.tenant_id', true), '')::uuid) "
        "WITH CHECK (id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)"
    )
    op.execute("ALTER TABLE memberships ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE memberships FORCE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY memberships_discovery_select ON memberships FOR SELECT "
        "USING ("
        "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid "
        "OR (NULLIF(current_setting('app.tenant_id', true), '') IS NULL "
        "AND user_id = NULLIF(current_setting('app.user_id', true), '')::uuid "
        "AND status = 'active')"
        ")"
    )
    op.execute(
        "CREATE POLICY memberships_tenant_write ON memberships FOR ALL "
        "USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid) "
        "WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)"
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS memberships_tenant_write ON memberships")
    op.execute("DROP POLICY IF EXISTS memberships_discovery_select ON memberships")
    op.execute("DROP POLICY IF EXISTS tenants_update_selected ON tenants")
    op.execute("DROP POLICY IF EXISTS tenants_insert_pending ON tenants")
    op.execute("DROP POLICY IF EXISTS tenants_selected_workspace ON tenants")
    op.drop_table("auth_sessions")
    op.drop_index("ix_memberships_user_status", table_name="memberships")
    op.drop_index("ix_memberships_tenant_status", table_name="memberships")
    op.drop_table("memberships")
    op.drop_table("tenants")
    op.drop_index("ix_verified_identities_user_id", table_name="verified_identities")
    op.drop_index("uq_verified_identity_type_value", table_name="verified_identities")
    op.drop_table("verified_identities")
    op.drop_table("user_credentials")
    op.drop_table("users")
