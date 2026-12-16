"""Run a local read-only workspace load test with real test-user sessions."""

import argparse
import asyncio
import json
import os
import statistics
import time
from urllib.parse import urlparse

import httpx


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--vus", type=int, default=150)
    parser.add_argument("--duration-seconds", type=int, default=300)
    parser.add_argument("--interval-seconds", type=float, default=15)
    args = parser.parse_args()
    if urlparse(args.url).hostname not in {"127.0.0.1", "localhost", "::1"}:
        parser.error("This harness targets a local development server only")
    if args.vus < 1 or args.duration_seconds < 1 or args.interval_seconds <= 0:
        parser.error("VUs, duration and interval must be positive")
    cookies = [value.strip() for value in os.getenv("DATAHUB_TEST_SESSION_COOKIES", "").split(";") if value.strip()]
    if not cookies:
        parser.error("Set DATAHUB_TEST_SESSION_COOKIES to semicolon-separated test session tokens")

    latencies, failures, requests = [], 0, 0
    lock = asyncio.Lock()
    started = time.monotonic()
    deadline = started + args.duration_seconds
    limits = httpx.Limits(max_connections=args.vus, max_keepalive_connections=args.vus)
    async with httpx.AsyncClient(base_url=args.url, timeout=20, limits=limits) as client:
        async def user_loop(index):
            nonlocal failures, requests
            cookie = cookies[index % len(cookies)]
            await asyncio.sleep(index * args.interval_seconds / args.vus)
            while time.monotonic() < deadline:
                request_started = time.perf_counter()
                try:
                    response = await client.get(
                        "/api/workspace/records?limit=25&offset=0",
                        headers={"Cookie": f"datahub_session={cookie}"},
                    )
                    elapsed = time.perf_counter() - request_started
                    async with lock:
                        requests += 1
                        latencies.append(elapsed)
                        failures += response.status_code >= 400
                except httpx.HTTPError:
                    async with lock:
                        requests += 1
                        failures += 1
                await asyncio.sleep(args.interval_seconds)

        await asyncio.gather(*(user_loop(index) for index in range(args.vus)))
    sorted_ms = sorted(value * 1000 for value in latencies)
    p95 = sorted_ms[min(len(sorted_ms) - 1, int(len(sorted_ms) * .95))] if sorted_ms else None
    print(json.dumps({
        "requests": requests, "virtual_users": args.vus,
        "distinct_test_sessions": len(cookies),
        "duration_seconds": round(time.monotonic() - started, 2),
        "error_count": failures,
        "error_rate": round(failures / requests, 5) if requests else None,
        "median_latency_ms": round(statistics.median(latencies) * 1000, 2) if latencies else None,
        "p95_latency_ms": round(p95, 2) if p95 is not None else None,
    }, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
