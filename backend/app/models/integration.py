from datetime import datetime

from sqlalchemy import (
    String, Integer, Boolean, Text, JSON,
    ForeignKey, UniqueConstraint, CheckConstraint,
    DateTime, func
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Integration(Base):
    __tablename__ = "integrations"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    organisation_id: Mapped[int] = mapped_column(
        ForeignKey("organisations.id"),
        index=True
    )

    provider: Mapped[str] = mapped_column(String(20))

    external_key: Mapped[str] = mapped_column(String(255))

    configuration: Mapped[dict] = mapped_column(JSON)

    encrypted_token: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True
    )

    status: Mapped[str] = mapped_column(
        String(30), default="connected"
    )

    created_by: Mapped[int] = mapped_column(
        ForeignKey("users.id")
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    last_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    webhook_secret_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)

    webhook_secret_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)

    sync_cursor: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "organisation_id",
            "provider",
            "external_key",
            name="uq_org_provider_external_key"
        ),

        UniqueConstraint(
            "id",
            "organisation_id",
            name="uq_integration_org"
        ),

        CheckConstraint(
            "provider IN ('jira', 'github', 'calendar', 'slack', 'teams')",
            name="ck_integration_provider"
        ),
    )

