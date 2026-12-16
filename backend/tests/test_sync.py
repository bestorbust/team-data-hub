from datetime import datetime, timedelta, timezone
from functools import partial

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.main import app
from app.database import get_db
from app.integrations.base import ProviderError
from app.models import Integration, RawProviderData, ProviderRecord, SyncRun
from app.services import ingestion
from app.workers.scheduler import enqueue_due_jobs


def create_demo_integration(client):

    client.post(
        "/api/auth/google",
        json={"credential": "admin"}
    )

    admin = client.get("/api/auth/me").json()

    org = client.post(
        "/api/admin/organisations",
        json={"name": "DataHub"}
    ).json()

    generator = app.dependency_overrides[get_db]()

    db = next(generator)

    try:

        integration = Integration(
            organisation_id=org["id"],
            provider="github",
            external_key="test-demo",
            configuration={"account": "test-demo"},
            created_by=admin["id"],
            is_active=True,
            status="connected"
        )

        db.add(integration)
        db.commit()
        db.refresh(integration)

        return integration.id

    finally:

        generator.close()


def test_queue_sync(client):

    integration_id = create_demo_integration(client)

    response = client.post(
        f"/api/admin/sync/{integration_id}"
    )

    assert response.status_code == 202

    assert response.json()["status"] == "queued"

    history = client.get("/api/admin/sync").json()

    assert history[0]["status"] == "queued"


def test_snapshot_stages_and_failed_refresh(client, test_database, monkeypatch):
    integration_id = create_demo_integration(client)
    monkeypatch.setattr(ingestion, "get_engine", lambda: test_database)
    session = partial(Session, join_transaction_mode="create_savepoint")
    monkeypatch.setattr(ingestion, "Session", session)

    class GitHub:
        BASE_URL = "https://api.github.com"
        config = {"account": "test-demo"}
        fail = False

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def headers(self):
            return {}

        def get(self, url, headers, params):
            if params["page"] > 1:
                return []
            if url.endswith("/repos"):
                return [{"id": 1, "name": "app", "full_name": "test-demo/app"}]
            if url.endswith("/branches"):
                if self.fail:
                    raise ProviderError("No access")
                return [{"name": "main", "commit": {"sha": "abc"}}]
            if url.endswith("/commits"):
                return [{"sha": "abc", "author": None,
                         "commit": {"message": "First commit", "author": None}}]
            assert url.endswith("/pulls")
            return []

    provider = GitHub()
    monkeypatch.setattr(ingestion, "get_provider", lambda *_: provider)
    assert ingestion.collect_one(integration_id) == 3
    with session(test_database) as db:
        assert db.scalar(select(ProviderRecord)) is None
        raw = db.scalar(select(RawProviderData).where(RawProviderData.kind == "github_commit"))
        assert raw.resource_key == "repo:1:branch:main"
        assert raw.payload["commit"]["author"] is None

    assert ingestion.process_one(integration_id) == 3
    provider.fail = True
    with pytest.raises(ProviderError, match="No access"):
        ingestion.collect_one(integration_id)

    # We can still reprocess the last successful raw snapshot after the failure.
    assert ingestion.process_one(integration_id) == 3
    response = client.get("/api/workspace/records?branch=main").json()
    assert response["total"] == 1
    assert response["items"][0]["title"] == "First commit"
    assert response["items"][0]["actor"] is None


def test_duplicate_sync_prevented(client):

    integration_id = create_demo_integration(client)

    url = f"/api/admin/sync/{integration_id}"

    assert client.post(url).status_code == 202

    assert client.post(url).status_code == 409


def test_member_cannot_sync(client):

    client.post(
        "/api/auth/google",
        json={"credential": "member"}
    )

    assert client.post(
        "/api/admin/sync/1"
    ).status_code == 403



def test_scheduler_queues_due_integration(client):

    integration_id = create_demo_integration(client)

    generator = app.dependency_overrides[get_db]()
    db = next(generator)

    try:

        count = enqueue_due_jobs(db, 30)
        db.commit()

        assert count == 1

        job = db.query(SyncRun).filter_by(
            integration_id=integration_id
        ).one()

        assert job.status == "queued"

        # Scheduler must not create a duplicate.
        assert enqueue_due_jobs(db, 30) == 0

    finally:
        generator.close()


def test_scheduler_respects_interval(client):

    integration_id = create_demo_integration(client)

    generator = app.dependency_overrides[get_db]()
    db = next(generator)

    try:

        job = SyncRun(
            integration_id=integration_id,
            status="success",
            queued_at=datetime.now(timezone.utc)
        )

        db.add(job)
        db.commit()

        assert enqueue_due_jobs(db, 30) == 0

        job.queued_at = (
            datetime.now(timezone.utc)
            - timedelta(minutes=31)
        )

        db.commit()

        assert enqueue_due_jobs(db, 30) == 1

    finally:
        generator.close()
