from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.database import get_engine
from app.models import SyncRun, Integration
from app.workers.runner import run_one
from app.workers.locks import integration_lock
from app.workers.errors import describe_error


def claim_jobs(limit=4):

    with Session(get_engine()) as db, db.begin():

        jobs = db.scalars(
            select(SyncRun)
            .where(SyncRun.status == "queued")
            .order_by(SyncRun.id)
            .limit(limit)
            .with_for_update(skip_locked=True)
        ).all()

        claimed = []

        for job in jobs:

            integration = db.get(
                Integration, job.integration_id
            )

            if not integration or not integration.is_active:

                job.status = "failed"
                job.error = "Integration disconnected"
                job.finished_at = datetime.now(timezone.utc)

                continue

            job.status = "running"
            job.started_at = datetime.now(timezone.utc)

            claimed.append((
                job.id,
                integration.id,
                integration.provider,
                job.mode
            ))

        return claimed


def finish_job(job_id, result):

    with Session(get_engine()) as db, db.begin():

        db.execute(
            update(SyncRun)
            .where(
                SyncRun.id == job_id,
                SyncRun.status == "running"
            )
            .values(
                status=result["status"],
                raw_count=result.get("raw_count"),
                processed_count=result.get("processed_count"),
                duration_seconds=result.get("duration_seconds"),
                error=result.get("error"),
                finished_at=datetime.now(timezone.utc)
            )
        )


def execute_job(task):

    job_id, integration_id, provider, mode = task

    print(
        f"Starting job {job_id} | {provider}",
        flush=True
    )

    try:
        with integration_lock(integration_id) as acquired:

            if not acquired:

                result = {
                    "status": "skipped",
                    "error": "Integration already synchronising"
                }

            else:

                with Session(get_engine()) as db:

                    job = db.get(SyncRun, job_id)

                    if not job or job.status != "running":
                        return

                result = run_one(
                    integration_id,
                    provider,
                    lock_held=True,
                    mode=mode
                )

            finish_job(job_id, result)

    except Exception as exc:

        result = {
            "status": "failed",
            "error": describe_error(exc)
        }

        finish_job(job_id, result)

    print(
        f"Job {job_id} | {provider} | "
        f"{result['status']} | "
        f"{result.get('duration_seconds', '-')}s | "
        f"{result.get('error') or ''}",
        flush=True
    )

    return result["status"]
