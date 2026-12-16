from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.database import get_engine
from app.models import SyncRun
from app.workers.locks import integration_lock


def recover_stale_jobs():

    cutoff = (
        datetime.now(timezone.utc)
        - timedelta(minutes=60)
    )

    with Session(get_engine()) as db:

        jobs = db.execute(
            select(
                SyncRun.id,
                SyncRun.integration_id
            ).where(
                SyncRun.status == "running",
                SyncRun.started_at < cutoff
            )
        ).all()

    recovered = 0

    for job_id, integration_id in jobs:

        with integration_lock(integration_id) as acquired:

            if not acquired:
                # A real worker is still running.
                continue

            with Session(get_engine()) as db, db.begin():

                result = db.execute(
                    update(SyncRun)
                    .where(
                        SyncRun.id == job_id,
                        SyncRun.status == "running",
                        SyncRun.started_at < cutoff
                    )
                    .values(
                        status="failed",
                        error="Worker stopped before completion",
                        finished_at=datetime.now(timezone.utc)
                    )
                )

                recovered += result.rowcount

    return recovered