from concurrent.futures import (
    ThreadPoolExecutor,
    as_completed
)

from time import perf_counter

from app.services.ingestion import (
    collect_one,
    process_one,
    mark_failure
)

from app.workers.locks import integration_lock
from app.workers.errors import describe_error
from contextlib import nullcontext

def run_one(integration_id, provider, stage="all", lock_held=False, mode="full"):

    started = perf_counter()

    result = {
        "integration_id": integration_id,
        "provider": provider,
        "status": "pending",
        "raw_count": None,
        "processed_count": None,
        "error": None
    }

    current_stage = "locking"

    try:
        lock = (
            nullcontext(True)
            if lock_held
            else integration_lock(integration_id)
        )

        with lock as acquired:
        # with integration_lock(integration_id) as acquired:

            if not acquired:

                result["status"] = "skipped"

                result["error"] = "Already synchronising"

            else:

                try:

                    if stage in {"collect", "all"}:

                        current_stage = "collection"

                        result["raw_count"] = (
                            collect_one(integration_id)
                            if mode == "full"
                            else collect_one(integration_id, mode)
                        )

                    if stage in {"process", "all"}:

                        current_stage = "processing"

                        result["processed_count"] = process_one(
                            integration_id
                        )

                    result["status"] = "success"

                except Exception as exc:

                    result["status"] = "failed"

                    result["error"] = (
                        f"{current_stage}: "
                        f"{describe_error(exc)}"
                    )

                    try:

                        mark_failure(
                            integration_id,
                            f"{current_stage}_failed"
                        )

                    except Exception as status_error:

                        result["error"] += (
                            " | Status update failed: "
                            f"{describe_error(status_error)}"
                        )

    except Exception as exc:

        result["status"] = "failed"

        result["error"] = (
            f"{current_stage}: "
            f"{describe_error(exc)}"
        )

    result["duration_seconds"] = round(
        perf_counter() - started, 2
    )

    return result


def run_many(integrations, max_workers=4, stage="all"):

    if not integrations:
        return

    workers = min(max_workers, len(integrations))

    with ThreadPoolExecutor(
        max_workers=workers
    ) as executor:

        futures = [

            executor.submit(
                run_one,
                integration_id,
                provider,
                stage
            )

            for integration_id, provider in integrations
        ]

        for future in as_completed(futures):

            yield future.result()
