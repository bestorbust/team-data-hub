from datetime import datetime, time, timezone

from fastapi import HTTPException

from sqlalchemy import (
    and_,
    cast,
    func,
    or_,
    select,
    true,
    union
)

from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import aliased

from app.models import (
    Integration,
    Organisation,
    ProviderRecord
)


def array_elements(column, key, dialect):

    # PostgreSQL
    if dialect == "postgresql":

        return func.jsonb_array_elements_text(
            cast(column, JSONB)[key]
        ).table_valued(
            "value",
            joins_implicitly=True
        )

    # SQLite for testing
    if dialect == "sqlite":

        return func.json_each(
            column,
            f"$.{key}"
        ).table_valued(
            "key",
            "value",
            joins_implicitly=True
        )

    raise ValueError("Unsupported database dialect")


def array_contains(column, key, value, dialect):

    if dialect == "postgresql":

        return cast(column, JSONB).contains({
            key: [value]
        })

    elements = array_elements(
        column,
        key,
        dialect
    )

    return (
        select(1)
        .select_from(elements)
        .where(elements.c.value == value)
        .exists()
    )


def apply_scope(
    query,
    provider=None,
    organisation_id=None,
    integration_id=None,
    resource_key=None,
    kind=None
):

    filters = (
        (Integration.provider, provider),
        (Integration.organisation_id, organisation_id),
        (Integration.id, integration_id),
        (ProviderRecord.resource_key, resource_key),
        (ProviderRecord.kind, kind)
    )

    for column, value in filters:

        if value is not None:
            query = query.where(column == value)

    return query


def apply_filters(
    query,
    dialect,
    *,
    branch=None,
    board=None,
    status=None,
    priority=None,
    assignee=None,
    issue_type=None,
    date_from=None,
    date_to=None,
    upcoming=False
):

    r = ProviderRecord

    # GitHub branch filter
    if branch:

        query = query.where(
            or_(
                and_(
                    r.kind == "github_commit",
                    array_contains(
                        r.details,
                        "branches",
                        branch,
                        dialect
                    )
                ),
                and_(
                    r.kind == "github_pr",
                    or_(
                        r.details["source_branch"].as_string() == branch,
                        r.details["target_branch"].as_string() == branch
                    )
                )
            )
        )

    # Jira board filter
    if board:

        integration, separator, board_id = board.partition(":")

        if (
            not separator
            or not integration.isascii()
            or not integration.isdigit()
            or not board_id.isascii()
            or not board_id.isdigit()
            or int(integration) <= 0
            or int(integration) > 2147483647
        ):

            raise HTTPException(
                422,
                "Invalid board filter"
            )

        query = query.where(
            Integration.id == int(integration),
            r.kind == "jira_issue",
            array_contains(
                r.details,
                "board_ids",
                board_id,
                dialect
            )
        )

    if status:
        query = query.where(r.status == status)

    if issue_type:
        query = query.where(
            r.kind == "jira_issue",
            r.details["issue_type"].as_string() == issue_type
        )

    if priority:

        query = query.where(
            r.kind == "jira_issue",
            r.details["priority"].as_string() == priority
        )

    if assignee:

        query = query.where(
            r.kind == "jira_issue",
            r.actor == assignee
        )

    # Date validation
    if date_from and date_to and date_from > date_to:

        raise HTTPException(
            422,
            "Start date must not be after end date"
        )

    if date_from:

        query = query.where(
            r.occurred_at >= datetime.combine(
                date_from,
                time.min,
                tzinfo=timezone.utc
            )
        )

    if date_to:

        query = query.where(
            r.occurred_at <= datetime.combine(
                date_to,
                time.max,
                tzinfo=timezone.utc
            )
        )

    # Future calendar events
    if upcoming:

        query = query.where(
            r.kind == "calendar_event",
            r.occurred_at >= datetime.now(timezone.utc)
        )

    return query


