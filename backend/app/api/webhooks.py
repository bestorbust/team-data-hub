import hashlib
import hmac
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Integration, SyncRun
from app.integrations.credentials import decrypt_token


router = APIRouter(prefix="/api/webhooks", tags=["Provider webhooks"])


@router.post("/{provider}/{integration_id}", status_code=202)
async def refresh_from_webhook(
    provider: str,
    integration_id: int,
    request: Request,
    secret: str | None = Header(None, alias="X-DataHub-Webhook-Secret"),
    signature: str | None = Header(None, alias="X-Hub-Signature-256"),
    jira_signature: str | None = Header(None, alias="X-Hub-Signature"),
    db: Session = Depends(get_db),
):
    integration = db.get(Integration, integration_id)
    if not integration or not integration.is_active or integration.provider != provider:
        raise HTTPException(404, "Integration not found")
    if provider not in {"github", "jira"} or not integration.webhook_secret_hash or not integration.webhook_secret_encrypted:
        raise HTTPException(401, "Webhook authentication failed")
    try:
        stored_secret = decrypt_token(integration.webhook_secret_encrypted)
    except Exception:
        raise HTTPException(503, "Webhook credentials unavailable")

    # Bound request size and intentionally discard the provider payload. The
    # worker performs a fresh authenticated read using the stored credentials.
    size = 0
    body = bytearray()
    async for chunk in request.stream():
        size += len(chunk)
        if size > 65536:
            raise HTTPException(413, "Webhook payload too large")
        body.extend(chunk)
    signed_value = signature if provider == "github" else jira_signature
    if signed_value:
        expected = "sha256=" + hmac.new(stored_secret.encode(), body, hashlib.sha256).hexdigest()
        authenticated = hmac.compare_digest(signed_value, expected)
    else:
        supplied = hashlib.sha256((secret or "").encode()).hexdigest()
        authenticated = bool(secret) and hmac.compare_digest(supplied, integration.webhook_secret_hash)
    if not authenticated:
        raise HTTPException(401, "Webhook authentication failed")

    job = SyncRun(integration_id=integration.id, status="queued", mode="incremental")
    db.add(job)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        # An active job already guarantees a refresh is in progress.
        return {"status": "already_queued"}
    return {"status": "queued", "job_id": job.id}
