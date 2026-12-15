from sqlalchemy import (
    String,
    Boolean,
    Integer,
    ForeignKey,
    ForeignKeyConstraint,
    UniqueConstraint,
    CheckConstraint
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[str] = mapped_column(
        String(20),
        primary_key=True
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    google_sub: Mapped[str | None] = mapped_column(
        String(255),
        unique=True,
        nullable=True
    )

    platform_role: Mapped[str | None] = mapped_column(
        ForeignKey("roles.id"),
        nullable=True
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True
    )

    __table_args__ = (
        CheckConstraint(
            "platform_role IS NULL OR platform_role = 'admin'",
            name="ck_platform_role"
        ),
        CheckConstraint(
            "email = lower(email)",
            name="ck_email_lowercase"
        ),
    )


class Organisation(Base):
    __tablename__ = "organisations"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    organisation_id: Mapped[int] = mapped_column(
        ForeignKey("organisations.id"),
        nullable=False
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "organisation_id", "name"
        ),
        UniqueConstraint(
            "id", "organisation_id"
        ),
    )


class OrganisationMembership(Base):
    __tablename__ = "organisation_memberships"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        primary_key=True
    )

    organisation_id: Mapped[int] = mapped_column(
        ForeignKey("organisations.id"),
        primary_key=True
    )


class TeamMembership(Base):
    __tablename__ = "team_memberships"

    user_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    team_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    organisation_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    role_id: Mapped[str] = mapped_column(
        ForeignKey("roles.id"),
        nullable=False
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id", "organisation_id"],
            [
                "organisation_memberships.user_id",
                "organisation_memberships.organisation_id"
            ]
        ),
        ForeignKeyConstraint(
            ["team_id", "organisation_id"],
            [
                "teams.id",
                "teams.organisation_id"
            ]
        ),
        CheckConstraint(
            "role_id IN ('manager', 'member')",
            name="ck_team_role"
        ),
    )