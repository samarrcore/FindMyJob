"""Keyword-based job scoring and hard-filter evaluation."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jobmatch.config import ScoringConfig


@dataclass(frozen=True)
class MatchResult:
    """Outcome of filtering and scoring a single job."""

    score: float | None
    score_detail: dict[str, Any] | None
    filtered_out: str | None


def load_resume_text(resume_path: Path) -> str:
    """Read the user's Markdown resume file."""
    if not resume_path.exists():
        raise FileNotFoundError(
            f"Resume file not found: {resume_path}. Add your resume to {resume_path} first."
        )
    return resume_path.read_text(encoding="utf-8")


def extract_resume_skills(resume_text: str, cfg: ScoringConfig) -> tuple[list[str], list[str]]:
    """Extract must-have and nice-to-have skills present in the resume."""
    must_have = [s for s in cfg.skills.must_have if has_whole_term(resume_text, s)]
    nice_to_have = [s for s in cfg.skills.nice_to_have if has_whole_term(resume_text, s)]
    return must_have, nice_to_have


def has_whole_term(text: str, term: str) -> bool:
    """Case-insensitive whole-term match so 'java' does not match 'javascript'."""
    pattern = rf"(?<!\w){re.escape(term.strip())}(?!\w)"
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def evaluate_job(
    job: dict[str, Any],
    cfg: ScoringConfig,
    resume_skills: tuple[list[str], list[str]],
    now: datetime | None = None,
) -> MatchResult:
    """Apply hard filters first; if passed, compute weighted score and breakdown."""
    current_time = now or datetime.now(timezone.utc)
    title = str(job.get("title") or "")
    description = str(job.get("description") or "")
    location = str(job.get("location") or "")
    posted_at = job.get("posted_at")

    filter_reason, age_days = _check_hard_filters(
        title=title,
        description=description,
        location=location,
        posted_at=posted_at,
        cfg=cfg,
        now=current_time,
    )
    if filter_reason is not None:
        return MatchResult(score=None, score_detail=None, filtered_out=filter_reason)

    active_must, active_nice = resume_skills
    job_text = f"{title}\n{description}"

    matched_must = [s for s in active_must if has_whole_term(job_text, s)]
    matched_nice = [s for s in active_nice if has_whole_term(job_text, s)]

    skills_score = _score_skills(
        matched_must=len(matched_must),
        total_must=len(active_must),
        matched_nice=len(matched_nice),
        total_nice=len(active_nice),
    )
    title_score = _score_title(title, cfg.target_titles)
    location_score = _score_location(location, cfg.hard_filters.locations_any_of)
    recency_score = _score_recency(age_days, cfg.hard_filters.max_job_age_days)

    w = cfg.weights
    total = 100.0 * (
        w.skills * skills_score
        + w.title * title_score
        + w.location * location_score
        + w.recency * recency_score
    )

    detail: dict[str, Any] = {
        "skills": round(skills_score, 4),
        "title": round(title_score, 4),
        "location": round(location_score, 4),
        "recency": round(recency_score, 4),
        "matched_must_have": matched_must,
        "matched_nice_to_have": matched_nice,
        "unknown_age": age_days is None,
    }
    return MatchResult(score=round(total, 2), score_detail=detail, filtered_out=None)


def _check_hard_filters(
    *,
    title: str,
    description: str,
    location: str,
    posted_at: str | None,
    cfg: ScoringConfig,
    now: datetime,
) -> tuple[str | None, float | None]:
    hf = cfg.hard_filters

    for kw in hf.exclude_title_keywords:
        if has_whole_term(title, kw):
            return f"excluded_title_keyword:{kw}", None

    for kw in hf.exclude_description_keywords:
        if has_whole_term(description, kw):
            return f"excluded_description_keyword:{kw}", None

    loc_lower = location.lower()
    allowed = hf.locations_any_of
    if allowed and "remote" not in loc_lower and not any(a in loc_lower for a in allowed):
        return f"location_mismatch:{location or 'empty'}", None

    age_days: float | None = None
    if posted_at:
        try:
            dt = datetime.fromisoformat(posted_at.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            age_days = max(0.0, (now - dt.astimezone(timezone.utc)).total_seconds() / 86400.0)
            if age_days > hf.max_job_age_days:
                return f"too_old:{age_days:.1f}d", age_days
        except ValueError:
            age_days = None

    return None, age_days


def _score_skills(
    *,
    matched_must: int,
    total_must: int,
    matched_nice: int,
    total_nice: int,
) -> float:
    denom = 2.0 * total_must + 1.0 * total_nice
    if denom <= 0:
        return 0.0
    return (2.0 * matched_must + 1.0 * matched_nice) / denom


def _score_title(title: str, target_titles: list[str]) -> float:
    title_lower = title.lower()
    for target in target_titles:
        if target in title_lower:
            return 1.0
    title_words = set(re.findall(r"\w+", title_lower))
    for target in target_titles:
        target_words = set(re.findall(r"\w+", target.lower()))
        if len(title_words & target_words) >= 2:
            return 0.5
    return 0.0


def _score_location(location: str, allowed_locations: list[str]) -> float:
    loc_lower = location.lower()
    preferred = [loc for loc in allowed_locations if loc != "india"]
    if "remote" in loc_lower or any(city in loc_lower for city in preferred):
        return 1.0
    if "india" in loc_lower:
        return 0.5
    return 0.0


def _score_recency(age_days: float | None, max_age_days: int) -> float:
    if age_days is None:
        return 0.5
    if age_days <= 3.0:
        return 1.0
    if max_age_days <= 3:
        return 0.0
    return max(0.0, 1.0 - (age_days - 3.0) / float(max_age_days - 3))
