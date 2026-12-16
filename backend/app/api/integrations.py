import re
import hashlib
import secrets
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field, SecretStr
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, Organisation, Integration
from app.services.audit import record_audit
from app.auth.security import require_admin, require_app_request
from app.integrations.registry import get_provider
from app.integrations.base import ProviderError
from app.integrations.credentials import encrypt_token, decrypt_token


router = APIRouter(
    prefix="/api/admin/integrations",
    tags=["Integrations"],
    dependencies=[
        Depends(require_admin),
        Depends(require_app_request)
    ]
)


class IntegrationRequest(BaseModel):

    organisation_id: int

    provider: Literal["github", "jira", "calendar", "slack", "teams"]

    account: str = Field(min_length=1, max_length=255)

    email: EmailStr | None = None

    cloud_id: UUID | None = None

    client_id: UUID | None = None

    token: SecretStr | None = None


def public_integration(item):

    return {
        "id": item.id,
        "organisation_id": item.organisation_id,
        "provider": item.provider,
        "configuration": item.configuration,
        "status": item.status,
        "is_active": item.is_active,
        "last_synced_at": item.last_synced_at
    }


def prepare_configuration(payload):

    account = payload.account.strip()

    token = (
        payload.token.get_secret_value()
        if payload.token else None
    )

    if payload.provider == "github":

        if not re.fullmatch(r"[a-zA-Z0-9-]{1,39}", account):
            raise HTTPException(
                422, "Invalid GitHub organisation name"
            )

        if not token:
            raise HTTPException(422, "GitHub token required")

        account = account.lower()

        return account, {"account": account}, token

    if payload.provider == "jira":

        account = account.lower().rstrip("/")

        if not re.fullmatch(
            r"https://[a-z0-9-]+\.atlassian\.net",
            account
        ):
            raise HTTPException(422, "Invalid Jira site URL")

        if not payload.email or not payload.cloud_id or not token:
            raise HTTPException(
                422, "Jira email, Cloud ID and token required"
            )

        cloud_id = str(payload.cloud_id)

        config = {
            "account": account,
            "email": str(payload.email),
            "cloud_id": cloud_id
        }

        return cloud_id, config, token

    if payload.provider == "slack":
        if not re.fullmatch(r"[A-Z0-9]{2,30}", account) or not token:
            raise HTTPException(422, "Slack workspace ID and bot token required")
        return account, {"account": account}, token

    if payload.provider == "teams":
        if not token or not payload.client_id:
            raise HTTPException(422, "Microsoft tenant ID, client ID and secret required")
        try:
            tenant_id = str(UUID(account))
        except ValueError:
            raise HTTPException(422, "Invalid Microsoft tenant ID")
        config = {"account": tenant_id, "tenant_id": tenant_id, "client_id": str(payload.client_id)}
        return tenant_id, config, token

    # Only explicitly shared secondary calendars.
    if not re.fullmatch(
        r"[a-zA-Z0-9_.%+\-]+@group\.calendar\.google\.com",
        account
    ):
        raise HTTPException(
            422, "Enter a shared Google Calendar ID"
        )

    return account, {"account": account}, None


@router.get("")
def list_integrations(db: Session = Depends(get_db)):

    items = db.scalars(
        select(Integration).order_by(Integration.id)
    ).all()

    return [public_integration(item) for item in items]


@router.post("")
def connect_integration(
    payload: IntegrationRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):

    if not db.get(Organisation, payload.organisation_id):
        raise HTTPException(404, "Organisation not found")

    external_key, config, token = prepare_configuration(
        payload
    )

    item = db.scalar(
        select(Integration).where(
            Integration.organisation_id == payload.organisation_id,
            Integration.provider == payload.provider,
            Integration.external_key == external_key
        )
    )

    try:
        provider = get_provider(
            payload.provider,
            config,
            token
        )

        verification = provider.probe()

    except ProviderError as exc:
        raise HTTPException(400, str(exc))

    try:
        encrypted = encrypt_token(token) if token else None

    except (RuntimeError, ValueError):
        raise HTTPException(
            503, "Credential encryption unavailable"
        )

    if item is None:

        item = Integration(
            organisation_id=payload.organisation_id,
            provider=payload.provider,
            external_key=external_key,
            created_by=admin.id
        )

        db.add(item)

    item.configuration = config
    item.encrypted_token = encrypted
    item.is_active = True
    item.status = "connected"
    db.flush()
    record_audit(db, admin, "connect_or_update", "integration", item.id, item.organisation_id, {"provider": item.provider, "account": item.configuration.get("account")})

    try:
        db.commit()
        db.refresh(item)

    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Connection already exists")

    return {
        **public_integration(item),
        "verification": verification
    }


@router.post("/{integration_id}/test")
def test_connection(
    integration_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):

    item = db.get(Integration, integration_id)

    if not item or not item.is_active:
        raise HTTPException(404, "Active integration not found")

    try:
        token = (
            decrypt_token(item.encrypted_token)
            if item.encrypted_token else None
        )

        provider = get_provider(
            item.provider,
            item.configuration,
            token
        )

        result = provider.probe()

    except ProviderError as exc:

        item.status = "failed"
        record_audit(db, admin, "test_failed", "integration", item.id, item.organisation_id, {"provider": item.provider})
        db.commit()

        raise HTTPException(400, str(exc))

    except Exception:
        raise HTTPException(
            503, "Stored credentials unavailable"
        )

    item.status = "connected"
    record_audit(db, admin, "test_succeeded", "integration", item.id, item.organisation_id, {"provider": item.provider})
    db.commit()

    return result


@router.delete("/{integration_id}")
def disconnect_integration(
    integration_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):

    item = db.get(Integration, integration_id)

    if not item:
        raise HTTPException(404, "Integration not found")

    item.is_active = False
    item.encrypted_token = None
    item.status = "disconnected"
    record_audit(db, admin, "disconnect", "integration", item.id, item.organisation_id, {"provider": item.provider})

    db.commit()

    return {"message": "Provider disconnected"}


@router.post("/{integration_id}/webhook-secret")
def rotate_webhook_secret(integration_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    item = db.get(Integration, integration_id)
    if not item or not item.is_active:
        raise HTTPException(404, "Active integration not found")
    secret = secrets.token_urlsafe(36)
    item.webhook_secret_hash = hashlib.sha256(secret.encode()).hexdigest()
    try:
        item.webhook_secret_encrypted = encrypt_token(secret)
    except (RuntimeError, ValueError):
        raise HTTPException(503, "Credential encryption unavailable")
    record_audit(db, admin, "rotate_webhook_secret", "integration", item.id, item.organisation_id, {"provider": item.provider})
    db.commit()
    return {"secret": secret, "endpoint": f"/api/webhooks/{item.provider}/{item.id}", "provider": item.provider}
