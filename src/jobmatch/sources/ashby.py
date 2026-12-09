"""Ashby job board API source."""

from __future__ import annotations

from typing import Any

from jobmatch.normalize import Job, clean_text, to_iso8601, utc_now_iso
from jobmatch.sources.base import Source, SourceError, fetch_json

ASHBY_URL = "https://api.ashbyhq.com/posting-api/job-board/{token}?includeCompensation=true"


class AshbySource(Source):
    """Fetch and normalize jobs from Ashby's public job board API."""

    def fetch(self) -> list[Job]:
        url = ASHBY_URL.format(token=self.token)
        payload = fetch_json(url)
        return self.parse_response(payload, utc_now_iso())

    def parse_response(self, payload: Any, fetched_at: str) -> list[Job]:
        if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
            raise SourceError(f"Unexpected Ashby payload for {self.company}")

        jobs: list[Job] = []
        for item in payload["jobs"]:
            jobs.append(
                Job(
                    source="ashby",
                    source_id=str(item.get("id", "")),
                    company=self.company,
                    title=clean_text(item.get("title")),
                    location=clean_text(item.get("location")),
                    url=str(item.get("jobUrl") or ""),
                    description=clean_text(item.get("descriptionPlain")),
                    posted_at=to_iso8601(item.get("publishedAt")),
                    fetched_at=fetched_at,
                )
            )
        return jobs
