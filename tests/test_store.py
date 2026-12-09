"""Tests for SQLite JobStore deduplication and upsert behavior."""

from pathlib import Path

from jobmatch.normalize import Job
from jobmatch.store import JobStore


def _make_job(fetched_at: str) -> Job:
    return Job(
        source="greenhouse",
        source_id="12345",
        company="Enterpret",
        title="Software Engineer Intern",
        location="Remote",
        url="https://boards.greenhouse.io/enterpret/jobs/12345",
        description="Python and SQL role",
        posted_at="2026-12-01T10:00:00+00:00",
        fetched_at=fetched_at,
    )


def test_upsert_deduplicates_and_updates_last_seen(tmp_path: Path) -> None:
    db_path = tmp_path / "jobs.db"
    first_ts = "2026-12-01T12:00:00+00:00"
    second_ts = "2026-12-02T12:00:00+00:00"

    with JobStore(db_path) as store:
        store.upsert_jobs([_make_job(first_ts)])
        store.upsert_jobs([_make_job(second_ts)])

        stats = store.get_stats()
        assert stats["total"] == 1

        rows = store.get_unscored_jobs()
        assert len(rows) == 1
        assert rows[0]["fetched_at"] == first_ts
        assert rows[0]["last_seen_at"] == second_ts
