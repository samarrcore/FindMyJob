# Copilot instructions

## Build, test, and lint

- Python 3.11+ is required.
- Install the CLI in editable mode with development and Rich extras: `pip install -e ".[rich,dev]"`
- Run the application: `python -m jobmatch run`
- Fetch, score, or rank separately:
  - `python -m jobmatch fetch`
  - `python -m jobmatch score`
  - `python -m jobmatch rank`
- Use `python -m jobmatch run --verbose` for debug logging.
- Run the complete test suite with `python -m pytest`.
- Run one test file with `python -m pytest tests/test_match.py`.
- Run one test by name with `python -m pytest tests/test_match.py::test_java_whole_word_does_not_match_javascript_and_filters_drop_bad_jobs`.
- There is no separate build or lint command configured in `pyproject.toml`.

## Architecture

`jobmatch` is a local-first Python CLI package under `src/jobmatch/`.

- `src/jobmatch/cli.py` composes the `fetch`, `score`, and `rank` subcommands and defines the SQLite, resume, config, and CSV paths used by the default workflow.
- `config/companies.yaml` defines ATS-backed company sources. `CompanyConfig` and source implementations live in `src/jobmatch/config.py` and `src/jobmatch/sources/`.
- `src/jobmatch/sources/base.py` defines the normalized source contract and shared HTTP/error behavior. Greenhouse, Lever, and Ashby adapters return `Job` values from `src/jobmatch/normalize.py`.
- `src/jobmatch/store.py` owns the SQLite schema and deduplication. Jobs are keyed by normalized company, title, and location through a SHA-1 dedupe key.
- `src/jobmatch/match.py` loads the resume, applies hard filters, and computes the weighted skills/title/location/recency score.
- `config/scoring.yaml` controls the hard filters, target titles, resume-relative skill extraction, weights, and ranking thresholds.
- `src/jobmatch/report.py` produces the console ranking and `output/ranked.csv`.

The normal run pipeline is: load companies and scoring config -> fetch and upsert jobs -> score only unscored rows -> rank/filter rows and write CSV. Delete `data/jobs.db` to re-score every row after changing scoring behavior or resume content.

## Repository conventions

- Package imports assume the editable `src` layout; run commands from the repository root.
- Keep ATS fetch behavior behind the `Source` interface and normalize provider-specific payloads into `Job`.
- Preserve SQLite deduplication behavior: upserts update provider details and `last_seen_at`, while keeping the original `fetched_at`.
- Hard filters are evaluated before weighted scoring. Preserve the distinction between a filtered job (`filtered_out` set) and an unscored job (`score IS NULL`).
- The resume default is `resumes/main.md`, and resume Markdown files are intentionally ignored by Git. Changes to resume content affect scoring and require re-scoring the local database.
- Scoring weights in `config/scoring.yaml` must sum to `1.0`.
- Skill matching in `match.py` uses whole-term, case-insensitive regexes so terms such as `java` do not match `javascript`.
- Tests use pytest and temporary SQLite databases; fixtures for provider payloads are in `tests/fixtures/`.
