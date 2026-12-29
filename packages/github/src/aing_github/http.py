"""Requests to GitHub, with every failure turned into GitHubError."""

import time
from typing import Any

import httpx

from .models import GitHubError


def send(client: httpx.Client, method: str, url: str, **options: Any) -> httpx.Response:
    where = f"{method} {httpx.URL(url).path}"
    try:
        response = client.request(method, url, follow_redirects=False, **options)
    except (httpx.HTTPError, ValueError) as error:
        # The original text may quote request headers, so it is dropped.
        raise GitHubError(0, f"No answer for {where}: {type(error).__name__}") from None
    if response.is_success:
        return response
    if _is_rate_limited(response):
        raise GitHubError(429, f"Rate limit reached at {where}", _retry_after(response))
    raise GitHubError(response.status_code, f"GitHub answered {response.status_code} to {where}")


def read_json(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        raise GitHubError(0, f"GitHub sent no JSON for {response.url.path}") from None


def _is_rate_limited(response: httpx.Response) -> bool:
    if response.status_code != 403:
        return response.status_code == 429
    headers = response.headers
    return headers.get("x-ratelimit-remaining") == "0" or "retry-after" in headers


def _retry_after(response: httpx.Response) -> int | None:
    headers = response.headers
    if (value := headers.get("retry-after", "")).isdigit():
        return int(value)
    if (reset := headers.get("x-ratelimit-reset", "")).isdigit():
        return max(0, int(reset) - int(time.time()))
    return None
