"""Add admin audit history and integration webhook secret storage."""

from alembic import op
import sqlalchemy as sa

revision = "a9e4b8c21d03"
down_revision = "4d7c0f12a890"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint("ck_integration_provider", "integrations", type_="check")
    op.create_check_constraint("ck_integration_provider", "integrations", "provider IN ('jira', 'github', 'calendar', 'slack', 'teams')")
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("organisation_id", sa.Integer(), sa.ForeignKey("organisations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("entity_type", sa.String(80), nullable=False),
        sa.Column("entity_id", sa.String(255), nullable=True),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_audit_org_created", "audit_logs", ["organisation_id", "created_at"])
    op.add_column("integrations", sa.Column("webhook_secret_hash", sa.String(64), nullable=True))
    op.add_column("integrations", sa.Column("webhook_secret_encrypted", sa.Text(), nullable=True))
    op.add_column("integrations", sa.Column("sync_cursor", sa.JSON(), nullable=True))
    op.add_column("sync_runs", sa.Column("mode", sa.String(20), server_default="full", nullable=False))


def downgrade():
    op.drop_column("integrations", "webhook_secret_hash")
    op.drop_column("integrations", "webhook_secret_encrypted")
    op.drop_column("integrations", "sync_cursor")
    op.drop_column("sync_runs", "mode")
    op.drop_constraint("ck_integration_provider", "integrations", type_="check")
    op.create_check_constraint("ck_integration_provider", "integrations", "provider IN ('jira', 'github', 'calendar')")
    op.drop_index("ix_audit_org_created", table_name="audit_logs")
    op.drop_table("audit_logs")
