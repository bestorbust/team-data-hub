import argparse
from time import perf_counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_engine
from app.models import Integration
from app.workers.runner import run_many


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--integration-id",
        type=int
    )

    parser.add_argument(
        "--stage",
        choices=["collect", "process", "all"],
        default="all"
    )

    parser.add_argument(
        "--workers",
        type=int,
        default=4
    )

    args = parser.parse_args()

    if not 1 <= args.workers <= 4:
        parser.error("Workers must be between 1 and 4")

    started = perf_counter()

    with Session(get_engine()) as db:

        query = select(
            Integration.id,
            Integration.provider
        ).where(
            Integration.is_active.is_(True)
        )

        if args.integration_id is not None:

            query = query.where(
                Integration.id == args.integration_id
            )

        integrations = db.execute(query).all()

    if not integrations:

        print("No active integrations found")

        return 1

    print(
        f"Starting {len(integrations)} integrations "
        f"with up to {args.workers} workers",
        flush=True
    )

    results = []

    for result in run_many(
        integrations,
        max_workers=args.workers,
        stage=args.stage
    ):

        results.append(result)

        print(
            f"\n[{result['provider']}] "
            f"Integration {result['integration_id']}",
            flush=True
        )

        print(f"Status: {result['status']}")

        print(f"Raw records: {result['raw_count']}")

        print(
            f"Processed records: "
            f"{result['processed_count']}"
        )

        print(
            f"Duration: {result['duration_seconds']}s"
        )

        if result["error"]:
            print(f"Error: {result['error']}")

    successful = sum(
        r["status"] == "success"
        for r in results
    )

    failed = sum(
        r["status"] == "failed"
        for r in results
    )

    skipped = sum(
        r["status"] == "skipped"
        for r in results
    )

    print("\n--- Sync Summary ---")

    print(f"Successful: {successful}")
    print(f"Failed: {failed}")
    print(f"Skipped: {skipped}")

    print(
        f"Total duration: "
        f"{perf_counter() - started:.2f}s"
    )

    return 1 if failed else 0


if __name__ == "__main__":

    raise SystemExit(main())