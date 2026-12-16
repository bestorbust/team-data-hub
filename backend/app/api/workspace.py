import csv
import io
import re
from pydantic import BaseModel, Field

from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func, and_
from sqlalchemy.orm import Session, aliased

from app.database import get_db
from app.auth.security import get_current_user
from app.services.access import accessible_records
from app.services.insights import team_insights, public_item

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


RESOURCE_KINDS = (
    "github_repo",
    "jira_project",
    "calendar_resource",
    "slack_channel",
    "teams_team",
    "teams_channel"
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
    """Answer common workplace questions using only records visible to the caller."""
    report = team_insights(db, user, payload.team_id)
    question = payload.question.casefold()
    if any(word in question for word in ("overdue", "late", "past due")):
        section = report["overdue"]
        label = "overdue issue"
    elif any(word in question for word in ("meeting", "calendar", "agenda", "deadline", "due")):
        section = report["agenda"]
        label = "agenda item"
    elif any(word in question for word in ("pull request", "review", "pr")):
        section = report["pending"]
        label = "long-open pull request"
    else:
        terms = {word for word in re.findall(r"[a-z0-9_-]{3,}", question) if word not in {"what", "which", "show", "tell", "about", "team", "please"}}
        query = accessible_records(db, user, payload.team_id).with_only_columns(ProviderRecord).order_by(ProviderRecord.occurred_at.desc().nulls_last()).limit(500)
        matched = []
        for row in db.scalars(query):
            haystack = (row.title + " " + str(row.details.get("key", ""))).casefold()
            score = sum(term in haystack for term in terms)
            if score:
                matched.append((score, row))
        matched.sort(key=lambda pair: (-pair[0], -(pair[1].id or 0)))
        items = [{**public_item(row), "reason": "Matched your search terms"} for _, row in matched[:5]]
        return {"answer": f"I found {len(matched)} matching authorised record(s)." if items else "I could not find a matching authorised record in this team.", "items": items, "as_of": report["as_of"]}
    return {
        "answer": f"There are {section['total']} {label}(s) in the authorised team view.",
        "items": section["items"][:5],
        "as_of": report["as_of"],
    }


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
    query, resource = scoped_query(db, user, team_id)
    query = apply_scope(query, provider, organisation_id, integration_id, resource_key, kind)
    query = apply_filters(query, db.get_bind().dialect.name, branch=branch, board=board,
                          status=status, priority=priority, assignee=assignee,
                          issue_type=issue_type, date_from=date_from, date_to=date_to,
                          upcoming=upcoming)
    if search.strip():
        query = query.where(ProviderRecord.title.icontains(search.strip(), autoescape=True))
    rows = db.execute(query.add_columns(Organisation.name, resource.title).order_by(
        ProviderRecord.occurred_at.desc().nulls_last(), ProviderRecord.id.desc()
    ).limit(20001)).all()
    if len(rows) > 20000:
        raise HTTPException(413, "Narrow the filters to export at most 20,000 records")

    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["organisation", "provider", "type", "resource", "title", "status", "actor", "occurred_at", "url"])
    for record, integration, _organisation, _resource in rows:
        values = [_organisation, integration.provider, record.kind,
                  _resource or record.resource_key, record.title, record.status, record.actor,
                  record.occurred_at.isoformat() if record.occurred_at else "", record.external_url]
        # Prevent spreadsheet formula execution for exported untrusted provider text.
        def safe_cell(value):
            if isinstance(value, str):
                first = value.lstrip(" \t\r\n")[:1]
                if first and first in "=+-@":
                    return "'" + value
            return value
        writer.writerow([safe_cell(value) for value in values])
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=datahub-activity.csv", "Cache-Control": "no-store"},
    )
