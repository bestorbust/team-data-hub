from pydantic import BaseModel, Field

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth.security import get_current_user
from app.services.insights import team_insights
from app.services.assistant import answer_workplace_question
from app.services.workspace_export import export_authorized_records
from app.services.workspace_query import scoped_query

from app.models import (
    User,
    Organisation,
    Team,
    TeamMembership,
    ProviderRecord,
    Integration
)

from datetime import date

from app.services.workspace_filters import (
    apply_scope,
    apply_filters,
    activity_facets,
    activity_summary
)

router = APIRouter(
    prefix="/api/workspace",
    tags=["Workspace"]
)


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

@router.get("/insights")
def insights(
    team_id: int = Query(..., ge=1),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return team_insights(db, user, team_id)


class AssistantQuestion(BaseModel):
    team_id: int = Field(ge=1)
    question: str = Field(min_length=2, max_length=500)


@router.post("/assistant")
def workplace_assistant(payload: AssistantQuestion, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return answer_workplace_question(db, user, payload.team_id, payload.question)


@router.get("/facets")
def workspace_facets(

    provider: str = Query(
        ...,
        pattern="^(github|jira|calendar|slack|teams)$"
    ),

    team_id: int | None = None,

    organisation_id: int | None = None,

    integration_id: int | None = None,

    resource_key: str | None = None,

    kind: str | None = None,

    user: User = Depends(get_current_user),

    db: Session = Depends(get_db)

):

    query, _ = scoped_query(
        db,
        user,
        team_id
    )

    query = apply_scope(
        query,
        provider,
        organisation_id,
        integration_id,
        resource_key,
        kind
    )

    return activity_facets(
        db,
        query,
        provider
    )

@router.get("/records")
def list_records(

    provider: str | None = None,

    team_id: int | None = None,

    organisation_id: int | None = None,

    integration_id: int | None = None,

    resource_key: str | None = None,

    kind: str | None = None,

    branch: str | None = Query(
        None, max_length=255
    ),

    board: str | None = Query(
        None, max_length=60
    ),

    status: str | None = Query(
        None, max_length=150
    ),

    priority: str | None = Query(
        None, max_length=150
    ),

    assignee: str | None = Query(
        None, max_length=255
    ),

    date_from: date | None = None,
    issue_type: str | None = Query(None, max_length=150),

    date_to: date | None = None,

    upcoming: bool = False,

    search: str = Query(
        "", max_length=150
    ),

    offset: int = Query(
        0, ge=0
    ),

    limit: int = Query(
        25, ge=1, le=100
    ),

    user: User = Depends(get_current_user),

    db: Session = Depends(get_db)

):

    # First check what the user is allowed to access
    query, resource = scoped_query(
        db,
        user,
        team_id
    )

    # Apply basic filters
    query = apply_scope(
        query,
        provider,
        organisation_id,
        integration_id,
        resource_key,
        kind
    )

    # Apply advanced filters
    query = apply_filters(
        query,
        db.get_bind().dialect.name,

        branch=branch,

        board=board,

        status=status,

        priority=priority,

        assignee=assignee,
        issue_type=issue_type,

        date_from=date_from,

        date_to=date_to,

        upcoming=upcoming
    )

    # Search
    if search.strip():

        query = query.where(
            ProviderRecord.title.icontains(
                search.strip(),
                autoescape=True
            )
        )

    # Calculate activity counts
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

    summary = activity_summary(
        db,
        query
    )

    # Apply pagination for the activity table
    rows = db.execute(
        query.add_columns(
            Organisation.name,
            resource.title
        )
        .order_by(
            ProviderRecord.occurred_at
            .desc()
            .nulls_last(),

            ProviderRecord.id.desc()
        )
        .offset(offset)
        .limit(limit + 1)
    ).all()

    return {

        "counts": counts,

        "summary": summary,

        "total": sum(counts.values()),

        "has_more": len(rows) > limit,

        "items": [

            {
                "id": record.id,

                "integration_id": integration.id,

                "organisation_id":
                    integration.organisation_id,

                "organisation_name": org_name,

                "provider": integration.provider,

                "kind": record.kind,

                "resource_key": record.resource_key,

                "resource_name":
                    resource_name or record.resource_key,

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
                        "status_category",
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


@router.get("/records/export.csv")
def export_records_csv(
    provider: str | None = Query(None, pattern="^(github|jira|calendar|slack|teams)$"),
    team_id: int | None = None,
    organisation_id: int | None = None,
    integration_id: int | None = None,
    resource_key: str | None = None,
    kind: str | None = None,
    branch: str | None = Query(None, max_length=255),
    board: str | None = Query(None, max_length=60),
    status: str | None = Query(None, max_length=150),
    priority: str | None = Query(None, max_length=150),
    assignee: str | None = Query(None, max_length=255),
    issue_type: str | None = Query(None, max_length=150),
    date_from: date | None = None,
    date_to: date | None = None,
    upcoming: bool = False,
    search: str = Query("", max_length=150),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    content = export_authorized_records(db, user, {
        "provider": provider, "team_id": team_id, "organisation_id": organisation_id,
        "integration_id": integration_id, "resource_key": resource_key, "kind": kind,
        "branch": branch, "board": board, "status": status, "priority": priority,
        "assignee": assignee, "issue_type": issue_type, "date_from": date_from,
        "date_to": date_to, "upcoming": upcoming, "search": search,
    })
    return StreamingResponse(
        iter([content]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=datahub-activity.csv", "Cache-Control": "no-store"},
    )
