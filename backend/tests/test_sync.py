from app.main import app
from app.database import get_db
from app.models import Integration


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

from datetime import datetime, timedelta, timezone

from app.models import SyncRun
from app.workers.scheduler import enqueue_due_jobs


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