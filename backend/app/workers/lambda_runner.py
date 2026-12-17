"""Process bounded batches so scheduled Lambda invocations can finish."""

from concurrent.futures import ThreadPoolExecutor

from sqlalchemy.orm import Session

from app.database import get_engine
from app.workers.job_queue import claim_jobs, execute_job
from app.workers.recovery import recover_stale_jobs
from app.workers.scheduler import enqueue_due_jobs


def run_scheduled_batch(context, max_batches=2):
    recovered = recover_stale_jobs()
    with Session(get_engine()) as db, db.begin():
        queued = enqueue_due_jobs(db, 30)
    completed = 0
    failures = 0
    with ThreadPoolExecutor(max_workers=4) as executor:
        for _ in range(max_batches):
            if context.get_remaining_time_in_millis() < 120_000:
                break
            jobs = claim_jobs(limit=4)
            if not jobs:
                break
            results = list(executor.map(execute_job, jobs))
            completed += len(results)
            failures += results.count("failed")
    result = {"queued": queued, "recovered": recovered, "completed": completed, "failed": failures}
    print("Scheduled sync summary", result, flush=True)
    return result
