from sqlalchemy import (
    select, exists, and_, or_, func, cast
)
from sqlalchemy.dialects.postgresql import JSONB

from app.models import (
    ProviderRecord,
    Integration,
    TeamMembership,
    TeamResourceAccess,
    ExternalIdentity
)


ACTIVITY_KINDS = (
    "github_commit",
    "github_pr",
    "jira_issue",
    "calendar_event",
    "slack_message",
    "teams_message"
)


def personal_identity_match(db, user_id):

    actor = ExternalIdentity.external_actor

    direct_match = or_(

        and_(
            Integration.provider == "jira",
            ProviderRecord.actor == actor
        ),

        and_(
            Integration.provider.in_(["github", "calendar", "teams"]),
            func.lower(ProviderRecord.actor) == actor
        ),

        and_(Integration.provider == "slack", ProviderRecord.actor == actor)
    )

    # Calendar attendees can also see their own meetings.
    if db.get_bind().dialect.name == "postgresql":

        attendee = func.jsonb_array_elements(
            cast(ProviderRecord.details, JSONB)["attendees"]
        ).table_valued(
            "value",
            joins_implicitly=True
        ).render_derived(name="attendee")

        attendee_email = cast(
            attendee.c.value, JSONB
        )["email"].astext

    else:

        # SQLite support for isolated automated tests.
        attendee = func.json_each(
            ProviderRecord.details,
            "$.attendees"
        ).table_valued(
            "value",
            joins_implicitly=True
        )

        attendee_email = func.json_extract(
            attendee.c.value, "$.email"
        )

    attendee_match = exists(
        select(1)
        .select_from(attendee)
        .where(func.lower(attendee_email) == actor)
        .correlate(ProviderRecord, ExternalIdentity)
    )

    return exists(
        select(1)
        .select_from(ExternalIdentity)
        .where(
            ExternalIdentity.user_id == user_id,
            ExternalIdentity.integration_id == Integration.id,
            ExternalIdentity.organisation_id
            == Integration.organisation_id,

            or_(
                direct_match,
                and_(
                    ProviderRecord.kind == "calendar_event",
                    attendee_match
                )
            )
        )
        .correlate(ProviderRecord, Integration)
    )


def accessible_records(db, user, team_id=None):

    query = (
        select(ProviderRecord, Integration)
        .join(
            Integration,
            Integration.id == ProviderRecord.integration_id
        )
        .where(
            Integration.is_active.is_(True),
            ProviderRecord.kind.in_(ACTIVITY_KINDS)
        )
    )

    resource_conditions = [
        TeamResourceAccess.integration_id == Integration.id,
        TeamResourceAccess.organisation_id
        == Integration.organisation_id,
        TeamResourceAccess.resource_key
        == ProviderRecord.resource_key
    ]

    if team_id is not None:

        resource_conditions.append(
            TeamResourceAccess.team_id == team_id
        )

    # Platform-wide access.
    if user.platform_role == "admin":

        if team_id is not None:

            query = query.where(
                exists(
                    select(1)
                    .select_from(TeamResourceAccess)
                    .where(*resource_conditions)
                    .correlate(ProviderRecord, Integration)
                )
            )

        return query

    # Manager or Member access requires a valid team mapping.
    team_access = exists(
        select(1)
        .select_from(TeamResourceAccess)
        .join(
            TeamMembership,
            and_(
                TeamMembership.team_id
                == TeamResourceAccess.team_id,

                TeamMembership.organisation_id
                == TeamResourceAccess.organisation_id
            )
        )
        .where(
            *resource_conditions,
            TeamMembership.user_id == user.id,

            or_(
                TeamMembership.role_id == "manager",

                and_(
                    TeamMembership.role_id == "member",
                    personal_identity_match(db, user.id)
                )
            )
        )
        .correlate(ProviderRecord, Integration)
    )

    return query.where(team_access)
