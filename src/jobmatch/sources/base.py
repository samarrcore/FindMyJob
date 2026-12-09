"""Abstract base source and polite HTTP client with rate-limiting and retries."""

from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from typing import Any
from urllib.parse import urlparse

import httpx

from jobmatch.normalize import Job

logger = logging.getLogger(__name__)

USER_AGENT = "jobmatch/0.1.0 (personal-job-matcher; Python httpx)"
REQUEST_TIMEOUT_SECONDS = 15.0
HOST_DELAY_SECONDS = 2.0
MAX_RETRIES = 3
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}

_last_request_by_host: dict[str, float] = {}


class SourceError(Exception):
    """Raised when a source fails to fetch or parse jobs."""


def fetch_json(url: str, client: httpx.Client | None = None) -> Any:
    """Fetch JSON from url with polite per-host delay, timeout, and retries."""
    host = urlparse(url).netloc
    _wait_for_host(host)

    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    own_client = client is None
    http = client or httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS, follow_redirects=True)
    try:
        last_exc: Exception | None = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                response = http.get(url, headers=headers)
                _last_request_by_host[host] = time.monotonic()

                if response.status_code == 404:
                    raise SourceError(f"404 Not Found: {url}")
                if response.status_code in RETRYABLE_STATUS_CODES:
                    raise httpx.HTTPStatusError(
                        f"HTTP {response.status_code}",
                        request=response.request,
                        response=response,
                    )
                response.raise_for_status()
                return response.json()
            except (httpx.RequestError, httpx.HTTPStatusError) as exc:
                last_exc = exc
                status = getattr(getattr(exc, "response", None), "status_code", None)
                if status is not None and status not in RETRYABLE_STATUS_CODES:
                    raise SourceError(f"HTTP {status} for {url}: {exc}") from exc
                if attempt < MAX_RETRIES:
                    backoff = float(2 ** (attempt - 1))
                    logger.warning(
                        "Transient error on %s (attempt %d/%d): %s; retrying in %.1fs",
                        url,
                        attempt,
                        MAX_RETRIES,
                        exc,
                        backoff,
                    )
                    time.sleep(backoff)
        raise SourceError(f"Failed after {MAX_RETRIES} attempts for {url}: {last_exc}") from last_exc
    finally:
        if own_client:
            http.close()


def _wait_for_host(host: str) -> None:
    last = _last_request_by_host.get(host)
    if last is None:
        return
    elapsed = time.monotonic() - last
    if elapsed < HOST_DELAY_SECONDS:
        time.sleep(HOST_DELAY_SECONDS - elapsed)


class Source(ABC):
    """Abstract ATS job source."""

    def __init__(self, company: str, token: str) -> None:
        self.company = company
        self.token = token

    @abstractmethod
    def fetch(self) -> list[Job]:
        """Fetch and return normalized Job records for this company."""

    @abstractmethod
    def parse_response(self, payload: Any, fetched_at: str) -> list[Job]:
        """Parse a raw API payload into normalized Job records."""
