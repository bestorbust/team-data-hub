import hashlib
import hmac

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.integrations.credentials import decrypt_token
from app.models import Integration, SyncRun


class WebhookError(Exception):
    def __init__(self, status_code, message):
        self.status_code = status_code
        self.message = message


def queue_provider_refresh(db: Session, provider: str, integration_id: int, body: bytes,
                          secret: str | None, github_signature: str | None,
                          jira_signature: str | None):
    integration = db.get(Integration, integration_id)
    if not integration or not integration.is_active or integration.provider != provider:
        raise WebhookError(404, "Integration not found")
    if provider not in {"github", "jira"} or not integration.webhook_secret_hash or not integration.webhook_secret_encrypted:
        raise WebhookError(401, "Webhook authentication failed")
    try:
        stored_secret = decrypt_token(integration.webhook_secret_encrypted)
    except Exception:
        raise WebhookError(503, "Webhook credentials unavailable") from None

    signature = github_signature if provider == "github" else jira_signature
    if signature:
        expected = "sha256=" + hmac.new(stored_secret.encode(), body, hashlib.sha256).hexdigest()
        authenticated = hmac.compare_digest(signature, expected)
    else:
        supplied = hashlib.sha256((secret or "").encode()).hexdigest()
        authenticated = bool(secret) and hmac.compare_digest(supplied, integration.webhook_secret_hash)
    if not authenticated:
        raise WebhookError(401, "Webhook authentication failed")

    job = SyncRun(integration_id=integration.id, status="queued", mode="incremental")
    db.add(job)
    try:
        db.commit()
        db.refresh(job)
    except IntegrityError:
        db.rollback()
        return {"status": "already_queued"}
    return {"status": "queued", "job_id": job.id}
