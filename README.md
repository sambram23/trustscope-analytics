# TrustScope — Trust & Safety Operations Intelligence

**A Python + SQL analytics system for understanding moderation workloads, review quality and emerging operational risks.**

Independent portfolio project using entirely synthetic data. It is not affiliated with YouTube, Google or another platform, and contains no real user information or harmful content.

## Overview

TrustScope models a content-reporting pipeline from report intake and manual review through audit and appeal. It converts CSV exports into a relational database, applies SQL aggregations and window functions, and visualizes operational and quality metrics through an interactive Streamlit dashboard.

The aim is to support an analyst's investigation, rather than automatically enforce policy.

### Architecture

```text
Synthetic CSV export
        |
        v
Python / pandas ETL
   |             |
   v             v
Validation    Rejected records (JSON)
   |
   v
PostgreSQL / SQLite
   |
   v
SQL views and analytics
   |
   v
Streamlit + Plotly
   |
   +--> Operations & quality
   +--> Signals & case explorer
```

### Data model

| Table | Key | Description |
|---|---|---|
| `cases` | `case_id` (PK) | Report time, policy, language, priority and SLA |
| `reviews` | `case_id` (PK, FK) | Review time, decision, queue duration and team |
| `audits` | `case_id` (PK, FK) | Reference decision and audit date |
| `appeals` | `case_id` (PK, FK) | Filing time, resolution time and outcome |

**Relationships:** A case can have zero or one review. A completed review can have zero or one audit and zero or one appeal. The foreign keys prevent orphan records.

```text
CASES (1)
    |
    +--> REVIEWS (0..1)
             |
             +--> AUDITS (0..1)
             +--> APPEALS (0..1)
```

## Features

| Module | Analysis |
|---|---|
| Operations | Report volume, backlog, overdue cases, priority-specific SLA, average review time |
| Quality | Audit agreement, directional decision errors, reviewer-team and language breakdowns, appeal reversals |
| Emerging signals | SQL rolling-window comparison identifies unusually high policy-category report volume |
| Case explorer | Filter and inspect de-identified, fictional records; export displayed tables |
| ETL | Seeded CSV generation, normalization, duplicate/invalid-row rejection, referential constraints, transactional snapshot load |

![Static dashboard preview generated directly from the SQL metrics](docs/dashboard_preview.png)

The SQL layer is real and runs against the database. It uses joins, conditional aggregation, CTEs, window functions, NULL-safe ratios and parameterized filters. The dashboard does not substitute pandas aggregation for the SQL measures.

## Quick start

Requires Python 3.12 (tested) and optionally Docker Desktop for PostgreSQL.

```bash
python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows PowerShell (instead of the preceding command): .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python generate.py
python etl.py
streamlit run app.py
```

This starts the zero-configuration SQLite demo. The browser dashboard will open at the local Streamlit address printed in your terminal. The bundled seed creates 15,000 valid cases and two intentionally invalid export records. The generated database and CSV can be recreated without an internet connection once dependencies are installed.

### PostgreSQL mode (recommended for SQL practice)

Start a dedicated PostgreSQL 16 demo database with Docker:

```bash
docker compose up -d --wait
# Linux/macOS
export DATABASE_URL="postgresql://trustscope:local_demo_password@localhost:5433/trustscope"
# Windows PowerShell (instead): $env:DATABASE_URL="postgresql://trustscope:local_demo_password@localhost:5433/trustscope"
python generate.py
python etl.py
streamlit run app.py
```

The local demo password is fictional and only for the loopback-bound development service. Do not reuse it for other systems. **ETL replaces the four project tables with a fresh snapshot. Only run against a dedicated project database.**

To explore PostgreSQL directly, connect through your preferred SQL client or run:

```bash
docker compose exec -T db psql -U trustscope -d trustscope < sql/analysis_examples.sql
```

On Windows PowerShell, use `Get-Content sql/analysis_examples.sql | docker compose exec -T db psql -U trustscope -d trustscope`. The examples cover SLA metrics, bottlenecks, audit and appeal metrics, rolling baselines and triage.

## Metric definitions

| Metric | Definition |
|---|---|
| Backlog | Cases without an observed review by the fixed snapshot |
| Open overdue | Backlog cases older than their illustrative SLA target |
| Review SLA | Completed reviews within target / completed reviews |
| Audit agreement | Identical original and audit decision / audited cases |
| Over-action proxy | Reviewed action despite reference audit saying no action / audited no-action reference cases |
| Missed-action proxy | No action despite reference audit requiring action / audited action reference cases |
| Reversal rate | Reversed appeals / resolved appeals; excludes pending |
| Volume signal | Current daily policy count ≥ 15 and ≥ 1.5× the mean of the preceding seven observed policy days |

Filters select **report cohorts**; backlog and outcomes reflect the same snapshot, not a historical queue reconstruction. Group quality percentages are withheld for fewer than 30 relevant cases. Audit and appeal samples are selective; disparities do not establish bias or causation.

## Simulated data and validation

The generator uses a fixed random seed (42) and a 90-day window ending 31 December 2026 at 00:00 UTC. It deliberately models a spam-report surge, different priority targets, review/audit disagreement and incomplete review/appeal queues. These are illustrative assumptions, not claims about real users or platform policies.

The ETL validates identifiers, categories, chronological dependencies and outcome consistency. It rejects two deliberately malformed/duplicate records in the default dataset. The JSON report records accepted/rejected records and table counts. No real content bodies, user identities or personal data are collected. The project does not perform automatic content classification or moderation.

## Testing

```bash
python -m pytest -q
```

SQLite is used for local, portable integration tests. To also run the PostgreSQL integration tests, set `TEST_POSTGRES_URL` to an **isolated test database** (the tests replace the four project tables), then run pytest again. The included GitHub Actions workflow defines a PostgreSQL service, runs tests and uploads an ETL quality report when pushed to a repository.

Local verification: SQLite ETL and SQL integration tests passed, and Streamlit's AppTest rendered the dashboard and changed policy filters correctly. The real PostgreSQL engine was also run in standalone mode: schema, joined view, all 15,000 validated records and the SQL examples executed without errors; key results matched SQLite. **GitHub Actions verification:** [Run #1](https://github.com/sambram23/trustscope-analytics/actions/runs/53113115265) completed successfully against PostgreSQL 16. All 12 tests passed, including PostgreSQL client/server integration tests. The ETL accepted 15,000 of 15,002 synthetic records and uploaded its quality report.

## Repository layout

```
generate.py                Seeded event export generator
etl.py                     CSV validation and transactional load
db.py                      PostgreSQL/SQLite adapters
analytics.py               Parameterized SQL queries
app.py                     Streamlit dashboard
sql/schema.sql             Relational tables and indexes
sql/views.sql              Central case-facts view
sql/analysis_examples.sql  Standalone SQL analysis examples
tests/                     Data and database integration tests
compose.yaml               Local PostgreSQL service
.github/workflows/test.yml CI tests with PostgreSQL
reports/                   Generated ETL quality report
render_preview.py          Optional static preview generator (pip install matplotlib)
```

## Limitations and next steps

A simulated dataset cannot validate real-world moderation quality, fairness or safety outcomes. The export is a fixed snapshot with one review, audit and appeal per case. A production extension could add append-only event ingestion, reviewer assignment history, calibrated sampling, access controls and privacy-preserving retention. Any actual enforcement would require approved policy, trained human reviewers and legal/privacy review.
