from sqlalchemy import (
    String,
    ForeignKeyConstraint,
    UniqueConstraint,
    Index
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class TeamResourceAccess(Base):
    __tablename__ = "team_resource_access"

    id: Mapped[int] = mapped_column(primary_key=True)

    organisation_id: Mapped[int]
    team_id: Mapped[int]
    integration_id: Mapped[int]

    resource_key: Mapped[str] = mapped_column(
        String(512)
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["team_id", "organisation_id"],
            ["teams.id", "teams.organisation_id"]
        ),
        ForeignKeyConstraint(
            ["integration_id", "organisation_id"],
            ["integrations.id", "integrations.organisation_id"]
        ),
        UniqueConstraint(
            "team_id", "integration_id", "resource_key"
        ),
        Index(
            "ix_team_resource_lookup",
            "integration_id", "resource_key"
        ),
    )


class ExternalIdentity(Base):
    __tablename__ = "external_identities"

    id: Mapped[int] = mapped_column(primary_key=True)

    organisation_id: Mapped[int]
    integration_id: Mapped[int]
    user_id: Mapped[int]

    external_actor: Mapped[str] = mapped_column(
        String(255)
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["integration_id", "organisation_id"],
            ["integrations.id", "integrations.organisation_id"]
        ),
        ForeignKeyConstraint(
            ["user_id", "organisation_id"],
            [
                "organisation_memberships.user_id",
                "organisation_memberships.organisation_id"
            ]
        ),
        UniqueConstraint(
            "integration_id", "external_actor"
        ),
        Index(
            "ix_external_identity_user",
            "user_id", "integration_id"
        ),
    )