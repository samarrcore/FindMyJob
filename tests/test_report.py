"""Tests for Excel history export in report.py."""

from pathlib import Path

import openpyxl

from jobmatch.report import HISTORY_COLUMNS, append_history


def test_append_history_appends_two_runs_with_single_header(tmp_path: Path) -> None:
    history_path = tmp_path / "history.xlsx"
    jobs_run_1 = [
        {
            "score": 56.12,
            "company": "Interview Kickstart",
            "title": "Intern - Software Development Engineer (Backend)",
            "location": "Remote - India",
            "posted_at": "2026-11-26T10:00:00+00:00",
            "url": "https://jobs.ashbyhq.com/interview-kickstart/1",
        },
        {
            "score": 35.0,
            "company": "CommerceIQ",
            "title": "Product Operations Analyst - Intern",
            "location": "Bengaluru",
            "posted_at": "2026-12-08T10:00:00+00:00",
            "url": "https://job-boards.greenhouse.io/commerceiq/2",
        },
    ]
    jobs_run_2 = [
        {
            "score": 60.6,
            "company": "AiPrise",
            "title": "Software Engineer I, Frontend",
            "location": "Bengaluru",
            "posted_at": None,
            "url": "https://jobs.ashbyhq.com/aiprise/3",
        }
    ]

    append_history(jobs_run_1, path=history_path)
    append_history(jobs_run_2, path=history_path)

    wb = openpyxl.load_workbook(history_path)
    assert "runs" in wb.sheetnames
    ws = wb["runs"]
    rows = list(ws.iter_rows(values_only=True))

    assert len(rows) == 4  # 1 header + 2 rows (run 1) + 1 row (run 2)
    assert list(rows[0]) == HISTORY_COLUMNS
    assert rows[1][1] == 1
    assert rows[1][2] == 56.1
    assert rows[2][1] == 2
    assert rows[3][1] == 1
    assert rows[3][6] == "unknown"
