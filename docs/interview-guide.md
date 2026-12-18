# CohortAtlas — Interview Guide

## One-minute project introduction

“CohortAtlas is a local-first analytics tool for understanding product journeys from event-level CSV data. It audits input quality, measures an explicitly ordered conversion funnel, builds weekly or monthly retention cohorts, compares first-observed user segments, and summarizes adjacent event transitions. It also estimates a bootstrap interval for median time to conversion and exports a self-contained HTML report with machine-readable JSON. I used Python’s standard library to keep the tool easy to inspect and run. The report separates descriptive association from causal claims and documents the rules behind each metric.”

## Problem and design choices

Product event logs are often reduced to one conversion percentage. That hides timing, repeat activity, differences in cohort maturity, and data issues that can alter the result. CohortAtlas puts those views together and records its assumptions alongside the output.

The implementation favors a transparent, reproducible pipeline:

1. Parse one event per CSV row and normalize timestamps to UTC.
2. Audit incomplete rows, parse failures, and exact duplicates.
3. Build per-user timelines with source-row order as a deterministic tie-breaker.
4. Calculate funnel, cohort, segment, and transition summaries.
5. Render the same results as an offline HTML report, JSON artifact, and concise Markdown summary.

## Technical highlights

- **CSV ingestion:** configurable column names, UTF-8 BOM support, ISO 8601 parsing, and explicit invalid-row accounting.
- **Ordered funnel:** unique users must reach each event after the preceding stage and within one configurable window from the first stage.
- **Retention cohorts:** first-seen week or month, activity-based return rates, and right-censoring for incomplete periods.
- **Uncertainty estimate:** deterministic bootstrap resampling of completed users’ conversion durations, summarized as an interval around the median.
- **Segment comparisons:** first non-empty segment value per user, with group sizes and identical funnel rules.
- **Event transitions:** counts of consecutive, time-ordered events and the number of distinct users represented.
- **Portable reporting:** HTML is generated without JavaScript libraries or external network requests; JSON preserves the calculations for follow-up analysis.

## Questions an interviewer may ask

### How is the funnel conversion window defined?

The timer starts at the user’s first occurrence of the first funnel event. Each next stage must occur strictly later than the prior stage, and every selected stage must fall within the same configured number of days from that initial event. The output reports both step conversion and conversion relative to funnel starters. This is a deliberate definition; a product team could instead choose a separate window for each step.

### Why report both step conversion and overall conversion?

Step conversion shows where users drop between adjacent stages. Overall conversion shows the share of all funnel starters who reached the final stage. They answer different questions and should not be interchanged.

### What does the bootstrap interval mean?

For completed journeys, CohortAtlas repeatedly resamples observed conversion durations with replacement and recalculates their median. The 2.5th and 97.5th percentiles of those bootstrap medians form the reported interval. It describes resampling variability under this empirical sample. It does not remove selection bias, establish causality, or guarantee coverage for every target population.

### Why hide incomplete retention periods?

Recent cohorts may not have had a full week or month in which to return. Comparing those partial windows with completed periods can make recent retention appear artificially low. CohortAtlas displays the baseline cohort and marks later periods only after their full interval has elapsed at the dataset’s latest event time.

### Does a segment conversion gap show that the segment caused the difference?

No. Segment comparisons are descriptive. User tenure, acquisition channel, prior activity, or other variables may differ between groups. A causal question would need a stronger design, such as a randomized experiment or a carefully justified causal model.

### Why flag duplicate rows instead of deleting them?

Two identical event rows could be an ingestion retry or two meaningful repeated actions, depending on how the product emits events. Automatically deleting them makes an unverified assumption. CohortAtlas reports the duplicate count and retains those rows so the analyst can decide whether to deduplicate for the specific source.

### How do you handle timestamps without a timezone?

The parser treats a timezone-naive ISO timestamp as UTC, then normalizes all parsed values to UTC. For a production dataset, the source timezone should be confirmed; incorrectly interpreting local timestamps can shift events across day or cohort boundaries.

### Why use the first-observed segment label?

It gives each user one stable label and avoids using a later segment value to rewrite earlier history. This is still only an approximation if segment membership changes. A production analysis should model effective-dated changes when the source data records them.

### What are the main scalability limits?

The first version keeps events and user journeys in memory and uses the Python standard library. That makes the logic accessible but is not designed for very large event tables. A DuckDB or database-backed adapter could preserve the report schema while moving grouping and time-window work into a columnar engine.

## Limitations and next steps

- Funnel results depend on event definitions, event ordering, and the selected time window.
- The bootstrap interval reflects the observed completion sample and does not address selection bias.
- Retention assumes the event stream is complete through its maximum timestamp.
- Segment comparisons and event transitions are observational summaries, not causal evidence.
- Very large CSV files can exceed the practical limits of an in-memory implementation.
- Useful extensions include configurable step-level windows, stratified bootstrap intervals, survival analysis, acquisition-source dimensions, and a DuckDB execution backend.

## A concise closing statement

“My main focus was making the analysis auditable: the funnel rule, cohort maturity, segment assignment, duplicate handling, and uncertainty estimate are all explicit. That makes the report more useful for asking the next question, while keeping the interpretation within what observational event data can support.”
