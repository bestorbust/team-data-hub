import re

from app.services.access import accessible_records
from app.services.insights import public_item, team_insights
from app.models import ProviderRecord


def answer_workplace_question(db, user, team_id, question):
    """Return a concise answer using only records authorized for this user."""
    report = team_insights(db, user, team_id)
    normalized = question.casefold()
    if any(word in normalized for word in ("overdue", "late", "past due")):
        section, label = report["overdue"], "overdue issue"
    elif any(word in normalized for word in ("meeting", "calendar", "agenda", "deadline", "due")):
        section, label = report["agenda"], "agenda item"
    elif any(word in normalized for word in ("pull request", "review", "pr")):
        section, label = report["pending"], "long-open pull request"
    else:
        terms = {
            word for word in re.findall(r"[a-z0-9_-]{3,}", normalized)
            if word not in {"what", "which", "show", "tell", "about", "team", "please"}
        }
        query = (
            accessible_records(db, user, team_id)
            .with_only_columns(ProviderRecord)
            .order_by(ProviderRecord.occurred_at.desc().nulls_last())
            .limit(500)
        )
        matched = []
        for row in db.scalars(query):
            haystack = (row.title + " " + str(row.details.get("key", ""))).casefold()
            score = sum(term in haystack for term in terms)
            if score:
                matched.append((score, row))
        matched.sort(key=lambda pair: (-pair[0], -(pair[1].id or 0)))
        items = [{**public_item(row), "reason": "Matched your search terms"} for _, row in matched[:5]]
        message = f"I found {len(matched)} matching authorised record(s)." if items else "I could not find a matching authorised record in this team."
        return {"answer": message, "items": items, "as_of": report["as_of"]}

    return {
        "answer": f"There are {section['total']} {label}(s) in the authorised team view.",
        "items": section["items"][:5],
        "as_of": report["as_of"],
    }
