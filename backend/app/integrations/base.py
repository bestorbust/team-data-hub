from abc import ABC, abstractmethod
from time import sleep
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

import httpx


class ProviderError(Exception):
    pass


class BaseProvider(ABC):

    def __init__(self, configuration: dict, token=None):
        self.config = configuration
        self.token = token
        self._client = None

    def __enter__(self):
        self._client = httpx.Client(
            timeout=20,
            follow_redirects=False
        )
        return self

    def __exit__(self, exc_type, exc, traceback):
        if self._client is not None:
            self._client.close()
            self._client = None

    def retry_delay(self, response, attempt):

        retry_after = response.headers.get("Retry-After")

        if retry_after:
            try:
                return max(0, float(retry_after))
            except ValueError:
                try:
                    target = parsedate_to_datetime(retry_after)
                    return max(
                        0,
                        (
                            target - datetime.now(timezone.utc)
                        ).total_seconds()
                    )
                except (ValueError, TypeError):
                    pass

        return 2 ** attempt

    def request(self, client, url, headers, params, auth):

        for attempt in range(3):

            try:
                response = client.get(
                    url,
                    headers=headers,
                    params=params,
                    auth=auth
                )

                if response.status_code in {
                    429, 500, 502, 503, 504
                }:
                    delay = self.retry_delay(
                        response, attempt
                    )

                    if attempt == 2 or delay > 30:
                        raise ProviderError(
                            f"Provider temporarily unavailable "
                            f"(HTTP {response.status_code})"
                        )

                    sleep(delay)
                    continue

                response.raise_for_status()

                return response.json()

            except httpx.HTTPStatusError as exc:
                raise ProviderError(
                    f"Provider returned HTTP "
                    f"{exc.response.status_code}"
                ) from None

            except httpx.RequestError:
                if attempt == 2:
                    raise ProviderError(
                        "Provider network request failed"
                    ) from None

                sleep(2 ** attempt)

            except ValueError:
                raise ProviderError(
                    "Invalid provider response"
                ) from None

        raise ProviderError("Provider request failed")

    def get(self, url, headers=None, params=None, auth=None):

        if self._client is not None:
            return self.request(
                self._client, url,
                headers, params, auth
            )

        with httpx.Client(
            timeout=20,
            follow_redirects=False
        ) as client:
            return self.request(
                client, url,
                headers, params, auth
            )

    @abstractmethod
    def probe(self):
        pass