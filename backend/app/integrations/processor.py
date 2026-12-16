from datetime import datetime, timezone
import html
import re


def parse_date(value):

    if not value:
        return None

    result = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if result.tzinfo is None:
        result = result.replace(tzinfo=timezone.utc)

    return result


def normalise(raw, integration):

    p = raw.payload

    result = {
        "integration_id": raw.integration_id,
        "kind": raw.kind,
        "resource_key": raw.resource_key,
        "external_id": raw.external_id,
        "title": raw.external_id,
        "status": None,
        "actor": None,
        "external_url": None,
        "occurred_at": None,
        "details": {}
    }

    if raw.kind == "github_repo":

        result.update(
            title=p["name"],
            external_url=p.get("html_url"),
            details={
                "full_name": p["full_name"],
                "private": p.get("private"),
                "default_branch": p.get("default_branch")
            }
        )

    elif raw.kind == "github_branch":

        result.update(
            title=p["name"],
            details={
                "sha": p["commit"]["sha"],
                "protected": p.get("protected", False)
            }
        )

    elif raw.kind == "github_commit":

        commit = p["commit"]
        signature = commit.get("author") or {}

        author = p.get("author") or {}

        result.update(
            resource_key=raw.resource_key.split(
                ":branch:", 1
            )[0],
            title=commit["message"],
            actor=author.get("login"),
            external_url=p.get("html_url"),
            occurred_at=parse_date(signature.get("date")),
            details={
                "sha": p["sha"],
                "author_name": signature.get("name"),
                "branches": [
                    raw.resource_key.split(":branch:", 1)[1]
                ]
            }
        )

    elif raw.kind == "github_pr":

        result.update(
            title=p["title"],
            status="merged" if p.get("merged_at") else p["state"],
            actor=(p.get("user") or {}).get("login"),
            external_url=p.get("html_url"),
            occurred_at=parse_date(p.get("created_at")),
            details={
                "number": p["number"],
                "draft": p.get("draft", False),
                "review_requested": bool(
                    p.get("requested_reviewers") or p.get("requested_teams")
                ),
                "source_branch": p["head"]["ref"],
                "target_branch": p["base"]["ref"],
                "merged_at": p.get("merged_at")
            }
        )

    elif raw.kind in {"jira_project", "jira_board"}:

        result.update(
            title=p["name"],
            details={
                "key": p.get("key"),
                "type": p.get("type"),
                "location": p.get("location")
            }
        )

    elif raw.kind == "jira_issue":

        fields = p["fields"]

        assignee = fields.get("assignee") or {}
        status = fields.get("status") or {}

        site = integration.configuration["account"]

        result.update(
            title=fields["summary"],
            status=status.get("name"),
            actor=assignee.get("accountId"),
            external_url=f"{site}/browse/{p['key']}",
            occurred_at=parse_date(fields.get("created")),
            details={
                "key": p["key"],
                "status_category": (status.get("statusCategory") or {}).get("key"),
                "priority": (
                    fields.get("priority") or {}
                ).get("name"),
                "assignee": assignee.get("displayName"),
                "due_date": fields.get("duedate"),
                "updated": fields.get("updated"),
                "issue_type": (
                    fields.get("issuetype") or {}
                ).get("name")
            }
        )

    elif raw.kind == "calendar_resource":

        result.update(
            title=p.get("summary") or raw.external_id,
            details={
                "timezone": p.get("timeZone")
            }
        )

    elif raw.kind == "calendar_event":

        start = p.get("start") or {}
        end = p.get("end") or {}

        result.update(
            title=p.get("summary") or "Untitled event",
            status=p.get("status"),
            actor=(p.get("organizer") or {}).get("email"),
            external_url=p.get("htmlLink"),
            occurred_at=parse_date(
                start.get("dateTime") or start.get("date")
            ),
            details={
                "start": start,
                "end": end,
                "all_day": "date" in start,
                "attendees": [
                    {
                        "email": a.get("email"),
                        "response": a.get("responseStatus")
                    }
                    for a in p.get("attendees", [])
                ]
            }
        )

    elif raw.kind == "slack_channel":
        result.update(title=p.get("name") or raw.external_id, details={"is_private": p.get("is_private", False)})

    elif raw.kind == "slack_message":
        text = p.get("text") or ""
        result.update(
            title=text[:5000] or "Slack message",
            actor=p.get("user"),
            external_url=f"https://app.slack.com/client/{integration.configuration['account']}/{p.get('channel')}/p{str(p.get('ts', '')).replace('.', '')}",
            occurred_at=datetime.fromtimestamp(float(p["ts"]), tz=timezone.utc) if p.get("ts") else None,
            details={"author_name": p.get("author_name"), "channel_name": p.get("channel_name"), "thread_ts": p.get("thread_ts")},
        )

    elif raw.kind in {"teams_team", "teams_channel"}:
        result.update(title=p.get("displayName") or p.get("name") or raw.external_id, details={"description": p.get("description")})

    elif raw.kind == "teams_message":
        sender = ((p.get("from") or {}).get("user") or {})
        body = ((p.get("body") or {}).get("content") or "")
        text = html.unescape(re.sub(r"<[^>]+>", " ", body))
        result.update(
            title=(p.get("subject") or text).strip()[:5000] or "Teams message",
            actor=sender.get("id"),
            external_url=p.get("webUrl"),
            occurred_at=parse_date(p.get("createdDateTime")),
            details={"author_name": sender.get("displayName"), "channel_id": raw.resource_key.rsplit(":", 1)[-1], "importance": p.get("importance")},
        )

    else:
        raise ValueError("Unsupported record type")

    return result


def process_records(raw_rows, integration):

    unique = {}

    board_membership = {}

    for raw in raw_rows:

        # Collect board-to-issue relationships
        if raw.kind == "jira_board_issue":

            key = (
                raw.integration_id,
                str(raw.external_id)
            )

            board_id = raw.resource_key.split(":", 1)[1]

            board_membership.setdefault(
                key, set()
            ).add(board_id)

            continue

        data = normalise(raw, integration)

        key = (
            data["kind"],
            data["resource_key"],
            data["external_id"]
        )

        # Avoid duplicate GitHub commits
        if key in unique and data["kind"] == "github_commit":

            old = unique[key]["details"]["branches"]

            new = data["details"]["branches"]

            unique[key]["details"]["branches"] = sorted(
                set(old + new)
            )

        else:

            unique[key] = data

    # Attach board IDs to existing Jira issues
    for data in unique.values():

        if data["kind"] == "jira_issue":

            key = (
                data["integration_id"],
                str(data["external_id"])
            )

            data["details"]["board_ids"] = sorted(
                board_membership.get(key, set())
            )

    return list(unique.values())
