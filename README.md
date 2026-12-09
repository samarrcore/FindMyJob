# jobmatch

A small, local-first CLI tool that fetches open jobs from Greenhouse, Lever, and Ashby, stores and deduplicates them in SQLite, scores them against your Markdown resume, and outputs a ranked table and `output/ranked.csv`.

## Setup

Requires Python 3.11+.

```bash
git clone <your-repo-url>
cd FindMyJob
pip install -e .
```

Optional extras for `rich` console tables and `pytest`:

```bash
pip install -e ".[rich,dev]"
```

Place your Markdown resume at `resumes/main.md`, then run:

```bash
python -m jobmatch run
```

Other commands:

```bash
python -m jobmatch fetch      # pull from all sources, store/update in SQLite
python -m jobmatch score      # score unscored jobs and apply hard filters
python -m jobmatch rank       # print ranked table and write output/ranked.csv
python -m jobmatch run --verbose
```

## How to add a company

Add an entry to `config/companies.yaml` with the display `name`, `ats` (`greenhouse`, `lever`, or `ashby`), and board `token`:

```yaml
companies:
  - name: Example Corp
    ats: greenhouse
    token: examplecorp
```

## How to change weights and filters

Edit `config/scoring.yaml`. The four `weights` (`skills`, `title`, `location`, `recency`) must sum to `1.0`. You can also adjust `hard_filters`, `target_titles`, `skills.must_have`, `skills.nice_to_have`, and `output.top_n` / `output.min_score`.

## Scheduling with cron (Ubuntu server)

To run daily at 08:00 UTC using a virtual environment on Ubuntu:

```cron
0 8 * * * cd /path/to/FindMyJob && /path/to/FindMyJob/.venv/bin/python -m jobmatch run >> /path/to/FindMyJob/data/cron.log 2>&1
```

## Assumptions

- `score` evaluates only unscored rows (`score IS NULL AND filtered_out IS NULL`); delete `data/jobs.db` to re-score all jobs after changing `config/scoring.yaml`.
- Hard-filter location matching treats any location containing `remote` or any entry in `locations_any_of` (case-insensitive) as a match.
- Skills are only scored if they appear in `resumes/main.md` (using whole-word matching so `java` does not match `javascript`).
- Jobs missing a posting date are kept with `recency = 0.5` and marked `unknown_age: true` in `score_detail`.
- Title scoring awards `1.0` for an exact target phrase substring match and `0.5` when at least two words overlap with a target title.
