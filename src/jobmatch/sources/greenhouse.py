"""Greenhouse job board API source."""

from __future__ import annotations

from typing import Any

from jobmatch.normalize import Job, clean_text, strip_html, to_iso8601, utc_now_iso
from jobmatch.sources.base import Source, SourceError, fetch_json

GREENHOUSE_URL = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"


class GreenhouseSource(Source):
    """Fetch and normalize jobs from Greenhouse's public board API."""

    def fetch(self) -> list[Job]:
        url = GREENHOUSE_URL.format(token=self.token)
        payload = fetch_json(url)
        return self.parse_response(payload, utc_now_iso())

    def parse_response(self, payload: Any, fetched_at: str) -> list[Job]:
        if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
            raise SourceError(f"Unexpected Greenhouse payload for {self.company}")

        jobs: list[Job] = []
        for item in payload["jobs"]:
            location_obj = item.get("location") or {}
            location = clean_text(location_obj.get("name")) if isinstance(location_obj, dict) else ""
            jobs.append(
                Job(
                    source="greenhouse",
                    source_id=str(item.get("id", "")),
                    company=self.company,
                    title=clean_text(item.get("title")),
                    location=location,
                    url=str(item.get("absolute_url") or ""),
                    description=strip_html(item.get("content")),
                    posted_at=to_iso8601(item.get("updated_at")),
                    fetched_at=fetched_at,
                )
            )
        return jobs
