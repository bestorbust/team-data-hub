import argparse
from concurrent.futures import ThreadPoolExecutor
from time import sleep, monotonic

from sqlalchemy.orm import Session

from app.database import get_engine
from app.workers.job_queue import claim_jobs, execute_job
from app.workers.scheduler import enqueue_due_jobs
from app.workers.recovery import recover_stale_jobs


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
