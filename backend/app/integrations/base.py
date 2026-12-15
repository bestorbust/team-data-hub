from abc import ABC, abstractmethod

import httpx


class ProviderError(Exception):
    pass


class BaseProvider(ABC):

    def __init__(self, configuration: dict, token=None):
        self.config = configuration
        self.token = token

    def get(self, url, headers=None, params=None, auth=None):

        try:
            with httpx.Client(
                timeout=20,
                follow_redirects=False
            ) as client:

                response = client.get(
                    url,
                    headers=headers,
                    params=params,
                    auth=auth
                )

                response.raise_for_status()

                return response.json()

        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code

            raise ProviderError(
                f"Provider returned HTTP {status}"
            ) from None

        except (httpx.RequestError, ValueError):
            raise ProviderError(
                "Provider request failed"
            ) from None

    @abstractmethod
    def probe(self):
        """Verify provider connectivity."""
        pass