from datetime import datetime, timezone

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


def collect_one(integration_id):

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

        unique = {}

        with provider:
            for data in collect_data(item.provider, provider):

                key = (
                    data["kind"],
                    data["resource_key"],
                    data["external_id"]
                )

                unique[key] = data

        # Replace raw snapshot only after successful collection.
        db.execute(
            delete(RawProviderData).where(
                RawProviderData.integration_id == item.id
            )
        )

        db.add_all([
            RawProviderData(
                integration_id=item.id,
                **data
            )
            for data in unique.values()
        ])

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