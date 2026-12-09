"""Load and validate YAML configuration files."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import yaml

AtsType = Literal["greenhouse", "lever", "ashby"]
VALID_ATS: set[str] = {"greenhouse", "lever", "ashby"}


@dataclass(frozen=True)
class CompanyConfig:
    """Configuration for a single company job board."""

    name: str
    ats: AtsType
    token: str


@dataclass(frozen=True)
class HardFiltersConfig:
    """Hard-filter rules applied before scoring."""

    exclude_title_keywords: list[str]
    exclude_description_keywords: list[str]
    locations_any_of: list[str]
    max_job_age_days: int


@dataclass(frozen=True)
class SkillsConfig:
    """Skill lists used as matching vocabulary."""

    must_have: list[str]
    nice_to_have: list[str]


@dataclass(frozen=True)
class WeightsConfig:
    """Component weights for final score calculation."""

    skills: float
    title: float
    location: float
    recency: float


@dataclass(frozen=True)
class OutputConfig:
    """Output thresholds and limits."""

    top_n: int
    min_score: float


@dataclass(frozen=True)
class ScoringConfig:
    """Top-level scoring configuration."""

    resume: Path
    hard_filters: HardFiltersConfig
    target_titles: list[str]
    skills: SkillsConfig
    weights: WeightsConfig
    output: OutputConfig


def load_companies(path: Path) -> list[CompanyConfig]:
    """Load and validate company board configurations from YAML."""
    raw = _read_yaml(path)
    entries = raw.get("companies")
    if not isinstance(entries, list):
        raise ValueError(f"{path}: 'companies' must be a list")

    companies: list[CompanyConfig] = []
    for idx, item in enumerate(entries):
        if not isinstance(item, dict):
            raise ValueError(f"{path}: companies[{idx}] must be a mapping")
        name = str(item.get("name", "")).strip()
        ats = str(item.get("ats", "")).strip().lower()
        token = str(item.get("token", "")).strip()
        if not name or not token:
            raise ValueError(f"{path}: companies[{idx}] requires non-empty 'name' and 'token'")
        if ats not in VALID_ATS:
            raise ValueError(f"{path}: companies[{idx}] has invalid ats '{ats}'")
        companies.append(CompanyConfig(name=name, ats=ats, token=token))  # type: ignore[arg-type]
    return companies


def load_scoring(path: Path) -> ScoringConfig:
    """Load and validate scoring configuration from YAML."""
    raw = _read_yaml(path)
    resume_raw = raw.get("resume")
    if not resume_raw or not isinstance(resume_raw, str):
        raise ValueError(f"{path}: 'resume' must be a non-empty path string")

    hf = _require_dict(raw, "hard_filters", path)
    skills = _require_dict(raw, "skills", path)
    weights = _require_dict(raw, "weights", path)
    output = _require_dict(raw, "output", path)

    target_titles = _str_list(raw.get("target_titles", []))
    if not target_titles:
        raise ValueError(f"{path}: 'target_titles' must be non-empty")

    weights_cfg = WeightsConfig(
        skills=float(weights["skills"]),
        title=float(weights["title"]),
        location=float(weights["location"]),
        recency=float(weights["recency"]),
    )
    total_weight = weights_cfg.skills + weights_cfg.title + weights_cfg.location + weights_cfg.recency
    if abs(total_weight - 1.0) > 1e-6:
        raise ValueError(f"{path}: weights must sum to 1.0 (got {total_weight:.4f})")

    return ScoringConfig(
        resume=Path(resume_raw),
        hard_filters=HardFiltersConfig(
            exclude_title_keywords=_str_list(hf.get("exclude_title_keywords", [])),
            exclude_description_keywords=_str_list(hf.get("exclude_description_keywords", [])),
            locations_any_of=_str_list(hf.get("locations_any_of", [])),
            max_job_age_days=int(hf.get("max_job_age_days", 14)),
        ),
        target_titles=target_titles,
        skills=SkillsConfig(
            must_have=_str_list(skills.get("must_have", [])),
            nice_to_have=_str_list(skills.get("nice_to_have", [])),
        ),
        weights=weights_cfg,
        output=OutputConfig(
            top_n=int(output.get("top_n", 25)),
            min_score=float(output.get("min_score", 0)),
        ),
    )


def _read_yaml(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: top-level YAML must be a mapping")
    return data


def _require_dict(parent: dict, key: str, path: Path) -> dict:
    val = parent.get(key)
    if not isinstance(val, dict):
        raise ValueError(f"{path}: '{key}' must be a mapping")
    return val


def _str_list(values: object) -> list[str]:
    if not isinstance(values, list):
        raise ValueError("Expected a list of strings")
    return [str(v).strip().lower() for v in values if str(v).strip()]
