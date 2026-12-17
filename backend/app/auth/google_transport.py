"""Reuse Google's cacheable public certificates without caching user tokens."""
from threading import local

import cachecontrol
import requests
from google.auth.transport import requests as google_requests

_transport = local()


def google_request(url, method="GET", **kwargs):
    if not hasattr(_transport, "request"):
        session = cachecontrol.CacheControl(requests.Session())
        _transport.request = google_requests.Request(session=session)
    # Bound certificate fetches; the SDK default can otherwise wait minutes.
    kwargs.setdefault("timeout", 5)
    return _transport.request(url=url, method=method, **kwargs)
