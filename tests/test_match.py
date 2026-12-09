"""Tests for hard filters and keyword-based job scoring."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from jobmatch.config import (
    HardFiltersConfig,
    OutputConfig,
    ScoringConfig,
    SkillsConfig,
    WeightsConfig,
)
from jobmatch.match import evaluate_job, extract_resume_skills


def _make_config() -> ScoringConfig:
    return ScoringConfig(
        resume=Path("resumes/main.md"),
        hard_filters=HardFiltersConfig(
            exclude_title_keywords=["senior", "sr.", "principal", "staff", "lead", "manager", "director", "architect"],
            exclude_description_keywords=["10+ years", "8+ years", "7+ years", "5+ years", "security clearance"],
            locations_any_of=["remote", "bengaluru", "bangalore", "hyderabad", "chennai", "pune", "india"],
            max_job_age_days=14,
        ),
        target_titles=[
            "qa automation engineer",
            "sdet",
            "software engineer intern",
            "full stack developer",
            "mobile developer",
            "ml engineer",
        ],
        skills=SkillsConfig(
            must_have=["python", "sql", "react native"],
            nice_to_have=["docker", "fastapi", "pandas", "expo", "javascript", "typescript", "java", "postgresql", "figma"],
        ),
        weights=WeightsConfig(skills=0.50, title=0.25, location=0.10, recency=0.15),
        output=OutputConfig(top_n=25, min_score=30),
    )


def test_qa_python_job_scores_higher_and_hard_filters_drop_senior_architect() -> None:
    cfg = _make_config()
    resume_text = "Skills: Python, SQL, React Native, FastAPI, Docker, Java"
    resume_skills = extract_resume_skills(resume_text, cfg)
    now = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
    recent = (now - timedelta(days=1)).isoformat()

    good_job = {
        "title": "QA Automation Engineer",
        "description": "Looking for Python, SQL, React Native, and FastAPI experience.",
        "location": "Remote",
        "posted_at": recent,
    }
    senior_job = {
        "title": "Senior Java Architect",
        "description": "Requires 10+ years of experience with Java and distributed systems.",
        "location": "Bengaluru, India",
        "posted_at": recent,
    }

    good_res = evaluate_job(good_job, cfg, resume_skills, now=now)
    senior_res = evaluate_job(senior_job, cfg, resume_skills, now=now)

    assert good_res.filtered_out is None
    assert good_res.score is not None and good_res.score > 70.0
    assert senior_res.score is None
    assert senior_res.filtered_out is not None
    assert "senior" in senior_res.filtered_out


def test_java_whole_word_does_not_match_javascript_and_filters_drop_bad_jobs() -> None:
    cfg = _make_config()
    resume_skills = extract_resume_skills("Python, SQL, React Native, Java", cfg)
    now = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
    recent = (now - timedelta(days=2)).isoformat()
    old = (now - timedelta(days=20)).isoformat()

    js_only_job = {
        "title": "Mobile Developer",
        "description": "Build apps using JavaScript and React Native.",
        "location": "Pune, India",
        "posted_at": recent,
    }
    js_res = evaluate_job(js_only_job, cfg, resume_skills, now=now)
    assert js_res.score_detail is not None
    assert "java" not in js_res.score_detail["matched_nice_to_have"]

    us_only_job = {
        "title": "SDET",
        "description": "Python and SQL",
        "location": "San Francisco, CA",
        "posted_at": recent,
    }
    assert evaluate_job(us_only_job, cfg, resume_skills, now=now).filtered_out is not None

    old_job = {
        "title": "SDET",
        "description": "Python and SQL",
        "location": "Remote",
        "posted_at": old,
    }
    assert evaluate_job(old_job, cfg, resume_skills, now=now).filtered_out is not None

    exp_job = {
        "title": "Software Engineer",
        "description": "Must have 5+ years of Python experience.",
        "location": "Remote",
        "posted_at": recent,
    }
    assert evaluate_job(exp_job, cfg, resume_skills, now=now).filtered_out is not None
