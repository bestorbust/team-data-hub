import argparse

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from time import sleep, monotonic

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.database import get_engine
from app.models import SyncRun, Integration

from app.workers.runner import run_one
from app.workers.locks import integration_lock
from app.workers.errors import describe_error
from app.workers.scheduler import enqueue_due_jobs
from app.workers.recovery import recover_stale_jobs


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


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--watch",
        action="store_true"
    )

    parser.add_argument(
        "--auto",
        action="store_true"
    )

    parser.add_argument(
        "--interval",
        type=int,
        default=30
    )

    args = parser.parse_args()

    if not 1 <= args.interval <= 1440:
        parser.error("Interval must be 1–1440 minutes")

    print(
        f"DataHub worker started | "
        f"Automatic sync: {args.auto} | "
        f"Interval: {args.interval} minutes",
        flush=True
    )

    last_check = float("-inf")
    failed = False

    with ThreadPoolExecutor(max_workers=4) as executor:

        while True:

            if (
                args.auto
                and monotonic() - last_check >= 60
            ):

                recovered = recover_stale_jobs()

                with Session(get_engine()) as db, db.begin():

                    queued = enqueue_due_jobs(
                        db, args.interval
                    )

                if recovered or queued:
                    print(
                        f"Scheduler | queued={queued} | "
                        f"recovered={recovered}",
                        flush=True
                    )

                last_check = monotonic()

            jobs = claim_jobs()

            if jobs:

                results = list(
                    executor.map(execute_job, jobs)
                )

                failed = failed or "failed" in results

                continue

            if not args.watch:
                break

            sleep(3)

    return 1 if failed else 0


if __name__ == "__main__":

    try:
        raise SystemExit(main())

    except KeyboardInterrupt:
        print("Worker stopped")

# Execution modes
# Command	Behaviour
# python -m scripts.sync_worker --watch 	Continuously process manually queued jobs
# python -m scripts.sync_worker --watch --auto  	Manual jobs + scheduling + recovery
# python -m scripts.sync_worker --auto  	Queue due integrations, process jobs and exit
