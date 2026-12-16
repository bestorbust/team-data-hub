from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, and_
from sqlalchemy.orm import Session, aliased

from app.database import get_db
from app.auth.security import get_current_user
from app.services.access import accessible_records

from app.models import (
    User,
    Organisation,
    Team,
    TeamMembership,
    ProviderRecord,
    Integration
)


router = APIRouter(
    prefix="/api/workspace",
    tags=["Workspace"]
)


RESOURCE_KINDS = (
    "github_repo",
    "jira_project",
    "calendar_resource"
)


def scoped_query(db, user, team_id=None):

    resource = aliased(ProviderRecord)

    query = (
        accessible_records(db, user, team_id)
        .join(
            Organisation,
            Organisation.id == Integration.organisation_id
        )
        .outerjoin(
            resource,
            and_(
                resource.integration_id == Integration.id,
                resource.resource_key == ProviderRecord.resource_key,
                resource.kind.in_(RESOURCE_KINDS)
            )
        )
    )

    return query, resource


@router.get("/options")
def workspace_options(
    team_id: int | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    team_query = (
        select(Team, Organisation.name)
        .join(
            Organisation,
            Organisation.id == Team.organisation_id
        )
    )

    if user.platform_role != "admin":

        team_query = team_query.join(
            TeamMembership,
            TeamMembership.team_id == Team.id
        ).where(
            TeamMembership.user_id == user.id
        )

    teams = db.execute(
        team_query.order_by(Team.name)
    ).all()

    if user.platform_role == "admin":

        organisations = [
            {"id": org.id, "name": org.name}
            for org in db.scalars(
                select(Organisation).order_by(Organisation.name)
            )
        ]

    else:

        organisations = list({
            team.organisation_id: {
                "id": team.organisation_id,
                "name": org_name
            }
            for team, org_name in teams
        }.values())

    query, resource = scoped_query(db, user, team_id)

    rows = db.execute(
        query.with_only_columns(
            Integration.id,
            Integration.organisation_id,
            Integration.provider,
            ProviderRecord.resource_key,
            resource.title
        ).distinct()
    ).all()

    return {
        "organisations": organisations,

        "teams": [
            {
                "id": team.id,
                "name": team.name,
                "organisation_id": team.organisation_id,
                "organisation_name": org_name
            }
            for team, org_name in teams
        ],

        "resources": [
            {
                "integration_id": row[0],
                "organisation_id": row[1],
                "provider": row[2],
                "resource_key": row[3],
                "title": row[4] or row[3]
            }
            for row in rows
        ]
    }


@router.get("/records")
def list_records(
    provider: str | None = None,
    team_id: int | None = None,
    organisation_id: int | None = None,
    integration_id: int | None = None,
    resource_key: str | None = None,
    kind: str | None = None,
    search: str = Query("", max_length=150),
    offset: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    query, resource = scoped_query(db, user, team_id)

    filters = [
        (Integration.provider, provider),
        (Integration.organisation_id, organisation_id),
        (Integration.id, integration_id),
        (ProviderRecord.resource_key, resource_key),
        (ProviderRecord.kind, kind)
    ]

    for column, value in filters:

        if value is not None:
            query = query.where(column == value)

    if search.strip():

        query = query.where(
            ProviderRecord.title.icontains(
                search.strip(),
                autoescape=True
            )
        )

    scoped = query.with_only_columns(
        ProviderRecord.kind
    ).subquery()

    counts = dict(
        db.execute(
            select(
                scoped.c.kind,
                func.count()
            ).group_by(scoped.c.kind)
        ).all()
    )

    rows = db.execute(
        query.add_columns(
            Organisation.name,
            resource.title
        )
        .order_by(
            ProviderRecord.occurred_at.desc().nulls_last(),
            ProviderRecord.id.desc()
        )
        .offset(offset)
        .limit(limit + 1)
    ).all()

    return {
        "counts": counts,
        "total": sum(counts.values()),
        "has_more": len(rows) > limit,

        "items": [
            {
                "id": record.id,
                "integration_id": integration.id,
                "organisation_id": integration.organisation_id,
                "organisation_name": org_name,
                "provider": integration.provider,
                "kind": record.kind,
                "resource_key": record.resource_key,
                "resource_name": resource_name or record.resource_key,
                "title": record.title,
                "status": record.status,

                "actor": (
                    record.details.get("assignee")
                    or record.details.get("author_name")
                    or record.actor
                ),

                "occurred_at": record.occurred_at,
                "external_url": record.external_url,

                "details": {
                    key: record.details[key]
                    for key in (
                        "key",
                        "priority",
                        "assignee",
                        "due_date",
                        "issue_type",
                        "updated",
                        "branches",
                        "sha",
                        "number",
                        "source_branch",
                        "target_branch",
                        "merged_at",
                        "start",
                        "end",
                        "all_day"
                    )
                    if key in record.details
                }
            }

            for record, integration, org_name, resource_name
            in rows[:limit]
        ]
    }