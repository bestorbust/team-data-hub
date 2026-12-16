from app.integrations.github import GitHubProvider
from app.integrations.jira import JiraProvider
from app.integrations.calendar import CalendarProvider
from app.integrations.collaboration import SlackProvider, TeamsProvider


PROVIDERS = {
    "github": GitHubProvider,
    "jira": JiraProvider,
    "calendar": CalendarProvider,
    "slack": SlackProvider,
    "teams": TeamsProvider
}


def get_provider(provider_type, configuration, token=None):

    provider_class = PROVIDERS[provider_type]

    return provider_class(
        configuration,
        token
    )
