import os
from urllib.parse import quote

import google.auth
from google.auth import impersonated_credentials
from google.auth.transport.requests import Request
from google.auth.exceptions import GoogleAuthError

from app.integrations.base import BaseProvider, ProviderError
from app.integrations.aws_google_auth import workload_credentials


class CalendarProvider(BaseProvider):

    def access_token(self):

        service_account = os.getenv(
            "CALENDAR_SERVICE_ACCOUNT_EMAIL"
        )

        if not service_account:
            raise ProviderError(
                "Calendar service account not configured"
            )

        try:
            audience = os.getenv("GOOGLE_WORKLOAD_IDENTITY_AUDIENCE")
            if audience:
                source_credentials = workload_credentials(audience)
            else:
                source_credentials, _ = google.auth.default(
                    scopes=["https://www.googleapis.com/auth/cloud-platform"]
                )

            credentials = impersonated_credentials.Credentials(
                source_credentials=source_credentials,
                target_principal=service_account,
                target_scopes=[
                    "https://www.googleapis.com/auth/calendar.readonly"
                ],
                lifetime=3600
            )

            credentials.refresh(Request())

            return credentials.token

        except GoogleAuthError:
            raise ProviderError(
                "Calendar authentication failed"
            ) from None

    def probe(self):

        calendar_id = quote(
            self.config["account"],
            safe=""
        )

        result = self.get(
            "https://www.googleapis.com/calendar/v3/"
            f"calendars/{calendar_id}/events",
            headers={
                "Authorization": f"Bearer {self.access_token()}"
            },
            params={"maxResults": 1}
        )

        if result.get("accessRole") not in {
            "reader", "writer", "owner"
        }:
            raise ProviderError(
                "Calendar event read permission required"
            )

        return {
            "message": "Calendar connection verified",
            "resource_visible": bool(result.get("items"))
        }
