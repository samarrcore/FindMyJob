"""Lever job board API source."""

from __future__ import annotations

from typing import Any

from jobmatch.normalize import Job, clean_text, to_iso8601, utc_now_iso
from jobmatch.sources.base import Source, SourceError, fetch_json

LEVER_URL = "https://api.lever.co/v0/postings/{token}?mode=json"


class LeverSource(Source):
    """Fetch and normalize jobs from Lever's public postings API."""

    def fetch(self) -> list[Job]:
        url = LEVER_URL.format(token=self.token)
        payload = fetch_json(url)
        return self.parse_response(payload, utc_now_iso())

    def parse_response(self, payload: Any, fetched_at: str) -> list[Job]:
        if not isinstance(payload, list):
            raise SourceError(f"Unexpected Lever payload for {self.company}")

        jobs: list[Job] = []
        for item in payload:
            categories = item.get("categories") or {}
            location = clean_text(categories.get("location")) if isinstance(categories, dict) else ""
            jobs.append(
                Job(
                    source="lever",
                    source_id=str(item.get("id", "")),
                    company=self.company,
                    title=clean_text(item.get("text")),
                    location=location,
                    url=str(item.get("hostedUrl") or ""),
                    description=clean_text(item.get("descriptionPlain")),
                    posted_at=to_iso8601(item.get("createdAt")),
                    fetched_at=fetched_at,
                )
            )
        return jobs
