import csv
import io

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Organisation, ProviderRecord
from app.services.workspace_filters import apply_filters, apply_scope
from app.services.workspace_query import scoped_query


MAX_EXPORT_ROWS = 20_000
CSV_COLUMNS = ("organisation", "provider", "type", "resource", "title", "status", "actor", "occurred_at", "url")


def safe_csv_cell(value):
    if isinstance(value, str):
        first = value.lstrip(" \t\r\n")[:1]
        if first and first in "=+-@":
            return "'" + value
    return value


def export_authorized_records(db: Session, user, filters: dict):
    query, resource = scoped_query(db, user, filters.get("team_id"))
    query = apply_scope(
        query,
        filters.get("provider"),
        filters.get("organisation_id"),
        filters.get("integration_id"),
        filters.get("resource_key"),
        filters.get("kind"),
    )
    query = apply_filters(
        query,
        db.get_bind().dialect.name,
        branch=filters.get("branch"),
        board=filters.get("board"),
        status=filters.get("status"),
        priority=filters.get("priority"),
        assignee=filters.get("assignee"),
        issue_type=filters.get("issue_type"),
        date_from=filters.get("date_from"),
        date_to=filters.get("date_to"),
        upcoming=filters.get("upcoming", False),
    )
    search = (filters.get("search") or "").strip()
    if search:
        query = query.where(ProviderRecord.title.icontains(search, autoescape=True))

    rows = db.execute(
        query.add_columns(Organisation.name, resource.title)
        .order_by(ProviderRecord.occurred_at.desc().nulls_last(), ProviderRecord.id.desc())
        .limit(MAX_EXPORT_ROWS + 1)
    ).all()
    if len(rows) > MAX_EXPORT_ROWS:
        raise HTTPException(413, "Narrow the filters to export at most 20,000 records")

    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(CSV_COLUMNS)
    for record, integration, organisation, resource_name in rows:
        values = (
            organisation, integration.provider, record.kind,
            resource_name or record.resource_key, record.title, record.status,
            record.actor, record.occurred_at.isoformat() if record.occurred_at else "",
            record.external_url,
        )
        writer.writerow([safe_csv_cell(value) for value in values])
    return output.getvalue()
