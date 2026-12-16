from datetime import datetime

from sqlalchemy import (
    Integer, String, Text, Float,
    DateTime, ForeignKey, Index,
    func, text
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class SyncRun(Base):

    __tablename__ = "sync_runs"

    id: Mapped[int] = mapped_column(primary_key=True)

    integration_id: Mapped[int] = mapped_column(
        ForeignKey("integrations.id"),
        index=True
    )

    status: Mapped[str] = mapped_column(
        String(20), default="queued"
    )

    mode: Mapped[str] = mapped_column(String(20), default="full", server_default="full")

    raw_count: Mapped[int | None] = mapped_column(Integer)

    processed_count: Mapped[int | None] = mapped_column(Integer)

    duration_seconds: Mapped[float | None] = mapped_column(Float)

    error: Mapped[str | None] = mapped_column(Text)

    queued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    __table_args__ = (
        Index(
            "uq_active_sync",
            "integration_id",
            unique=True,
            postgresql_where=text(
                "status IN ('queued', 'running')"
            ),
            sqlite_where=text(
                "status IN ('queued', 'running')"
            )
        ),
        Index("ix_sync_status_id", "status", "id"),
    )
