"""Allow independent provider connections per organisation."""

from alembic import op

revision = "4d7c0f12a890"
down_revision = "26d51b97f32e"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint("uq_provider_external_key", "integrations", type_="unique")
    op.create_unique_constraint(
        "uq_org_provider_external_key", "integrations",
        ["organisation_id", "provider", "external_key"]
    )


def downgrade():
    # A rollback is deliberately rejected by PostgreSQL if sites have since
    # been connected to multiple organisations. No tenant data is discarded.
    op.create_unique_constraint(
        "uq_provider_external_key", "integrations", ["provider", "external_key"]
    )
    op.drop_constraint("uq_org_provider_external_key", "integrations", type_="unique")
