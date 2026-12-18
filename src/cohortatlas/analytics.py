from __future__ import annotations

import math
import random
import statistics
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Iterable

from .ingest import Audit, Event, first_segments

BOOTSTRAP_SEED = 271828


def _week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _month_start(day: date) -> date:
    return date(day.year, day.month, 1)


def _add_months(day: date, months: int) -> date:
    ordinal = day.year * 12 + (day.month - 1) + months
    year, month0 = divmod(ordinal, 12)
    return date(year, month0 + 1, 1)


def _period_index(origin: date, current: date, kind: str) -> int:
    if kind == "weeks":
        return max(0, (current - origin).days // 7)
    return max(0, (current.year - origin.year) * 12 + current.month - origin.month)


def _period_start(origin: date, index: int, kind: str) -> date:
    if kind == "weeks":
        return origin + timedelta(days=7 * index)
    return _add_months(origin, index)


def _period_end(start: date, kind: str) -> date:
    return start + timedelta(days=7) if kind == "weeks" else _add_months(start, 1)


def _cohort_label(day: date, kind: str) -> str:
    return day.isoformat() if kind == "weeks" else day.strftime("%Y-%m")


def _user_journeys(events: Iterable[Event]) -> tuple[dict[str, list[Event]], dict[str, str]]:
    journeys: dict[str, list[Event]] = defaultdict(list)
    for event in events:
        journeys[event.user_id].append(event)
    for journey in journeys.values():
        journey.sort(key=lambda item: (item.timestamp, item.source_row))
    return dict(journeys), first_segments(events)


def _funnel(
    journeys: dict[str, list[Event]],
    funnel: list[str],
    window_days: int,
) -> dict[str, object]:
    stage_counts = [0] * len(funnel)
    converted_days: list[float] = []
    user_stages: dict[str, list[datetime | None]] = {}
    deadline = timedelta(days=window_days)

    for user_id, journey in journeys.items():
        chosen: list[datetime | None] = [None] * len(funnel)
        if not funnel:
            user_stages[user_id] = chosen
            continue
        first = next((event.timestamp for event in journey if event.event_name == funnel[0]), None)
        if first is None:
            user_stages[user_id] = chosen
            continue
        chosen[0] = first
        stage_counts[0] += 1
        previous = first
        for index, stage_name in enumerate(funnel[1:], start=1):
            stage = next((event.timestamp for event in journey if event.event_name == stage_name and previous < event.timestamp <= first + deadline), None)
            if stage is None:
                break
            chosen[index] = stage
            stage_counts[index] += 1
            previous = stage
        if all(item is not None for item in chosen):
            elapsed = (chosen[-1] - chosen[0]).total_seconds() / 86_400
            converted_days.append(elapsed)
        user_stages[user_id] = chosen

    stages = []
    for index, name in enumerate(funnel):
        previous_count = stage_counts[index - 1] if index else stage_counts[index]
        count = stage_counts[index]
        stages.append({
            "name": name,
            "users": count,
            "from_previous": count / previous_count if previous_count else 0.0,
            "from_start": count / stage_counts[0] if stage_counts and stage_counts[0] else 0.0,
        })

    median = statistics.median(converted_days) if converted_days else None
    interval = _bootstrap_median_interval(converted_days) if len(converted_days) >= 2 else None
    return {
        "stages": stages,
        "starting_users": stage_counts[0] if stage_counts else 0,
        "completed_users": stage_counts[-1] if stage_counts else 0,
        "overall_conversion": stage_counts[-1] / stage_counts[0] if stage_counts and stage_counts[0] else 0.0,
        "window_days": window_days,
        "conversion_time_days": {"median": median, "interval_95": interval, "completed_users": len(converted_days)},
        "user_stages": user_stages,
    }


def _bootstrap_median_interval(values: list[float], replicates: int = 2000) -> list[float] | None:
    if len(values) < 2:
        return None
    rng = random.Random(BOOTSTRAP_SEED)
    medians = [statistics.median(rng.choices(values, k=len(values))) for _ in range(replicates)]
    medians.sort()
    lower = medians[math.floor(0.025 * (replicates - 1))]
    upper = medians[math.ceil(0.975 * (replicates - 1))]
    return [lower, upper]


def _retention(
    journeys: dict[str, list[Event]],
    latest: datetime,
    kind: str,
    max_periods: int,
) -> dict[str, object]:
    cohort_users: dict[date, set[str]] = defaultdict(set)
    activity: dict[str, set[date]] = {}
    for user_id, journey in journeys.items():
        first_day = journey[0].timestamp.date()
        origin = _week_start(first_day) if kind == "weeks" else _month_start(first_day)
        cohort_users[origin].add(user_id)
        activity[user_id] = {event.timestamp.date() for event in journey}

    cohorts = []
    for origin in sorted(cohort_users):
        users = cohort_users[origin]
        row = {"cohort": _cohort_label(origin, kind), "start": origin.isoformat(), "size": len(users), "periods": []}
        for period in range(max_periods):
            start = _period_start(origin, period, kind)
            end = _period_end(start, kind)
            complete = period == 0 or end <= latest.date() + timedelta(days=1)
            if not complete:
                row["periods"].append(None)
                continue
            retained = sum(
                1 for user_id in users
                if any(start <= active_day < end for active_day in activity[user_id])
            )
            row["periods"].append({"users": retained, "rate": retained / len(users) if users else 0.0})
        cohorts.append(row)
    return {"kind": kind, "periods": max_periods, "cohorts": cohorts}


def _segment_results(
    journeys: dict[str, list[Event]],
    segments: dict[str, str],
    funnel: list[str],
    window_days: int,
) -> list[dict[str, object]]:
    by_segment: dict[str, dict[str, list[Event]]] = defaultdict(dict)
    for user_id, journey in journeys.items():
        segment = segments.get(user_id)
        if segment:
            by_segment[segment][user_id] = journey
    rows = []
    for segment, group in sorted(by_segment.items(), key=lambda item: (-len(item[1]), item[0].casefold())):
        result = _funnel(group, funnel, window_days)
        rows.append({
            "segment": segment,
            "users": len(group),
            "starting_users": result["starting_users"],
            "completed_users": result["completed_users"],
            "conversion_rate": result["overall_conversion"],
        })
    return rows


def _transitions(journeys: dict[str, list[Event]], limit: int = 15) -> list[dict[str, object]]:
    pairs: Counter[tuple[str, str]] = Counter()
    users: dict[tuple[str, str], set[str]] = defaultdict(set)
    for user_id, journey in journeys.items():
        for left, right in zip(journey, journey[1:]):
            pair = (left.event_name, right.event_name)
            pairs[pair] += 1
            users[pair].add(user_id)
    return [
        {"from": left, "to": right, "transitions": count, "users": len(users[(left, right)])}
        for (left, right), count in sorted(pairs.items(), key=lambda item: (-item[1], item[0]))[:limit]
    ]


def analyze(
    events: list[Event],
    audit: Audit,
    *,
    funnel: list[str],
    window_days: int = 30,
    cohort_period: str = "weeks",
    max_cohort_periods: int = 8,
) -> dict[str, object]:
    if not events:
        raise ValueError("Analysis requires at least one valid event")
    if not funnel or any(not stage.strip() for stage in funnel):
        raise ValueError("Funnel must contain at least one non-empty event name")
    if len(set(funnel)) != len(funnel):
        raise ValueError("Funnel event names must be unique and ordered")
    if window_days < 1:
        raise ValueError("window_days must be at least 1")
    if cohort_period not in {"weeks", "months"}:
        raise ValueError("cohort_period must be 'weeks' or 'months'")
    if max_cohort_periods < 2 or max_cohort_periods > 36:
        raise ValueError("max_cohort_periods must be between 2 and 36")

    events = sorted(events, key=lambda item: (item.timestamp, item.source_row))
    journeys, segments = _user_journeys(events)
    start = events[0].timestamp
    end = events[-1].timestamp
    event_counts = Counter(event.event_name for event in events)
    daily_users: dict[str, set[str]] = defaultdict(set)
    for event in events:
        daily_users[event.timestamp.date().isoformat()].add(event.user_id)

    funnel_result = _funnel(journeys, funnel, window_days)
    funnel_result.pop("user_stages", None)
    retention = _retention(journeys, end, cohort_period, max_cohort_periods)
    stage_events_missing = [stage for stage in funnel if stage not in event_counts]
    warnings = []
    if stage_events_missing:
        warnings.append(f"Funnel event(s) absent from valid rows: {', '.join(stage_events_missing)}.")
    if funnel_result["starting_users"] == 0:
        warnings.append("No user reached the first funnel stage; conversion rates are zero.")
    if len(events) < 30:
        warnings.append("Fewer than 30 valid events are available; treat subgroup patterns as especially exploratory.")

    return {
        "metadata": {
            "project": "CohortAtlas",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "first_event_utc": start.isoformat(timespec="seconds"),
            "last_event_utc": end.isoformat(timespec="seconds"),
            "date_coverage_days": (end.date() - start.date()).days + 1,
            "valid_event_rows": len(events),
            "unique_users": len(journeys),
            "distinct_event_names": len(event_counts),
            "segment_users": len(segments),
        },
        "audit": {
            "rows_read": audit.rows_read,
            "valid_rows": audit.valid_rows,
            "missing_user": audit.missing_user,
            "missing_event": audit.missing_event,
            "missing_timestamp": audit.missing_timestamp,
            "invalid_timestamp": audit.invalid_timestamp,
            "exact_duplicate_rows": audit.exact_duplicate_rows,
            "blank_segment": audit.blank_segment,
            "event_counts": [{"event": name, "count": count} for name, count in event_counts.most_common()],
            "active_users_by_day": [{"date": day, "users": len(user_ids)} for day, user_ids in sorted(daily_users.items())],
        },
        "funnel": funnel_result,
        "retention": retention,
        "segments": _segment_results(journeys, segments, funnel, window_days),
        "transitions": _transitions(journeys),
        "warnings": warnings,
    }
