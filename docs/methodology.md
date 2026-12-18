# Methodology and assumptions

## Input event model

Each valid record is represented as `(user, event, timestamp, segment, source_row)`. Timestamps are normalized to UTC. Rows without the three required fields or with a timestamp that cannot be parsed are excluded from behavioral metrics and counted by the audit. Duplicate user-event-timestamp tuples are reported without automatic removal.

For a user whose segment changes, analysis assigns the first non-empty observed segment. That rule is stable and avoids using a later label to describe earlier activity; it does not reconstruct historical entitlement unless the source logs every change correctly.

## Ordered funnel

For each user, the earliest occurrence of stage 1 is the start. Each subsequent stage must have a timestamp strictly later than the previous stage's selected timestamp. All selected stages must fall within `window_days` after the start. The first eligible occurrence is chosen at each step. Counts are unique users, so repeated events do not multiply the conversion count.

Step conversion rate is `users at current step / users at previous step`. Overall conversion is `users at final step / users at first step`. Users with no start event are not in the funnel denominator.

This specification is a product choice, not the only possible definition. A common alternative is an independent window for each step. CohortAtlas uses one window from initial entry so long-running journeys do not receive an unlimited conversion period.

## Retention cohorts

The cohort date is a user's first valid event timestamp, floored to a UTC calendar week (Monday start) or month. Period 0 contains the acquisition week/month. A user is retained in a later period if they have at least one event during that period. The denominator is all users first seen in the cohort.

A period is only displayed if its full duration has elapsed by the maximum valid event timestamp in the dataset. This right-censoring guard prevents a partial latest week from looking like a retention decline. It does not correct for delayed event ingestion.

## Bootstrap interval for median conversion time

For users who complete every configured funnel stage, conversion duration is days from the start event to the final stage. The point estimate is the sample median. A deterministic bootstrap resamples these durations with replacement and reports the 2.5th and 97.5th percentile of bootstrap medians. The random generator has a fixed seed for repeatable output.

The interval summarizes sampling variability under the empirical sample. It is not causal uncertainty, does not repair sample selection, and can be wide for small samples. If there are fewer than two completions, the report leaves the interval blank.

## Segment comparison

Each user's first non-empty segment label is used. Funnel counts and rates are computed within each segment using the same stage ordering and window. The report shows group sizes so small groups are apparent. It does not perform a significance test or recommend a causal intervention.

## Adjacent event transitions

For each user, events are ordered by timestamp and then source row to break ties reproducibly. Every adjacent pair contributes one transition count. The table reports pair counts and distinct user counts. This is a sequence summary; it is not a Markov model and does not infer intent.

## Data-quality signals

- missing required user, event, or timestamp field
- timestamp parse failure
- exact duplicate `(user, event, timestamp)` tuple
- valid date coverage and row counts

The tool does not silently deduplicate records. The analyst decides whether duplicate rows are retries, repeated meaningful actions, or ingestion artifacts.
