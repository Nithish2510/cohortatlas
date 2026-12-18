# CohortAtlas

**Read the journey behind the event log.** CohortAtlas is a local-first Python analytics project that turns a plain event CSV into a self-contained product journey report. It combines cohort retention, ordered funnel analysis, conversion-time uncertainty, segment comparison, event transitions, and a data-quality audit in one reproducible run.

There are no API keys, database, telemetry, or third-party runtime packages. The report is a standalone HTML file that opens offline.

## Why this project is different

Many portfolio exercises stop at a funnel percentage. CohortAtlas asks what happened before and after the funnel: when users first arrived, whether they returned over time, which events tend to follow each other, how segments differ, and how much uncertainty sits around a small sample. It also makes the event ordering and inclusion rules visible so a headline number can be challenged.

It is an observational analytics tool. Segment differences and event sequences show associations, not proof that an event caused conversion.

## What it analyzes

- **Data audit:** invalid timestamps, blank identifiers, duplicate user-event-time rows, event volume, and date coverage.
- **Journey summary:** distinct users, event count, active days, first and last observed events.
- **Ordered funnel:** each stage must happen after the previous stage, within a configurable number of days from the first stage. Every step reports the number and share of starting users.
- **Weekly retention:** signup-week cohorts and later active weeks, with cohort sizes and retention rates shown separately.
- **Conversion time:** median elapsed days between the first funnel event and final conversion, with a deterministic bootstrap interval for the median.
- **Segment comparison:** first-observed segment per user, stage conversion, and sample sizes.
- **Event transitions:** common adjacent event pairs in each user's time-ordered activity.
- **Offline report:** charts and tables rendered into one portable HTML file; a JSON artifact keeps the computed results machine-readable.

## Requirements

- Python 3.10 or newer
- Standard library only

## Quick start

From this project folder, generate the demo data and analyze it:

```bash
python examples/generate_demo.py
python -m cohortatlas analyze examples/data/demo_events.csv \
  --user-col user_id --event-col event_name --time-col timestamp \
  --segment-col plan --funnel signup,project_created,invite_sent,paid \
  --window-days 30 --output-dir reports/demo
```

If the package is not installed yet, run from the repository root with `PYTHONPATH=src`:

```bash
# PowerShell
$env:PYTHONPATH = "src"
python -m cohortatlas analyze examples/data/demo_events.csv --user-col user_id --event-col event_name --time-col timestamp --segment-col plan --funnel signup,project_created,invite_sent,paid --window-days 30 --output-dir reports/demo
```

The command prints paths to `cohortatlas-report.html`, `cohortatlas-results.json`, and `cohortatlas-summary.md`.

## Analyze your own event CSV

```bash
python -m cohortatlas analyze events.csv \
  --user-col account_id \
  --event-col action \
  --time-col occurred_at \
  --segment-col plan_name \
  --funnel registered,created_first_board,invited_teammate,subscribed \
  --window-days 21 \
  --cohort-period weeks \
  --max-cohort-periods 8 \
  --output-dir reports/my-analysis
```

The segment column is optional. If `--funnel` is omitted, CohortAtlas uses the three most common events in order of first appearance in the file; specify a funnel for a meaningful product question.

### CSV expectations

One row represents one event. The user, event, and timestamp columns must be named with the corresponding `--*-col` flags. Timestamps accept ISO 8601 values such as `2025-02-01T09:15:00Z` and `2025-02-01 09:15:00`. A segment value is treated as the user's first observed segment for the analysis.

Rows with missing user/event/time fields or invalid timestamps are excluded from behavioral metrics and counted in the audit. Exact duplicate user-event-timestamp rows are flagged but retained by default because the analyst may need to decide whether repeats are legitimate.

## Reading the results carefully

- The funnel conversion window starts at the first funnel event for each user. A later stage must occur after the previous stage and no later than `--window-days` after that first event.
- Funnel stage counts are users that reached each ordered stage. Step conversion is conditional on reaching the prior stage; overall conversion is relative to users who started.
- Weekly cohorts start on Monday in UTC. A later period is counted as observed only when that full seven-day interval has elapsed by the dataset's latest timestamp; incomplete periods appear as `—`.
- The bootstrap interval describes resampling uncertainty for the median conversion time in this sample. It does not account for selection bias or guarantee population coverage.
- Segment labels use the first non-empty segment value seen for a user, avoiding a later plan change from rewriting earlier history. Segment differences are descriptive, not causal.
- Event transitions count consecutive observed events per user, not proof of a behavioral path that caused the next event.

## Interview-ready summary

“I built CohortAtlas, a Python tool for analyzing event-level product journeys. It validates event logs, applies an explicit ordered conversion window, calculates weekly retention cohorts, compares first-observed segments, and estimates a bootstrap interval around median conversion time. It generates an offline HTML report and machine-readable JSON. I chose standard-library Python to keep ingestion and deployment simple, and I clearly label observational results so correlation is not presented as causation.”

## Project layout

```text
cohortatlas/
├── README.md
├── pyproject.toml
├── src/cohortatlas/
│   ├── __init__.py
│   ├── __main__.py
│   ├── analytics.py
│   ├── cli.py
│   ├── ingest.py
│   └── report.py
├── examples/
│   └── generate_demo.py
└── docs/
    ├── methodology.md
    └── interview-guide.md
```

## License

MIT. See [LICENSE](LICENSE).
