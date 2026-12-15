from datetime import datetime

from sqlalchemy import (
    Integer, String, Text, JSON, DateTime,
    ForeignKey, UniqueConstraint, Index, func
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


json_type = JSON().with_variant(JSONB, "postgresql")


class RawProviderData(Base):
    __tablename__ = "raw_provider_data"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    integration_id: Mapped[int] = mapped_column(
        ForeignKey("integrations.id"), index=True
    )

    kind: Mapped[str] = mapped_column(String(30))

    resource_key: Mapped[str] = mapped_column(String(512))

    external_id: Mapped[str] = mapped_column(String(512))

    payload: Mapped[dict] = mapped_column(json_type)

    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    __table_args__ = (
        UniqueConstraint(
            "integration_id", "kind",
            "resource_key", "external_id",
            name="uq_raw_provider_record"
        ),
    )


class ProviderRecord(Base):
    __tablename__ = "provider_records"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    integration_id: Mapped[int] = mapped_column(
        ForeignKey("integrations.id"), index=True
    )

    kind: Mapped[str] = mapped_column(String(30))

    resource_key: Mapped[str] = mapped_column(String(512))

    external_id: Mapped[str] = mapped_column(String(512))

    title: Mapped[str] = mapped_column(Text)

    status: Mapped[str | None] = mapped_column(String(100))

    actor: Mapped[str | None] = mapped_column(String(255))

    external_url: Mapped[str | None] = mapped_column(Text)

    occurred_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    details: Mapped[dict] = mapped_column(json_type)

    __table_args__ = (
        UniqueConstraint(
            "integration_id", "kind",
            "resource_key", "external_id",
            name="uq_processed_provider_record"
        ),
        Index(
            "ix_provider_resource_kind",
            "integration_id", "resource_key", "kind"
        ),
    )