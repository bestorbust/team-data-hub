from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.webhooks import WebhookError, queue_provider_refresh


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
    # Bound request size and intentionally discard the provider payload. The
    # worker performs a fresh authenticated read using the stored credentials.
    size = 0
    body = bytearray()
    async for chunk in request.stream():
        size += len(chunk)
        if size > 65536:
            raise HTTPException(413, "Webhook payload too large")
        body.extend(chunk)
    try:
        return queue_provider_refresh(db, provider, integration_id, bytes(body), secret, signature, jira_signature)
    except WebhookError as exc:
        raise HTTPException(exc.status_code, exc.message) from None