def activity_facets(db, query, provider):

    r = ProviderRecord

    dialect = db.get_bind().dialect.name

    scope = query.with_only_columns(
        r.kind,
        r.status,
        r.actor,
        r.details,
        Integration.id.label("integration_id"),
        Organisation.name.label("organisation_name")
    ).subquery()

    def values(statement):

        return sorted({
            value
            for value in db.scalars(statement)
            if value
        })

    result = {
        "statuses": values(
            select(scope.c.status).distinct()
        ),
        "branches": [],
        "boards": [],
        "priorities": [],
        "assignees": [],
        "issue_types": []
    }

    # GitHub dropdown values
    if provider == "github":

        branches = array_elements(
            scope.c.details,
            "branches",
            dialect
        )

        commits = (
            select(
                branches.c.value.label("branch")
            )
            .select_from(
                scope.join(branches, true())
            )
            .where(
                scope.c.kind == "github_commit"
            )
        )

        pr_branches = [
            select(
                scope.c.details[key]
                .as_string()
                .label("branch")
            ).where(
                scope.c.kind == "github_pr"
            )

            for key in (
                "source_branch",
                "target_branch"
            )
        ]

        result["branches"] = values(
            union(commits, *pr_branches)
        )

    # Jira dropdown values
    if provider == "jira":
        result["issue_types"] = values(
            select(scope.c.details["issue_type"].as_string())
            .where(scope.c.kind == "jira_issue").distinct()
        )

        result["priorities"] = values(
            select(
                scope.c.details["priority"].as_string()
            )
            .where(scope.c.kind == "jira_issue")
            .distinct()
        )

        assignees = db.execute(
            select(
                scope.c.actor,
                func.max(
                    scope.c.details["assignee"].as_string()
                )
            )
            .where(
                scope.c.kind == "jira_issue",
                scope.c.actor.is_not(None)
            )
            .group_by(scope.c.actor)
        ).all()

        result["assignees"] = sorted(
            (
                {
                    "value": actor,
                    "label": name or actor
                }

                for actor, name in assignees
            ),

            key=lambda item: item["label"].casefold()
        )

        members = array_elements(
            scope.c.details,
            "board_ids",
            dialect
        )

        board = aliased(ProviderRecord)

        board_rows = db.execute(
            select(
                scope.c.integration_id,
                members.c.value,
                board.title,
                scope.c.organisation_name
            )
            .select_from(
                scope.join(members, true())
            )
            .outerjoin(
                board,
                and_(
                    board.integration_id == scope.c.integration_id,
                    board.kind == "jira_board",
                    board.external_id == members.c.value
                )
            )
            .where(
                scope.c.kind == "jira_issue"
            )
            .distinct()
        ).all()

        result["boards"] = sorted(
            (
                {
                    "value": f"{integration_id}:{board_id}",
                    "label": (
                        f"{org} / "
                        f"{title or ('Board ' + str(board_id))}"
                    )
                }

                for integration_id, board_id, title, org
                in board_rows
            ),

            key=lambda item: item["label"].casefold()
        )

    return result


def activity_summary(db, query):

    r = ProviderRecord

    scope = query.with_only_columns(
        r.kind,
        r.status,
        r.occurred_at,
        r.details["status_category"]
        .as_string()
        .label("category")
    ).subquery()

    rows = db.execute(
        select(
            scope.c.kind,
            scope.c.status,
            scope.c.category,
            func.count(),
            func.count().filter(
                scope.c.occurred_at >= datetime.now(timezone.utc)
            )
        ).group_by(
            scope.c.kind,
            scope.c.status,
            scope.c.category
        )
    ).all()

    statuses = {}

    jira_done = 0
    jira_classified = 0
    upcoming = 0

    for kind, status, category, count, future_count in rows:

        key = (
            kind,
            status or "No status"
        )

        statuses[key] = statuses.get(key, 0) + count

        if kind == "jira_issue":

            if category in {
                "new",
                "indeterminate",
                "done"
            }:
                jira_classified += count

            if category == "done":
                jira_done += count

        if kind == "calendar_event":
            upcoming += future_count

    # Group activity by UTC date
    if db.get_bind().dialect.name == "postgresql":

        day = func.date(
            func.timezone(
                "UTC",
                scope.c.occurred_at
            )
        )

    else:

        day = func.date(
            scope.c.occurred_at
        )

    recent = db.execute(
        select(
            day.label("day"),
            func.count().label("count")
        )
        .where(
            scope.c.occurred_at.is_not(None)
        )
        .group_by(day)
        .order_by(day.desc())
        .limit(30)
    ).all()

    return {
        "status_counts": [
            {
                "kind": kind,
                "status": status,
                "count": count
            }

            for (kind, status), count
            in sorted(statuses.items())
        ],

        "jira_done": jira_done,

        "jira_classified": jira_classified,

        "calendar_upcoming": upcoming,

        "daily_counts": [
            {
                "day": str(day_value),
                "count": count
            }

            for day_value, count
            in reversed(recent)
        ]
    }
