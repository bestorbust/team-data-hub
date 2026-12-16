from datetime import datetime, timedelta, timezone

from sqlalchemy import select, delete
from sqlalchemy.orm import Session

from app.database import get_engine
from app.models import (
    Integration,
    RawProviderData,
    ProviderRecord
)
from app.integrations.credentials import decrypt_token
from app.integrations.registry import get_provider
from app.integrations.collector import collect_data
from app.integrations.processor import process_records


def lock_integration(db, integration_id):

    item = db.scalar(
        select(Integration)
        .where(Integration.id == integration_id)
        .with_for_update()
    )

    if not item or not item.is_active:
        raise ValueError("Active integration not found")

    return item


def collect_one(integration_id, mode="full"):

    with Session(get_engine()) as db, db.begin():

        item = lock_integration(db, integration_id)

        token = (
            decrypt_token(item.encrypted_token)
            if item.encrypted_token else None
        )

        provider = get_provider(
            item.provider,
            item.configuration,
            token
        )

        cursor_state = item.sync_cursor or {}
        last_full = cursor_state.get("last_full_at")
        last_full_time = datetime.fromisoformat(last_full) if last_full else None
        if last_full_time and last_full_time.tzinfo is None:
            last_full_time = last_full_time.replace(tzinfo=timezone.utc)
        full_refresh_due = not last_full_time or datetime.now(timezone.utc) - last_full_time >= timedelta(hours=24)
        effective_mode = "full" if mode == "full" or full_refresh_due else "incremental"
        cursor = cursor_state.get("since") if effective_mode == "incremental" else None
        unique = {}

        with provider:
            for data in collect_data(item.provider, provider, cursor):

                key = (
                    data["kind"],
                    data["resource_key"],
                    data["external_id"]
                )

                unique[key] = data

        # Full runs replace a complete snapshot. Incremental runs upsert only
        # changed records and keep the rest of the last successful snapshot.
        if effective_mode == "full":
            db.execute(delete(RawProviderData).where(RawProviderData.integration_id == item.id))
            db.add_all([RawProviderData(integration_id=item.id, **data) for data in unique.values()])
        else:
            existing = db.scalars(select(RawProviderData).where(RawProviderData.integration_id == item.id)).all()
            by_key = {(row.kind, row.resource_key, row.external_id): row for row in existing}
            for key, data in unique.items():
                if data["kind"] == "calendar_event" and data["payload"].get("status") == "cancelled":
                    if key in by_key:
                        db.delete(by_key[key])
                    continue
                row = by_key.get(key)
                if row:
                    row.payload = data["payload"]
                    row.fetched_at = datetime.now(timezone.utc)
                else:
                    db.add(RawProviderData(integration_id=item.id, **data))

        item.sync_cursor = {
            "since": (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat(),
            "last_full_at": datetime.now(timezone.utc).isoformat() if effective_mode == "full" else cursor_state.get("last_full_at"),
        }

        item.status = "collected"

        return len(unique)


def process_one(integration_id):

    with Session(get_engine()) as db, db.begin():

        item = lock_integration(db, integration_id)

        if item.status not in {
            "collected", "synced", "processing_failed"
        }:
            raise ValueError("Collect data before processing")

        raw_rows = db.scalars(
            select(RawProviderData).where(
                RawProviderData.integration_id == item.id
            )
        ).all()

        records = process_records(raw_rows, item)

        db.execute(
            delete(ProviderRecord).where(
                ProviderRecord.integration_id == item.id
            )
        )

        db.add_all([
            ProviderRecord(**data)
            for data in records
        ])

        item.status = "synced"

        item.last_synced_at = datetime.now(timezone.utc)

        return len(records)


def mark_failure(integration_id, status):

    with Session(get_engine()) as db, db.begin():

        item = db.get(Integration, integration_id)

        if item and item.is_active:
            item.status = status
