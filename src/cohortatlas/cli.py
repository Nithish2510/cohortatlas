from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

from . import __version__
from .analytics import analyze
from .ingest import read_events
from .report import render_html, render_summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cohortatlas",
        description="Analyze product journeys and retention from an event CSV.",
        epilog="Example: cohortatlas analyze events.csv --user-col user_id --event-col event_name --time-col timestamp --funnel signup,created,paid",
    )
    parser.add_argument("--version", action="version", version=f"CohortAtlas {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("analyze", help="analyze a CSV and write an offline HTML report")
    command.add_argument("csv", type=Path, help="input CSV; one row per event")
    command.add_argument("--user-col", required=True, help="user identifier column")
    command.add_argument("--event-col", required=True, help="event name column")
    command.add_argument("--time-col", required=True, help="ISO timestamp column")
    command.add_argument("--segment-col", help="optional segment label column")
    command.add_argument("--funnel", help="ordered comma-separated event names")
    command.add_argument("--window-days", type=int, default=30, help="maximum days from first to final funnel event (default: 30)")
    command.add_argument("--cohort-period", choices=("weeks", "months"), default="weeks")
    command.add_argument("--max-cohort-periods", type=int, default=8)
    command.add_argument("--output-dir", type=Path, default=Path("cohortatlas-output"))
    command.add_argument("--title", default="Product journey report", help="report title")
    return parser


def _infer_funnel(events, count: int = 3) -> list[str]:
    counts = Counter(event.event_name for event in events)
    first_seen: dict[str, int] = {}
    for index, event in enumerate(events):
        first_seen.setdefault(event.event_name, index)
    chosen = sorted(counts, key=lambda name: (-counts[name], first_seen[name]))[:count]
    return sorted(chosen, key=lambda name: first_seen[name])


def run_analysis(args: argparse.Namespace) -> int:
    events, audit, ingest_warnings = read_events(
        args.csv,
        user_col=args.user_col,
        event_col=args.event_col,
        time_col=args.time_col,
        segment_col=args.segment_col,
    )
    funnel = [part.strip() for part in args.funnel.split(",") if part.strip()] if args.funnel else _infer_funnel(events)
    result = analyze(
        events,
        audit,
        funnel=funnel,
        window_days=args.window_days,
        cohort_period=args.cohort_period,
        max_cohort_periods=args.max_cohort_periods,
    )
    result["warnings"] = ingest_warnings + result["warnings"]
    result["metadata"]["input_file"] = args.csv.name
    result["metadata"]["funnel"] = funnel
    result["metadata"]["segment_column"] = args.segment_col
    result["metadata"]["cohort_period"] = args.cohort_period
    result["metadata"]["report_title"] = args.title

    args.output_dir.mkdir(parents=True, exist_ok=True)
    html_path = args.output_dir / "cohortatlas-report.html"
    json_path = args.output_dir / "cohortatlas-results.json"
    summary_path = args.output_dir / "cohortatlas-summary.md"
    html_path.write_text(render_html(result, args.title), encoding="utf-8")
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    summary_path.write_text(render_summary(result, args.title), encoding="utf-8")
    print(f"Analyzed {result['metadata']['valid_event_rows']:,} valid events from {result['metadata']['unique_users']:,} users.")
    print(f"Funnel: {' → '.join(funnel)} ({args.window_days}-day window)")
    print(f"HTML report: {html_path.resolve()}")
    print(f"JSON results: {json_path.resolve()}")
    print(f"Summary: {summary_path.resolve()}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return run_analysis(args)
    except (OSError, ValueError, csv.Error) as error:
        print(f"cohortatlas: {error}", file=sys.stderr)
        return 2
