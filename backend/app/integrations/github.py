from app.integrations.base import BaseProvider, ProviderError


class GitHubProvider(BaseProvider):

    BASE_URL = "https://api.github.com"

    def headers(self):
        return {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28"
        }

    def probe(self):

        organisation = self.config["account"]

        # Verify token authentication.
        self.get(
            f"{self.BASE_URL}/user",
            headers=self.headers()
        )

        repositories = self.get(
            f"{self.BASE_URL}/orgs/{organisation}/repos",
            headers=self.headers(),
            params={
                "per_page": 1,
                "type": "all"
            }
        )

        if not isinstance(repositories, list):
            raise ProviderError("Unexpected GitHub response")

        return {
            "message": "GitHub connection verified",
            "resource_visible": bool(repositories)
        }