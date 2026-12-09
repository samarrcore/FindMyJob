"""SQLite storage, upsert, and deduplication for jobs."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

from jobmatch.normalize import Job

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS jobs (
  id            INTEGER PRIMARY KEY,
  dedupe_key    TEXT UNIQUE NOT NULL,
  source        TEXT NOT NULL,
  source_id     TEXT NOT NULL,
  company       TEXT NOT NULL,
  title         TEXT NOT NULL,
  location      TEXT,
  url           TEXT NOT NULL,
  description   TEXT,
  posted_at     TEXT,
  fetched_at    TEXT NOT NULL,
  last_seen_at  TEXT NOT NULL,
  score         REAL,
  score_detail  TEXT,
  filtered_out  TEXT
);
"""


def make_dedupe_key(company: str, title: str, location: str | None) -> str:
    """Compute sha1(lower(company|title|location)) deduplication key."""
    raw = f"{company.strip()}|{title.strip()}|{(location or '').strip()}".lower()
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


class JobStore:
    """SQLite persistence layer for normalized and scored jobs."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row
        self.init_db()

    def init_db(self) -> None:
        """Create database tables if they do not exist."""
        self._conn.executescript(SCHEMA_SQL)
        self._conn.commit()

    def close(self) -> None:
        """Close the database connection."""
        self._conn.close()

    def __enter__(self) -> JobStore:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def upsert_jobs(self, jobs: list[Job]) -> int:
        """Upsert jobs by dedupe_key, preserving first fetched_at and updating last_seen_at."""
        sql = """
        INSERT INTO jobs (
          dedupe_key, source, source_id, company, title, location,
          url, description, posted_at, fetched_at, last_seen_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(dedupe_key) DO UPDATE SET
          source = excluded.source,
          source_id = excluded.source_id,
          url = excluded.url,
          description = excluded.description,
          posted_at = COALESCE(excluded.posted_at, jobs.posted_at),
          last_seen_at = excluded.last_seen_at
        """
        rows = [
            (
                make_dedupe_key(job.company, job.title, job.location),
                job.source,
                job.source_id,
                job.company,
                job.title,
                job.location,
                job.url,
                job.description,
                job.posted_at,
                job.fetched_at,
                job.fetched_at,
            )
            for job in jobs
        ]
        self._conn.executemany(sql, rows)
        self._conn.commit()
        return len(rows)

    def get_unscored_jobs(self) -> list[dict[str, Any]]:
        """Return jobs that have not yet been scored or filtered out."""
        cur = self._conn.execute(
            "SELECT * FROM jobs WHERE score IS NULL AND filtered_out IS NULL"
        )
        return [dict(row) for row in cur.fetchall()]

    def reset_scores(self) -> None:
        """Clear score, score_detail, and filtered_out for all jobs."""
        self._conn.execute(
            "UPDATE jobs SET score = NULL, score_detail = NULL, filtered_out = NULL"
        )
        self._conn.commit()

    def update_score(
        self,
        job_id: int,
        score: float | None,
        score_detail: dict[str, Any] | None,
        filtered_out: str | None,
    ) -> None:
        """Persist scoring results or filter-out reason for a job."""
        detail_json = json.dumps(score_detail) if score_detail is not None else None
        self._conn.execute(
            """
            UPDATE jobs
            SET score = ?, score_detail = ?, filtered_out = ?
            WHERE id = ?
            """,
            (score, detail_json, filtered_out, job_id),
        )
        self._conn.commit()

    def get_ranked_jobs(self, min_score: float, top_n: int) -> list[dict[str, Any]]:
        """Return top_n non-filtered jobs meeting min_score, highest score first."""
        cur = self._conn.execute(
            """
            SELECT * FROM jobs
            WHERE filtered_out IS NULL AND score IS NOT NULL AND score >= ?
            ORDER BY score DESC, posted_at DESC
            LIMIT ?
            """,
            (min_score, top_n),
        )
        return [dict(row) for row in cur.fetchall()]

    def get_stats(self) -> dict[str, int]:
        """Return counts of total, filtered, and scored jobs."""
        row = self._conn.execute(
            """
            SELECT
              COUNT(*) AS total,
              SUM(CASE WHEN filtered_out IS NOT NULL THEN 1 ELSE 0 END) AS filtered,
              SUM(CASE WHEN filtered_out IS NULL AND score IS NOT NULL THEN 1 ELSE 0 END) AS scored
            FROM jobs
            """
        ).fetchone()
        return {
            "total": int(row["total"] or 0),
            "filtered": int(row["filtered"] or 0),
            "scored": int(row["scored"] or 0),
        }
