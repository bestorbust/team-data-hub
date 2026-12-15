from contextlib import contextmanager

from app.workers import runner


@contextmanager
def acquired_lock(integration_id):
    yield True


def test_successful_worker(monkeypatch):

    monkeypatch.setattr(
        runner,
        "integration_lock",
        acquired_lock
    )

    monkeypatch.setattr(
        runner,
        "collect_one",
        lambda integration_id: 10
    )

    monkeypatch.setattr(
        runner,
        "process_one",
        lambda integration_id: 8
    )

    result = runner.run_one(1, "github")

    assert result["status"] == "success"
    assert result["raw_count"] == 10
    assert result["processed_count"] == 8


def test_locked_integration_is_skipped(monkeypatch):

    @contextmanager
    def unavailable_lock(integration_id):
        yield False

    monkeypatch.setattr(
        runner,
        "integration_lock",
        unavailable_lock
    )

    def unexpected_collection(integration_id):
        raise AssertionError("Should not collect")

    monkeypatch.setattr(
        runner,
        "collect_one",
        unexpected_collection
    )

    result = runner.run_one(1, "github")

    assert result["status"] == "skipped"


def test_independent_provider_failure(monkeypatch):

    monkeypatch.setattr(
        runner,
        "integration_lock",
        acquired_lock
    )

    def collect(integration_id):

        if integration_id == 1:
            raise RuntimeError("Provider unavailable")

        return 10

    monkeypatch.setattr(
        runner,
        "collect_one",
        collect
    )

    monkeypatch.setattr(
        runner,
        "process_one",
        lambda integration_id: 8
    )

    monkeypatch.setattr(
        runner,
        "mark_failure",
        lambda *args: None
    )

    results = list(
        runner.run_many(
            [(1, "github"), (2, "jira")],
            max_workers=2
        )
    )

    results = {
        item["integration_id"]: item
        for item in results
    }

    assert results[1]["status"] == "failed"
    assert results[2]["status"] == "success"