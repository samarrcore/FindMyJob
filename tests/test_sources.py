"""Tests for ATS source parsers using saved real API response fixtures."""

import json
from pathlib import Path

from jobmatch.sources.ashby import AshbySource
from jobmatch.sources.greenhouse import GreenhouseSource
from jobmatch.sources.lever import LeverSource

FIXTURES_DIR = Path(__file__).parent / "fixtures"
FETCHED_AT = "2026-12-09T06:00:00+00:00"


def test_greenhouse_fixture_parsing() -> None:
    payload = json.loads((FIXTURES_DIR / "greenhouse.json").read_text(encoding="utf-8"))
    source = GreenhouseSource(company="Razorpay", token="razorpaysoftwareprivatelimited")
    jobs = source.parse_response(payload, FETCHED_AT)

    assert len(jobs) == 1
    job = jobs[0]
    assert job.source == "greenhouse"
    assert job.company == "Razorpay"
    assert job.source_id
    assert job.title
    assert job.location == "Bengaluru"
    assert job.url.startswith("https://job-boards.greenhouse.io/")
    assert "<" not in job.description
    assert job.posted_at is not None
    assert job.fetched_at == FETCHED_AT


def test_lever_fixture_parsing() -> None:
    payload = json.loads((FIXTURES_DIR / "lever.json").read_text(encoding="utf-8"))
    source = LeverSource(company="100ms", token="100ms")
    jobs = source.parse_response(payload, FETCHED_AT)

    assert len(jobs) == 1
    job = jobs[0]
    assert job.source == "lever"
    assert job.company == "100ms"
    assert job.source_id == "4c9f19c7-4432-4394-ba93-167319c68adc"
    assert job.title
    assert job.location == "Bengaluru"
    assert job.url.startswith("https://jobs.lever.co/")
    assert "AI Engineer" in job.description
    assert "Responsibilities" in job.description
    assert "Python" in job.description
    assert "<" not in job.description
    assert job.posted_at is not None
    assert job.posted_at.endswith("+00:00")
    assert job.fetched_at == FETCHED_AT


def test_ashby_fixture_parsing() -> None:
    payload = json.loads((FIXTURES_DIR / "ashby.json").read_text(encoding="utf-8"))
    source = AshbySource(company="Bolna AI", token="bolna")
    jobs = source.parse_response(payload, FETCHED_AT)

    assert len(jobs) == 1
    job = jobs[0]
    assert job.source == "ashby"
    assert job.company == "Bolna AI"
    assert job.source_id == "131e206f-3fd9-4905-9f4c-c3fdc4c32cc9"
    assert job.title == "AI Solutions Engineer"
    assert job.location == "Bengaluru"
    assert job.url == "https://jobs.ashbyhq.com/bolna/131e206f-3fd9-4905-9f4c-c3fdc4c32cc9"
    assert job.description
    assert job.posted_at == "2026-07-03T14:07:26.107000+00:00"
    assert job.fetched_at == FETCHED_AT
