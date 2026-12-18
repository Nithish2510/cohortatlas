"""Generate a deterministic, fictional product event log for CohortAtlas."""

from __future__ import annotations

import csv
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path


SEED = 20260314
USERS = 480
BASE = datetime(2025, 1, 6, 9, 0, tzinfo=timezone.utc)
PLANS = ("starter", "team", "education")


def generate_rows() -> list[dict[str, str]]:
    rng = random.Random(SEED)
    rows: list[dict[str, str]] = []
    for number in range(1, USERS + 1):
        user = f"u{number:04d}"
        plan = rng.choices(PLANS, weights=(58, 29, 13), k=1)[0]
        joined = BASE + timedelta(days=rng.randrange(105), hours=rng.randrange(9))
        events: list[tuple[datetime, str]] = [(joined, "signup")]

        create_probability = {"starter": .61, "team": .79, "education": .73}[plan]
        created = rng.random() < create_probability
        if created:
            project_time = joined + timedelta(hours=rng.randint(2, 84))
            events.append((project_time, "project_created"))
            invite_probability = {"starter": .31, "team": .66, "education": .51}[plan]
            invited = rng.random() < invite_probability
            if invited:
                invite_time = project_time + timedelta(hours=rng.randint(6, 120))
                events.append((invite_time, "invite_sent"))
                paid_probability = {"starter": .25, "team": .49, "education": .38}[plan]
                if rng.random() < paid_probability:
                    paid_time = invite_time + timedelta(days=rng.randint(1, 16))
                    events.append((paid_time, "paid"))

        weeks_available = max(1, min(15, (BASE + timedelta(days=111) - joined).days // 7))
        for week in range(weeks_available):
            if week == 0:
                active_probability = .69 if created else .38
            else:
                base_retention = {"starter": .39, "team": .63, "education": .56}[plan]
                decay = .89 ** max(0, week - 1)
                active_probability = base_retention * decay + (.17 if any(name == "paid" for _, name in events) else 0)
            if rng.random() >= min(.92, active_probability):
                continue
            active_time = joined + timedelta(days=week * 7 + rng.randint(0, 5), hours=rng.randrange(10))
            if active_time <= joined:
                active_time = joined + timedelta(minutes=15)
            event_name = rng.choices(
                ("board_view", "task_completed", "comment_added", "report_exported"),
                weights=(40, 34, 19, 7),
                k=1,
            )[0]
            events.append((active_time, event_name))
            if event_name == "task_completed" and rng.random() < .24:
                events.append((active_time + timedelta(minutes=rng.randint(3, 70)), "comment_added"))

        for timestamp, event_name in events:
            rows.append({
                "user_id": user,
                "event_name": event_name,
                "timestamp": timestamp.isoformat(timespec="seconds").replace("+00:00", "Z"),
                "plan": plan,
            })

    rows.sort(key=lambda row: (row["timestamp"], row["user_id"], row["event_name"]))
    return rows


def main() -> None:
    destination = Path(__file__).parent / "data" / "demo_events.csv"
    destination.parent.mkdir(parents=True, exist_ok=True)
    rows = generate_rows()
    with destination.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=("user_id", "event_name", "timestamp", "plan"))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows):,} fictional events for {USERS} users to {destination}")


if __name__ == "__main__":
    main()
