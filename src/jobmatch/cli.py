"""Command-line entry point for jobmatch."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from jobmatch.config import CompanyConfig, load_companies, load_scoring
from jobmatch.match import evaluate_job, extract_resume_skills, load_resume_text
from jobmatch.report import append_history, print_ranked_report, write_ranked_csv
from jobmatch.sources.base import Source, SourceError
from jobmatch.sources.greenhouse import GreenhouseSource
from jobmatch.store import JobStore

logger = logging.getLogger("jobmatch")

DEFAULT_COMPANIES_PATH = Path("config/companies.yaml")
DEFAULT_SCORING_PATH = Path("config/scoring.yaml")
DEFAULT_DB_PATH = Path("data/jobs.db")
DEFAULT_OUTPUT_PATH = Path("output/ranked.csv")


def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
    )


def _build_source(company: CompanyConfig) -> Source:
    if company.ats == "greenhouse":
        return GreenhouseSource(company=company.name, token=company.token)
    if company.ats == "lever":
        from jobmatch.sources.lever import LeverSource

        return LeverSource(company=company.name, token=company.token)
    if company.ats == "ashby":
        from jobmatch.sources.ashby import AshbySource

        return AshbySource(company=company.name, token=company.token)
    raise ValueError(f"Unsupported ATS: {company.ats}")


def run_fetch(companies_path: Path, db_path: Path) -> tuple[int, int]:
    """Fetch jobs from all configured companies and store them in SQLite."""
    companies = load_companies(companies_path)
    total_fetched = 0
    failed_sources = 0

    with JobStore(db_path) as store:
        for company in companies:
            source = _build_source(company)
            try:
                jobs = source.fetch()
                store.upsert_jobs(jobs)
                total_fetched += len(jobs)
                logger.info("Fetched %d jobs from %s (%s)", len(jobs), company.name, company.ats)
            except SourceError as exc:
                failed_sources += 1
                logger.warning("Skipping %s (%s): %s", company.name, company.ats, exc)
            except Exception as exc:  # noqa: BLE001
                failed_sources += 1
                logger.exception("Unexpected error fetching %s (%s): %s", company.name, company.ats, exc)

    return total_fetched, failed_sources


def run_score(scoring_path: Path, db_path: Path, *, rescore: bool = False) -> int:
    """Score unscored jobs (or all jobs when rescore=True) in SQLite."""
    cfg = load_scoring(scoring_path)
    resume_text = load_resume_text(cfg.resume)
    resume_skills = extract_resume_skills(resume_text, cfg)
    logger.debug("Resume skills matched: must=%s nice=%s", resume_skills[0], resume_skills[1])

    with JobStore(db_path) as store:
        if rescore:
            store.reset_scores()
        unscored = store.get_unscored_jobs()
        for job in unscored:
            result = evaluate_job(job, cfg, resume_skills)
            store.update_score(
                job_id=int(job["id"]),
                score=result.score,
                score_detail=result.score_detail,
                filtered_out=result.filtered_out,
            )
    logger.info("Processed %d unscored jobs", len(unscored))
    return len(unscored)


def run_rank(
    scoring_path: Path,
    db_path: Path,
    output_path: Path,
    *,
    total_fetched: int | None = None,
    failed_sources: int = 0,
) -> None:
    """Print ranked jobs table and write output CSV."""
    cfg = load_scoring(scoring_path)
    with JobStore(db_path) as store:
        stats = store.get_stats()
        ranked = store.get_ranked_jobs(min_score=cfg.output.min_score, top_n=cfg.output.top_n)

    write_ranked_csv(ranked, output_path)
    logger.info("Wrote %d ranked jobs to %s", len(ranked), output_path)
    if ranked:
        append_history(ranked)
    print_ranked_report(
        ranked,
        total_fetched=total_fetched if total_fetched is not None else stats["total"],
        total_filtered=stats["filtered"],
        failed_sources=failed_sources,
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(prog="jobmatch", description="Smallest working job-matching CLI")
    parser.add_argument("--verbose", action="store_true", help="Enable DEBUG logging")
    subparsers = parser.add_subparsers(dest="command", required=True)

    for cmd in ("fetch", "score", "rank", "run"):
        sub = subparsers.add_parser(cmd)
        if cmd in ("score", "run"):
            sub.add_argument(
                "--rescore",
                action="store_true",
                help="Reset and recompute scores and filters for all stored jobs",
            )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    parser = build_parser()
    args = parser.parse_args(argv)
    _configure_logging(args.verbose)

    if args.command == "fetch":
        run_fetch(DEFAULT_COMPANIES_PATH, DEFAULT_DB_PATH)
    elif args.command == "score":
        run_score(DEFAULT_SCORING_PATH, DEFAULT_DB_PATH, rescore=args.rescore)
    elif args.command == "rank":
        run_rank(DEFAULT_SCORING_PATH, DEFAULT_DB_PATH, DEFAULT_OUTPUT_PATH)
    elif args.command == "run":
        fetched, failed = run_fetch(DEFAULT_COMPANIES_PATH, DEFAULT_DB_PATH)
        run_score(DEFAULT_SCORING_PATH, DEFAULT_DB_PATH, rescore=args.rescore)
        run_rank(
            DEFAULT_SCORING_PATH,
            DEFAULT_DB_PATH,
            DEFAULT_OUTPUT_PATH,
            total_fetched=fetched,
            failed_sources=failed,
        )
    return 0
