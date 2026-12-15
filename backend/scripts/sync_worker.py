import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from time import sleep

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_engine
from app.models import SyncRun, Integration
from app.workers.runner import run_one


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
                integration.provider
            ))

        return claimed


def execute_job(task):

    job_id, integration_id, provider = task

    print(
        f"Starting job {job_id} | {provider} | "
        f"Integration {integration_id}",
        flush=True
    )

    result = run_one(
        integration_id,
        provider
    )

    with Session(get_engine()) as db, db.begin():

        job = db.get(SyncRun, job_id)

        job.status = result["status"]

        job.raw_count = result["raw_count"]

        job.processed_count = result["processed_count"]

        job.duration_seconds = result["duration_seconds"]

        job.error = result["error"]

        job.finished_at = datetime.now(timezone.utc)

    print(
        f"Job {job_id} | {provider} | "
        f"{result['status']} | "
        f"{result['duration_seconds']}s | "
        f"{result['error'] or ''}",
        flush=True
    )


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--watch",
        action="store_true"
    )

    args = parser.parse_args()

    print("DataHub worker started", flush=True)

    with ThreadPoolExecutor(max_workers=4) as executor:

        while True:

            jobs = claim_jobs()

            if jobs:

                list(executor.map(execute_job, jobs))

            if not args.watch:
                break

            if not jobs:
                sleep(3)


if __name__ == "__main__":

    try:
        main()

    except KeyboardInterrupt:
        print("Worker stopped")