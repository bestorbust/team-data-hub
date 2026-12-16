import httpx

from app.integrations.base import BaseProvider, ProviderError


class SlackProvider(BaseProvider):
    def headers(self):
        return {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json; charset=utf-8"}

    def probe(self):
        result = self.get("https://slack.com/api/auth.test", headers=self.headers())
        if not result.get("ok") or result.get("team_id") != self.config["account"]:
            raise ProviderError("Slack token and workspace do not match")
        return {"message": "Slack connection verified", "resource_visible": True}


class TeamsProvider(BaseProvider):
    def __init__(self, configuration, token=None):
        super().__init__(configuration, token)
        self._access_token = None

    def access_token(self):
        if self._access_token:
            return self._access_token
        tenant = self.config["tenant_id"]
        try:
            response = httpx.post(
                f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token",
                data={
                    "client_id": self.config["client_id"],
                    "client_secret": self.token,
                    "scope": "https://graph.microsoft.com/.default",
                    "grant_type": "client_credentials",
                },
                timeout=20,
                follow_redirects=False,
            )
            response.raise_for_status()
            self._access_token = response.json()["access_token"]
            return self._access_token
        except (httpx.HTTPError, KeyError, ValueError):
            raise ProviderError("Microsoft Graph authentication failed") from None

    def headers(self):
        return {"Authorization": f"Bearer {self.access_token()}", "Accept": "application/json"}

    def probe(self):
        result = self.get("https://graph.microsoft.com/v1.0/teams?$top=1", headers=self.headers())
        if not isinstance(result.get("value"), list):
            raise ProviderError("Unexpected Microsoft Graph response")
        return {"message": "Microsoft Teams connection verified", "resource_visible": bool(result["value"])}
