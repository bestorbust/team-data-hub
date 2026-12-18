"""Team-level rules over records already authorised for the signed-in user."""

import re
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from app.models import Integration, ProviderRecord
from app.services.access import accessible_records


KEY = re.compile(r"(?<![A-Z0-9_])[A-Z][A-Z0-9_]{0,49}-[1-9][0-9]{0,18}(?![A-Z0-9_])", re.I | re.ASCII)
PR_DAYS = 7
MEETING_DAYS = 7
MAX_ITEMS = 12


def utc(value):
    if value is None:
        return None
    if value.tzinfo is None:  # SQLite stores UTC as naive datetimes.
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def due_date(value):
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        return None


def references(row):
    text = row.title
    if row.kind == "github_pr":
        text += " " + (row.details.get("source_branch") or "")
    return {match.group().upper() for match in KEY.finditer(text)}


def public_item(row):
    # Keep raw payloads, attendee lists and provider account IDs out of this view.
    return {
        "id": row.id,
        "kind": row.kind,
        "title": row.title.strip().split("\n", 1)[0][:240] or "Untitled activity",
        "status": row.status,
        "url": row.external_url,
        "key": row.details.get("key"),
        "number": row.details.get("number"),
        "occurred_at": utc(row.occurred_at),
    }


def section(items, serialize):
    return {"total": len(items), "items": [serialize(*pair) for pair in items[:MAX_ITEMS]]}


def team_insights(db, user, team_id, now=None):
    now = now or datetime.now(timezone.utc)
    # One team per request prevents links between identically named projects.
    query = accessible_records(db, user, team_id).with_only_columns(
        ProviderRecord, Integration.provider, Integration.last_synced_at,
        Integration.status.label("sync_status")
    ).order_by(ProviderRecord.occurred_at.desc().nulls_last(), ProviderRecord.id.desc())

    issues = defaultdict(list)
    sources = {}
    activity = []
    overdue = []
    pending = []
    meetings = []
    due_soon = []
    linked = []
    unclassified = 0
    for row, provider, synced, state in db.execute(query):
        sources[row.integration_id] = {
            "provider": provider, "last_synced_at": utc(synced),
            "failed": state.endswith("_failed") or state == "failed",
        }
        if row.kind != "jira_issue":
            activity.append(row)
            continue
        key = row.details.get("key") or ""
        if KEY.fullmatch(key):
            issues[key.upper()].append(row)
        due = due_date(row.details.get("due_date"))
        if due and due < now.date():
            category = row.details.get("status_category")
            if category in {"new", "indeterminate"}:
                overdue.append((due, row))
            elif category != "done":
                unclassified += 1
        elif due and row.details.get("status_category") != "done" and now.date() <= due <= (now + timedelta(days=MEETING_DAYS)).date():
            due_soon.append((due, row))

    changes = defaultdict(list)
    for row in activity:
        when = utc(row.occurred_at)
        if row.kind == "calendar_event" and (
            not when or not now <= when < now + timedelta(days=MEETING_DAYS)
            or row.status == "cancelled"
        ):
            continue
        # Different Jira sites can share a key even within one team.
        matches = [issues[key][0] for key in sorted(references(row)) if len(issues.get(key, ())) == 1]
        if row.kind in {"github_pr", "github_commit", "slack_message", "teams_message"}:
            for issue in matches:
                changes[issue.id].append(row)
            if matches:
                linked.append((row, matches))
            if (row.kind == "github_pr" and row.status == "open"
                    and not row.details.get("draft") and when
                    and when <= now - timedelta(days=PR_DAYS)):
                pending.append((row, matches))
        elif row.kind == "calendar_event":
            meetings.append((row, matches))

    def with_links(row, related):
        return {
            **public_item(row), "related_count": len(related),
            "related": [public_item(item) for item in related[:5]],
        }

    def overdue_item(due, row):
        return {
            **with_links(row, changes[row.id]), "due": due,
            "days": (now.date() - due).days,
        }

    def pending_item(row, matches):
        return {
            **with_links(row, matches), "days": (now - utc(row.occurred_at)).days,
            "review_requested": bool(row.details.get("review_requested")),
        }

    overdue.sort(key=lambda pair: pair[0])
    pending.reverse()
    meetings.reverse()
    agenda = [
        {**public_item(row), "agenda_date": utc(row.occurred_at), "category": "Meeting"}
        for row, _matches in meetings
    ] + [
        {**public_item(row), "agenda_date": due, "category": "Task deadline"}
        for due, row in due_soon
    ]
    agenda.sort(key=lambda item: (str(item["agenda_date"]), item["title"].casefold()))
    return {
        "as_of": now,
        "pr_days": PR_DAYS,
        "meeting_days": MEETING_DAYS,
        "sources": sorted(sources.values(), key=lambda x: x["provider"]),
        "unclassified": unclassified,
        "overdue": section(overdue, overdue_item),
        "pending": section(pending, pending_item),
        "meetings": section(meetings, with_links),
        "agenda": {"total": len(agenda), "items": agenda[:MAX_ITEMS]},
        "linked": section(linked, with_links),
    }
