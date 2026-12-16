from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth.security import require_admin, require_app_request

from app.models import (
    User,
    TeamMembership,
    Team,
    Integration,
    ProviderRecord,
    OrganisationMembership,
    TeamResourceAccess,
    ExternalIdentity
)
from app.services.access import accessible_records
from app.services.audit import record_audit


router = APIRouter(
    prefix="/api/admin/access",
    tags=["Access Management"],
    dependencies=[
        Depends(require_admin),
        Depends(require_app_request)
    ]
)

RESOURCE_KINDS = (
    "github_repo",
    "jira_project",
    "calendar_resource",
    "slack_channel",
    "teams_team",
    "teams_channel"
)


class ResourceRequest(BaseModel):
    team_id: int
    record_id: int


class IdentityRequest(BaseModel):
    integration_id: int
    user_id: int
    external_actor: str = Field(min_length=1, max_length=255)


def save(db):

    try:
        db.commit()

    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Mapping already exists or conflicts")


@router.get("/review")
def review_users(db: Session = Depends(get_db)):
    result = []
    teams = {t.id: t for t in db.scalars(select(Team))}
    sources = list(db.scalars(select(Integration).where(Integration.is_active)))
    memberships_by_user = {}
    for membership in db.scalars(select(TeamMembership)):
        memberships_by_user.setdefault(membership.user_id, []).append(membership)
    resource_pairs = set(db.execute(select(
        TeamResourceAccess.team_id, TeamResourceAccess.integration_id
    )))
    identity_pairs = {}
    for identity in db.scalars(select(ExternalIdentity)):
        identity_pairs.setdefault((identity.user_id, identity.integration_id), []).append(identity.external_actor)
    for user in db.scalars(select(User).where(User.platform_role.is_(None))):
        memberships = memberships_by_user.get(user.id, [])
        tasks = []
        if not memberships:
            tasks.append("Invite this account to an organisation and team")
        for membership in memberships:
            team = teams[membership.team_id]
            for source in sources:
                if source.organisation_id != membership.organisation_id:
                    continue
                mapping = (team.id, source.id) in resource_pairs
                identities = identity_pairs.get((user.id, source.id), [])
                prefix = f"{team.name} / {source.provider}"
                if not mapping:
                    tasks.append(prefix + " — assign the intended project, repository or calendar")
                if membership.role_id == "member" and not identities:
                    tasks.append(prefix + " — confirm and map the provider identity")
                if membership.role_id == "member" and source.provider == "calendar" and any(
                    actor.endswith("@group.calendar.google.com") for actor in identities
                ):
                    tasks.append(prefix + " — replace the shared calendar ID with a confirmed personal organiser or attendee email")
                if source.status != "synced":
                    tasks.append(prefix + " — run a successful sync")
        counts = dict(db.execute(
            accessible_records(db, user).with_only_columns(Integration.provider, func.count())
            .group_by(Integration.provider)
        ).all())
        if not counts and memberships:
            tasks.append("Check identity ownership and matching assigned issues, authored changes or event invitations")
        result.append({"user_id": user.id, "name": user.name, "email": user.email,
                       "active": user.is_active, "counts": counts, "tasks": tasks})
    return result


@router.get("")
def access_configuration(db: Session = Depends(get_db)):

    resources = db.execute(
        select(ProviderRecord, Integration)
        .join(
            Integration,
            Integration.id == ProviderRecord.integration_id
        )
        .where(
            ProviderRecord.kind.in_(RESOURCE_KINDS),
            Integration.is_active.is_(True)
        )
        .order_by(ProviderRecord.title)
    ).all()

    integrations = db.scalars(
        select(Integration)
        .where(Integration.is_active.is_(True))
    ).all()

    mappings = db.scalars(
        select(TeamResourceAccess)
    ).all()

    identities = db.scalars(
        select(ExternalIdentity)
    ).all()

    observed = db.execute(
        select(
            ProviderRecord.integration_id,
            Integration.provider,
            ProviderRecord.actor,
            ProviderRecord.details["assignee"].as_string(),
            ProviderRecord.details["author_name"].as_string()
        )
        .join(Integration, Integration.id == ProviderRecord.integration_id)
        .where(Integration.is_active.is_(True), ProviderRecord.actor.is_not(None))
        .distinct()
    ).all()

    actors = {}
    for source_id, provider, actor, assignee, author in observed:
        value = actor if provider in {"jira", "slack"} else actor.lower()
        name = assignee if provider == "jira" else author
        names = actors.setdefault((source_id, value), set())
        if name:
            names.add(name)

    # Calendar attendees may never have organised a meeting themselves.
    for source_id, details in db.execute(
        select(ProviderRecord.integration_id, ProviderRecord.details)
        .join(Integration, Integration.id == ProviderRecord.integration_id)
        .where(Integration.is_active.is_(True), ProviderRecord.kind == "calendar_event")
    ):
        for attendee in details.get("attendees", []):
            email = attendee.get("email")
            if email:
                actors.setdefault((source_id, email.lower()), set())

    return {
        "resources": [
            {
                "id": record.id,
                "integration_id": integration.id,
                "organisation_id": integration.organisation_id,
                "provider": integration.provider,
                "resource_key": record.resource_key,
                "title": record.title
            }
            for record, integration in resources
        ],
        "integrations": [
            {
                "id": item.id,
                "organisation_id": item.organisation_id,
                "provider": item.provider,
                "account": item.configuration["account"]
            }
            for item in integrations
        ],
        "mappings": [
            {
                "id": item.id,
                "team_id": item.team_id,
                "integration_id": item.integration_id,
                "resource_key": item.resource_key
            }
            for item in mappings
        ],
        "identities": [
            {
                "id": item.id,
                "user_id": item.user_id,
                "integration_id": item.integration_id,
                "external_actor": item.external_actor,
                "observed": (item.integration_id, item.external_actor) in actors
            }
            for item in identities
        ],
        "actors": [
            {
                "integration_id": integration_id,
                "external_actor": actor,
                "label": " / ".join(sorted(names)) or actor
            }
            for (integration_id, actor), names in sorted(actors.items())
        ]
    }


