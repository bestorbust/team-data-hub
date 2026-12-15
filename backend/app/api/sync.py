from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Integration, SyncRun
from app.auth.security import (
    require_admin,
    require_app_request
)


router = APIRouter(
    prefix="/api/admin/sync",
    tags=["Synchronisation"],
    dependencies=[
        Depends(require_admin),
        Depends(require_app_request)
    ]
)


@router.post("/{integration_id}", status_code=202)
def enqueue_sync(
    integration_id: int,
    db: Session = Depends(get_db)
):

    integration = db.get(
        Integration, integration_id
    )

    if not integration or not integration.is_active:

        raise HTTPException(
            404, "Active integration not found"
        )

    job = SyncRun(
        integration_id=integration_id,
        status="queued"
    )

    db.add(job)

    try:

        db.commit()
        db.refresh(job)

    except IntegrityError:

        db.rollback()

        raise HTTPException(
            409, "Integration already queued or running"
        )

    return {
        "id": job.id,
        "status": job.status
    }


@router.get("")
def sync_history(
    db: Session = Depends(get_db)
):

    rows = db.execute(
        select(SyncRun, Integration.provider)
        .join(
            Integration,
            Integration.id == SyncRun.integration_id
        )
        .order_by(SyncRun.id.desc())
        .limit(100)
    ).all()

    return [
        {
            "id": job.id,
            "integration_id": job.integration_id,
            "provider": provider,
            "status": job.status,
            "raw_count": job.raw_count,
            "processed_count": job.processed_count,
            "duration_seconds": job.duration_seconds,
            "error": job.error,
            "queued_at": job.queued_at,
            "started_at": job.started_at,
            "finished_at": job.finished_at
        }

        for job, provider in rows
    ]