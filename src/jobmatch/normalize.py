"""HTML stripping, whitespace normalization, and normalized Job record."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser


@dataclass(frozen=True)
class Job:
    """Normalized job posting across all ATS sources."""

    source: str
    source_id: str
    company: str
    title: str
    location: str
    url: str
    description: str
    posted_at: str | None
    fetched_at: str


class _TextExtractor(HTMLParser):
    """Extract readable plain text from HTML using stdlib html.parser."""

    _BLOCK_TAGS = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in self._BLOCK_TAGS:
            self._parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in self._BLOCK_TAGS:
            self._parts.append(" ")

    def handle_data(self, data: str) -> None:
        self._parts.append(data)

    def get_text(self) -> str:
        return "".join(self._parts)


def strip_html(raw_html: str | None) -> str:
    """Strip HTML tags and decode entities into normalized plain text."""
    if not raw_html:
        return ""
    unescaped = html.unescape(raw_html)
    parser = _TextExtractor()
    parser.feed(unescaped)
    parser.close()
    return clean_text(parser.get_text())


def clean_text(text: str | None) -> str:
    """Normalize whitespace in plain text."""
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def to_iso8601(value: str | int | float | None) -> str | None:
    """Convert an ISO timestamp string or epoch milliseconds to UTC ISO-8601."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        dt = datetime.fromtimestamp(float(value) / 1000.0, tz=timezone.utc)
        return dt.isoformat()
    text = str(value).strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def utc_now_iso() -> str:
    """Return the current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()