@router.post("/resources", status_code=201)
def assign_resource(
    payload: ResourceRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):

    team = db.get(Team, payload.team_id)
    record = db.get(ProviderRecord, payload.record_id)

    if not team or not record:
        raise HTTPException(404, "Team or resource not found")

    integration = db.get(Integration, record.integration_id)

    if (
        not integration
        or not integration.is_active
        or record.kind not in RESOURCE_KINDS
    ):
        raise HTTPException(400, "Invalid resource")

    if team.organisation_id != integration.organisation_id:
        raise HTTPException(403, "Cross-organisation mapping denied")

    db.add(
        TeamResourceAccess(
            organisation_id=team.organisation_id,
            team_id=team.id,
            integration_id=integration.id,
            resource_key=record.resource_key
        )
    )

    record_audit(db, admin, "assign_resource", "team_resource", f"{team.id}:{integration.id}:{record.resource_key}", team.organisation_id, {"provider": integration.provider})

    save(db)

    return {"message": "Resource assigned"}


@router.post("/identities", status_code=201)
def assign_identity(
    payload: IdentityRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):

    integration = db.get(
        Integration, payload.integration_id
    )

    if not integration or not integration.is_active:
        raise HTTPException(404, "Active integration not found")

    membership = db.get(
        OrganisationMembership,
        (payload.user_id, integration.organisation_id)
    )

    if not membership:
        raise HTTPException(
            403, "User belongs to a different organisation"
        )

    actor = payload.external_actor.strip()

    if not actor:
        raise HTTPException(422, "Identity required")

    if integration.provider in {"github", "calendar", "teams"}:
        actor = actor.lower()

    db.add(
        ExternalIdentity(
            organisation_id=integration.organisation_id,
            integration_id=integration.id,
            user_id=payload.user_id,
            external_actor=actor
        )
    )

    record_audit(db, admin, "assign_identity", "external_identity", f"{payload.user_id}:{integration.id}", integration.organisation_id, {"provider": integration.provider, "external_actor": actor})

    save(db)

    return {"message": "Identity assigned"}


@router.delete("/resources/{mapping_id}")
def remove_resource(
    mapping_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):

    mapping = db.get(TeamResourceAccess, mapping_id)

    if not mapping:
        raise HTTPException(404, "Mapping not found")

    record_audit(db, admin, "remove_resource", "team_resource", mapping_id, mapping.organisation_id, {"resource_key": mapping.resource_key})
    db.delete(mapping)
    db.commit()

    return {"message": "Resource access removed"}


@router.patch("/resources/{mapping_id}")
def edit_resource(mapping_id: int, payload: ResourceRequest, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    mapping = db.get(TeamResourceAccess, mapping_id)
    if not mapping:
        raise HTTPException(404, "Mapping not found")
    db.delete(mapping)
    db.flush()
    return assign_resource(payload, admin, db)


@router.patch("/identities/{mapping_id}")
def edit_identity(mapping_id: int, payload: IdentityRequest, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    mapping = db.get(ExternalIdentity, mapping_id)
    if not mapping:
        raise HTTPException(404, "Identity not found")
    db.delete(mapping)
    db.flush()
    return assign_identity(payload, admin, db)


@router.delete("/identities/{mapping_id}")
def remove_identity(
    mapping_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):

    mapping = db.get(ExternalIdentity, mapping_id)

    if not mapping:
        raise HTTPException(404, "Identity not found")

    record_audit(db, admin, "remove_identity", "external_identity", mapping_id, mapping.organisation_id, {"external_actor": mapping.external_actor})
    db.delete(mapping)
    db.commit()

    return {"message": "Identity removed"}
