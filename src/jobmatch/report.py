"""Console table rendering (rich or plain text) and CSV export."""

from __future__ import annotations

import csv
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

import openpyxl

logger = logging.getLogger(__name__)

CSV_COLUMNS = ["rank", "score", "company", "title", "location", "posted", "url"]
HISTORY_COLUMNS = ["run_at", "rank", "score", "company", "title", "location", "posted", "url"]


def write_ranked_csv(jobs: list[dict[str, Any]], output_path: Path) -> None:
    """Write ranked jobs to a CSV file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(CSV_COLUMNS)
        for idx, job in enumerate(jobs, start=1):
            writer.writerow(
                [
                    idx,
                    f"{float(job['score']):.1f}",
                    job["company"],
                    job["title"],
                    job.get("location") or "",
                    _format_posted(job.get("posted_at")),
                    job["url"],
                ]
            )


def append_history(
    ranked_jobs: list[dict[str, Any]],
    path: Path | str = "output/history.xlsx",
) -> None:
    """Append ranked jobs from a run to an Excel workbook sheet named 'runs'."""
    history_path = Path(path)
    history_path.parent.mkdir(parents=True, exist_ok=True)
    run_at = datetime.now().strftime("%Y-%m-%d %H:%M")

    try:
        if history_path.exists():
            wb = openpyxl.load_workbook(history_path)
            if "runs" in wb.sheetnames:
                ws = wb["runs"]
            else:
                ws = wb.create_sheet("runs")
                ws.append(HISTORY_COLUMNS)
        else:
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "runs"
            ws.append(HISTORY_COLUMNS)

        for idx, job in enumerate(ranked_jobs, start=1):
            ws.append(
                [
                    run_at,
                    idx,
                    round(float(job["score"]), 1),
                    job["company"],
                    job["title"],
                    job.get("location") or "",
                    _format_posted(job.get("posted_at")),
                    job["url"],
                ]
            )

        wb.save(history_path)
    except PermissionError:
        logger.warning(
            "History was not saved to %s (file may be open in Excel). "
            "Close Excel and repeat the run to record history.",
            history_path,
        )


def print_ranked_report(
    jobs: list[dict[str, Any]],
    *,
    total_fetched: int,
    total_filtered: int,
    failed_sources: int,
) -> None:
    """Print the ranked job table (using rich if available) and run summary."""
    if not jobs:
        print("No jobs passed the filters and minimum score threshold.")
    else:
        if not _try_print_rich(jobs):
            _print_plain_table(jobs)

    print(
        f"\nSummary: total_fetched={total_fetched} | "
        f"total_filtered={total_filtered} | "
        f"total_ranked={len(jobs)} | "
        f"failed_sources={failed_sources}"
    )


def _try_print_rich(jobs: list[dict[str, Any]]) -> bool:
    try:
        from rich.console import Console
        from rich.table import Table
    except ImportError:
        return False

    table = Table(title="Ranked Jobs")
    table.add_column("Rank", justify="right")
    table.add_column("Score", justify="right")
    table.add_column("Company")
    table.add_column("Title")
    table.add_column("Location")
    table.add_column("Posted")
    table.add_column("URL")

    for idx, job in enumerate(jobs, start=1):
        table.add_row(
            str(idx),
            f"{float(job['score']):.1f}",
            str(job["company"]),
            str(job["title"]),
            str(job.get("location") or ""),
            _format_posted(job.get("posted_at")),
            str(job["url"]),
        )

    Console().print(table)
    return True


def _print_plain_table(jobs: list[dict[str, Any]]) -> None:
    header = f"{'Rank':>4}  {'Score':>5}  {'Company':<16}  {'Title':<34}  {'Location':<20}  {'Posted':<10}  URL"
    print(header)
    print("-" * len(header))
    for idx, job in enumerate(jobs, start=1):
        print(
            f"{idx:>4}  "
            f"{float(job['score']):>5.1f}  "
            f"{str(job['company'])[:16]:<16}  "
            f"{str(job['title'])[:34]:<34}  "
            f"{str(job.get('location') or '')[:20]:<20}  "
            f"{_format_posted(job.get('posted_at')):<10}  "
            f"{job['url']}"
        )


def _format_posted(posted_at: str | None) -> str:
    if not posted_at:
        return "unknown"
    return str(posted_at)[:10]
