from app.integrations.github import GitHubProvider
from app.integrations.jira import JiraProvider
from app.integrations.calendar import CalendarProvider


PROVIDERS = {
    "github": GitHubProvider,
    "jira": JiraProvider,
    "calendar": CalendarProvider
}


def get_provider(provider_type, configuration, token=None):

    provider_class = PROVIDERS[provider_type]

    return provider_class(
        configuration,
        token
    )