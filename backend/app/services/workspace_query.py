from sqlalchemy import and_
from sqlalchemy.orm import aliased

from app.models import Integration, Organisation, ProviderRecord
from app.services.access import accessible_records


RESOURCE_KINDS = (
    "github_repo",
    "jira_project",
    "calendar_resource",
    "slack_channel",
    "teams_team",
    "teams_channel",
)


def scoped_query(db, user, team_id=None):
    resource = aliased(ProviderRecord)
    query = (
        accessible_records(db, user, team_id)
        .join(Organisation, Organisation.id == Integration.organisation_id)
        .outerjoin(
            resource,
            and_(
                resource.integration_id == Integration.id,
                resource.resource_key == ProviderRecord.resource_key,
                resource.kind.in_(RESOURCE_KINDS),
            ),
        )
    )
    return query, resource
