from app.integrations.base import BaseProvider, ProviderError


class JiraProvider(BaseProvider):

    def base_url(self):
        cloud_id = self.config["cloud_id"]

        return (
            f"https://api.atlassian.com/ex/jira/{cloud_id}"
        )

    def authentication(self):
        return (
            self.config["email"],
            self.token
        )

    def probe(self):

        tenant = self.get(
            f'{self.config["account"]}/_edge/tenant_info'
        )

        if tenant.get("cloudId") != self.config["cloud_id"]:
            raise ProviderError(
                "Jira site and Cloud ID do not match"
            )

        projects = self.get(
            f"{self.base_url()}/rest/api/3/project/search",
            auth=self.authentication(),
            params={"maxResults": 1}
        )

        boards = self.get(
            f"{self.base_url()}/rest/agile/1.0/board",
            auth=self.authentication(),
            params={"maxResults": 1}
        )

        return {
            "message": "Jira connection verified",
            "resource_visible": bool(
                projects.get("values") or boards.get("values")
            )
        }