from datetime import datetime, timedelta, timezone

from sqlalchemy import select, exists, or_
from sqlalchemy.exc import IntegrityError

from app.models import Integration, SyncRun


def enqueue_due_jobs(db, interval_minutes=30):

    now = datetime.now(timezone.utc)

    cutoff = now - timedelta(
        minutes=interval_minutes
    )

    recent_or_active_job = exists(
        select(SyncRun.id).where(
            SyncRun.integration_id == Integration.id,
            or_(
                SyncRun.queued_at >= cutoff,
                SyncRun.status.in_(
                    ["queued", "running"]
                )
            )
        )
    )

    integrations = db.scalars(
        select(Integration.id)
        .where(
            Integration.is_active.is_(True),
            ~recent_or_active_job
        )
    ).all()

    count = 0

    for integration_id in integrations:

        try:
            with db.begin_nested():

                db.add(
                    SyncRun(
                        integration_id=integration_id,
                        status="queued",
                        mode="incremental"
                    )
                )

                db.flush()

            count += 1

        except IntegrityError:

            # Another scheduler may have queued it.
            continue

    return count
