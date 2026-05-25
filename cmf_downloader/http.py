from __future__ import annotations

from typing import Dict, Optional, Tuple

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .config import USER_AGENT

_RETRY_STATUS = (429, 500, 502, 503, 504)


def make_session(
    headers: Optional[Dict[str, str]] = None,
    retries: int = 3,
    backoff: float = 1.0,
) -> requests.Session:
    """Return a requests.Session with retry-on-transient-error and a sensible User-Agent."""
    session = requests.Session()

    retry = Retry(
        total=retries,
        backoff_factor=backoff,
        status_forcelist=list(_RETRY_STATUS),
        allowed_methods=["GET", "POST"],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)

    session.headers["User-Agent"] = USER_AGENT
    if headers:
        session.headers.update(headers)

    return session
