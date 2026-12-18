from __future__ import annotations

import csv
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True, slots=True)
class Event:
    user_id: str
    event_name: str
    timestamp: datetime
    segment: str
    source_row: int


@dataclass(slots=True)
class Audit:
    rows_read: int = 0
    valid_rows: int = 0
    missing_user: int = 0
    missing_event: int = 0
    missing_timestamp: int = 0
    invalid_timestamp: int = 0
    exact_duplicate_rows: int = 0
    blank_segment: int = 0


def parse_timestamp(raw: str) -> datetime:
    value = raw.strip()
    if not value:
        raise ValueError("empty timestamp")
    if value.endswith(("Z", "z")):
        value = f"{value[:-1]}+00:00"
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _get(row: dict[str, str | None], name: str) -> str:
    value = row.get(name)
    return str(value or "").strip()


def read_events(
    path: str | Path,
    *,
    user_col: str,
    event_col: str,
    time_col: str,
    segment_col: str | None = None,
) -> tuple[list[Event], Audit, list[str]]:
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"CSV file not found: {source}")
    events: list[Event] = []
    audit = Audit()
    warnings: list[str] = []
    seen: set[tuple[str, str, datetime]] = set()

    with source.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        headers = reader.fieldnames or []
        if not headers:
            raise ValueError("CSV has no header row")
        requested = [user_col, event_col, time_col] + ([segment_col] if segment_col else [])
        missing_columns = [column for column in requested if column and column not in headers]
        if missing_columns:
            raise ValueError(f"CSV is missing requested columns: {', '.join(missing_columns)}")

        for row_number, row in enumerate(reader, start=2):
            audit.rows_read += 1
            user_id = _get(row, user_col)
            event_name = _get(row, event_col)
            raw_time = _get(row, time_col)
            segment = _get(row, segment_col) if segment_col else ""
            invalid = False
            if not user_id:
                audit.missing_user += 1
                invalid = True
            if not event_name:
                audit.missing_event += 1
                invalid = True
            if not raw_time:
                audit.missing_timestamp += 1
                invalid = True
            if invalid:
                continue
            try:
                timestamp = parse_timestamp(raw_time)
            except (ValueError, OverflowError):
                audit.invalid_timestamp += 1
                continue

            duplicate_key = (user_id, event_name, timestamp)
            if duplicate_key in seen:
                audit.exact_duplicate_rows += 1
            else:
                seen.add(duplicate_key)
            if segment_col and not segment:
                audit.blank_segment += 1
            events.append(Event(user_id, event_name, timestamp, segment, row_number))
            audit.valid_rows += 1

    if not events:
        raise ValueError("No valid event rows remain after checking required columns and timestamps")
    if audit.invalid_timestamp:
        warnings.append(f"{audit.invalid_timestamp} row(s) had timestamps that could not be parsed and were excluded.")
    missing_total = audit.missing_user + audit.missing_event + audit.missing_timestamp
    if missing_total:
        warnings.append(f"{missing_total} missing required value(s) were found; affected rows were excluded.")
    if audit.exact_duplicate_rows:
        warnings.append(f"{audit.exact_duplicate_rows} exact duplicate user-event-time row(s) were flagged and retained.")
    return events, audit, warnings


def first_segments(events: Iterable[Event]) -> dict[str, str]:
    result: dict[str, str] = {}
    for event in sorted(events, key=lambda item: (item.timestamp, item.source_row)):
        if event.segment and event.user_id not in result:
            result[event.user_id] = event.segment
    return result
