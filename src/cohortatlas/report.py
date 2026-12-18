from __future__ import annotations

import html
from datetime import datetime
from typing import Any


def _e(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.1f}%"


def _number(value: float | int | None, digits: int = 1) -> str:
    return "—" if value is None else f"{value:,.{digits}f}"


def _bar_chart(items: list[dict[str, Any]], key: str, label: str) -> str:
    if not items:
        return '<p class="empty">No values to chart.</p>'
    maximum = max((item[key] for item in items), default=0) or 1
    width, left, right, top, bottom = 760, 46, 15, 14, 38
    plot_w, plot_h = width - left - right, 180
    count = len(items)
    band = plot_w / count
    gap = max(2, band * 0.2)
    bars = []
    labels = []
    for index, item in enumerate(items):
        height = plot_h * item[key] / maximum
        x = left + index * band + gap / 2
        y = top + plot_h - height
        bar_w = max(2, band - gap)
        title = _e(f"{item[label]}: {item[key]}")
        bars.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{height:.1f}" rx="3" class="chart-bar"><title>{title}</title></rect>')
        if count <= 22 or index % max(1, count // 16) == 0:
            labels.append(f'<text x="{x + bar_w/2:.1f}" y="{top + plot_h + 18}" class="axis-label" text-anchor="middle">{_e(str(item[label])[-5:])}</text>')
    grid = []
    for fraction in (0, .25, .5, .75, 1):
        y = top + plot_h * (1 - fraction)
        value = maximum * fraction
        grid.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width-right}" y2="{y:.1f}" class="grid-line"/><text x="{left-8}" y="{y+3:.1f}" class="axis-label" text-anchor="end">{value:.0f}</text>')
    return f'<svg class="bar-chart" viewBox="0 0 {width} {top+plot_h+bottom}" role="img" aria-label="{_e(label)} { _e(key) } chart">{"".join(grid)}{"".join(bars)}{"".join(labels)}</svg>'


def _funnel_table(result: dict[str, Any]) -> str:
    stages = result["funnel"]["stages"]
    if not stages:
        return '<p class="empty">No funnel stages.</p>'
    maximum = max((stage["users"] for stage in stages), default=1) or 1
    rows = []
    for index, stage in enumerate(stages):
        width = stage["users"] / maximum * 100
        rows.append(
            f'<tr><td><span class="stage-number">{index+1:02}</span></td>'
            f'<td><strong>{_e(stage["name"])}</strong><div class="funnel-track"><i style="width:{width:.2f}%"></i></div></td>'
            f'<td>{stage["users"]:,}</td><td>{_pct(stage["from_previous"])}</td><td>{_pct(stage["from_start"])}</td></tr>'
        )
    return '<div class="table-scroll"><table><thead><tr><th>STEP</th><th>EVENT</th><th>USERS</th><th>FROM PRIOR</th><th>FROM START</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table></div>'


def _retention_table(retention: dict[str, Any]) -> str:
    periods = retention["periods"]
    header = "".join(f'<th>P{index}</th>' for index in range(periods))
    rows = []
    for cohort in retention["cohorts"]:
        cells = []
        for point in cohort["periods"]:
            if point is None:
                cells.append('<td class="censored">—</td>')
            else:
                opacity = max(.08, min(.78, point["rate"] * .74))
                color = f"rgba(85, 221, 175, {opacity:.2f})"
                cells.append(f'<td style="--cell:{color}" title="{point["users"]} users">{_pct(point["rate"])}</td>')
        rows.append(f'<tr><th scope="row">{_e(cohort["cohort"])}<small>n={cohort["size"]}</small></th>{"".join(cells)}</tr>')
    if not rows:
        return '<p class="empty">No cohorts available.</p>'
    return f'<div class="table-scroll"><table class="retention-table"><thead><tr><th>COHORT</th>{header}</tr></thead><tbody>{"".join(rows)}</tbody></table></div><p class="table-note">P0 is the cohort baseline. Later incomplete periods are right-censored and shown as —.</p>'


def _segments_table(segments: list[dict[str, Any]]) -> str:
    if not segments:
        return '<p class="empty">No segment labels were provided.</p>'
    rows = "".join(
        f'<tr><td><strong>{_e(item["segment"])}</strong></td><td>{item["users"]:,}</td><td>{item["starting_users"]:,}</td><td>{item["completed_users"]:,}</td><td>{_pct(item["conversion_rate"])}</td></tr>'
        for item in segments
    )
    return f'<div class="table-scroll"><table><thead><tr><th>FIRST OBSERVED SEGMENT</th><th>USERS</th><th>STARTED</th><th>COMPLETED</th><th>CONVERSION</th></tr></thead><tbody>{rows}</tbody></table></div>'


def _transition_table(transitions: list[dict[str, Any]]) -> str:
    if not transitions:
        return '<p class="empty">No adjacent event pairs were found.</p>'
    rows = "".join(
        f'<tr><td><code>{_e(item["from"])}</code></td><td class="arrow">→</td><td><code>{_e(item["to"])}</code></td><td>{item["transitions"]:,}</td><td>{item["users"]:,}</td></tr>'
        for item in transitions
    )
    return f'<div class="table-scroll"><table><thead><tr><th>FROM</th><th></th><th>TO</th><th>TRANSITIONS</th><th>USERS</th></tr></thead><tbody>{rows}</tbody></table></div>'


def render_html(result: dict[str, Any], title: str = "Product journey report") -> str:
    meta = result["metadata"]
    audit = result["audit"]
    funnel = result["funnel"]
    conversion = funnel["conversion_time_days"]
    interval = conversion["interval_95"]
    interval_text = f"{_number(interval[0])}–{_number(interval[1])} days" if interval else "Not enough completed journeys"
    event_chart = _bar_chart(audit["event_counts"][:14], "count", "event")
    active_items = audit["active_users_by_day"][-45:]
    active_chart = _bar_chart(active_items, "users", "date")
    quality_items = [
        ("Input rows", audit["rows_read"]), ("Valid event rows", audit["valid_rows"]),
        ("Missing user", audit["missing_user"]), ("Missing event", audit["missing_event"]),
        ("Missing timestamp", audit["missing_timestamp"]), ("Invalid timestamp", audit["invalid_timestamp"]),
        ("Exact duplicates · retained", audit["exact_duplicate_rows"]), ("Blank segment", audit["blank_segment"]),
    ]
    quality = "".join(f'<div><span>{_e(label)}</span><strong>{value:,}</strong></div>' for label, value in quality_items)
    warnings = "".join(f'<li>{_e(item)}</li>' for item in result["warnings"])
    stage_names = " → ".join(funnel_stage["name"] for funnel_stage in funnel["stages"])
    generated = meta["generated_at_utc"].replace("T", " ").replace("+00:00", " UTC")
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="light"><title>{_e(title)} · CohortAtlas</title>
<style>
:root{{--ink:#172c32;--muted:#61757a;--line:#dce7e4;--paper:#f3f7f5;--white:#fff;--mint:#27a882;--mint-dark:#126c58;--mint-soft:#e4f5ee;--amber:#d69b45;--rose:#c96f66;font-family:Inter,"Segoe UI",Arial,sans-serif;color:var(--ink);background:var(--paper);font-synthesis:none;text-rendering:optimizeLegibility;-webkit-font-smoothing:antialiased}}
*{{box-sizing:border-box}}body{{margin:0}}.wrap{{width:min(1160px,calc(100% - 34px));margin:0 auto;padding:30px 0 46px}}.mast{{display:flex;align-items:center;justify-content:space-between;padding-bottom:18px;border-bottom:1px solid var(--line)}}.brand{{display:flex;align-items:center;gap:10px;font-weight:800;letter-spacing:-.4px}}.logo{{display:grid;place-items:center;width:34px;height:34px;border-radius:10px;color:#fff;background:var(--mint-dark);font-size:16px}}.brand small{{display:block;margin-top:2px;color:var(--muted);font-size:8px;letter-spacing:1.5px}}.generated{{color:var(--muted);font-size:10px}}.hero{{display:flex;align-items:flex-end;justify-content:space-between;gap:22px;padding:28px 0 20px}}.eyebrow{{margin:0 0 7px;color:var(--mint-dark);font-size:9px;font-weight:800;letter-spacing:1.35px}}h1,h2,h3,p{{margin-top:0}}h1{{margin-bottom:7px;font-size:clamp(27px,4vw,39px);letter-spacing:-1.4px}}.subtitle{{max-width:700px;margin:0;color:var(--muted);font-size:12px;line-height:1.6}}.hero-chip{{min-width:130px;padding:12px 15px;border:1px solid #c8e4d8;border-radius:12px;background:var(--mint-soft)}}.hero-chip span,.hero-chip strong{{display:block}}.hero-chip span{{color:#477868;font-size:8px;font-weight:800;letter-spacing:1px}}.hero-chip strong{{margin-top:5px;color:var(--mint-dark);font-size:16px}}.stat-grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:12px}}.stat{{padding:15px;border:1px solid var(--line);border-radius:12px;background:var(--white)}}.stat span{{display:block;color:var(--muted);font-size:9px}}.stat strong{{display:block;margin-top:6px;font-size:23px;letter-spacing:-.7px}}.stat small{{display:block;margin-top:3px;color:#91a09f;font-size:8px}}.grid{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}.panel{{min-width:0;padding:17px;border:1px solid var(--line);border-radius:13px;background:var(--white)}}.panel.wide{{grid-column:1/-1}}.section-head{{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;margin-bottom:12px}}.section-head h2{{margin:0;font-size:15px;letter-spacing:-.2px}}.section-head p{{margin:4px 0 0;color:var(--muted);font-size:9px}}.section-tag{{padding:5px 7px;border-radius:6px;color:#477868;background:#eaf6f0;font-size:7px;font-weight:800;letter-spacing:.7px;white-space:nowrap}}.chart{{width:100%;height:auto;overflow:visible}}.chart-bar{{fill:#38b991}}.chart-bar:nth-of-type(3n){{fill:#73cbb0}}.grid-line{{stroke:#eaf0ed;stroke-width:1}}.axis-label{{fill:#82918f;font-size:8px}}.table-scroll{{overflow-x:auto}}table{{width:100%;border-collapse:collapse;white-space:nowrap}}th{{padding:9px 8px;border-bottom:1px solid var(--line);color:#879694;font-size:7px;font-weight:800;letter-spacing:.65px;text-align:left}}td{{padding:9px 8px;border-bottom:1px solid #edf1ef;color:#536567;font-size:9px}}tr:last-child td{{border-bottom:0}}td strong{{color:#263b3e}}.stage-number{{display:grid;place-items:center;width:21px;height:21px;border:1px solid #d3e9df;border-radius:6px;color:var(--mint-dark);background:#f0faf5;font:8px Consolas,monospace}}.funnel-track{{width:min(220px,30vw);height:4px;overflow:hidden;margin-top:6px;border-radius:4px;background:#edf2ef}}.funnel-track i{{display:block;height:100%;border-radius:inherit;background:var(--mint)}}.retention-table td{{min-width:54px;background:var(--cell);text-align:center;font-size:8px}}.retention-table th[scope=row]{{min-width:130px;color:#354b4b;font-size:8px}}.retention-table th small{{display:block;margin-top:3px;color:#8a9996;font-size:7px;font-weight:500}}.retention-table .censored{{color:#aab5b2;background:#f5f7f6}}.table-note{{margin:9px 0 0;color:#83918f;font-size:8px;line-height:1.5}}.conversion-card{{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:12px}}.conversion-card div{{padding:12px;border:1px solid #e3ece7;border-radius:9px;background:#f8fbf9}}.conversion-card span{{display:block;color:#71827d;font-size:8px}}.conversion-card strong{{display:block;margin-top:5px;color:#236e59;font-size:16px}}.quality-grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:7px}}.quality-grid div{{padding:10px;border:1px solid #e8eeeb;border-radius:8px;background:#fbfcfb}}.quality-grid span,.quality-grid strong{{display:block}}.quality-grid span{{color:#72817e;font-size:8px}}.quality-grid strong{{margin-top:5px;font:12px Consolas,monospace}}.warnings{{margin:11px 0 0;padding:10px 12px 10px 26px;border:1px solid #efe1c7;border-radius:8px;color:#816b4b;background:#fffaf0;font-size:8px;line-height:1.6}}.warnings li+li{{margin-top:3px}}.quiet-note{{margin:10px 0 0;padding:10px;border-left:3px solid #d3e9df;color:#637371;background:#f7faf8;font-size:8px;line-height:1.6}}.quiet-note strong{{color:#385d50}}code{{padding:2px 5px;border-radius:4px;color:#286c58;background:#eef7f2;font:8px Consolas,monospace}}.footer{{display:flex;justify-content:space-between;gap:10px;margin-top:16px;padding-top:13px;border-top:1px solid var(--line);color:#81908c;font-size:8px}}.empty{{padding:20px;color:#879592;font-size:9px}}@media(max-width:760px){{.hero{{align-items:flex-start;flex-direction:column}}.stat-grid{{grid-template-columns:1fr 1fr}}.grid{{grid-template-columns:1fr}}.panel.wide{{grid-column:auto}}.quality-grid{{grid-template-columns:1fr 1fr}}.generated{{max-width:130px;text-align:right}}.footer{{flex-direction:column}}}}@media print{{:root{{background:#fff}}.wrap{{width:100%;padding:0}}.panel,.stat{{break-inside:avoid;box-shadow:none}}.grid{{gap:8px}}}}
</style></head><body><main class="wrap">
<header class="mast"><div class="brand"><span class="logo">CA</span><span>CohortAtlas<small>JOURNEY INTELLIGENCE</small></span></div><span class="generated">Generated { _e(generated) }</span></header>
<section class="hero"><div><p class="eyebrow">PRODUCT DATA SCIENCE · EVENT JOURNEYS</p><h1>{_e(title)}</h1><p class="subtitle">A reproducible readout of who arrived, what they did next, and how many returned. Funnel window: {funnel["window_days"]} days. Segment and transition views are descriptive associations.</p></div><div class="hero-chip"><span>OVERALL CONVERSION</span><strong>{_pct(funnel["overall_conversion"])}</strong></div></section>
<section class="stat-grid"><article class="stat"><span>Unique users</span><strong>{meta["unique_users"]:,}</strong><small>{meta["segment_users"]:,} with a segment label</small></article><article class="stat"><span>Valid event rows</span><strong>{meta["valid_event_rows"]:,}</strong><small>{audit["distinct_event_names"] if "distinct_event_names" in audit else meta["distinct_event_names"]} event names</small></article><article class="stat"><span>Funnel starters</span><strong>{funnel["starting_users"]:,}</strong><small>Reached {_e(funnel["stages"][0]["name"] if funnel["stages"] else "no stage")}</small></article><article class="stat"><span>Completed journey</span><strong>{funnel["completed_users"]:,}</strong><small>Reached the final ordered stage</small></article></section>
<div class="grid">
<section class="panel"><div class="section-head"><div><h2>Event mix</h2><p>Most frequent event names</p></div><span class="section-tag">TOP EVENTS</span></div>{event_chart}</section>
<section class="panel"><div class="section-head"><div><h2>Daily active users</h2><p>Distinct users with at least one event · latest 45 days</p></div><span class="section-tag">DAU</span></div>{active_chart}</section>
<section class="panel wide"><div class="section-head"><div><h2>Ordered conversion funnel</h2><p>{_e(stage_names)} · each next stage must occur later than the prior stage</p></div><span class="section-tag">{funnel["window_days"]}-DAY WINDOW</span></div>{_funnel_table(result)}<div class="conversion-card"><div><span>Median start → completion</span><strong>{_number(conversion["median"])} days</strong></div><div><span>Bootstrap interval for median · 95%</span><strong>{_e(interval_text)}</strong></div></div><p class="quiet-note"><strong>How to read this:</strong> step conversion is conditional on users at the previous step; overall conversion uses funnel starters. The interval summarizes resampling variability in completed journeys; it is not a causal estimate.</p></section>
<section class="panel wide"><div class="section-head"><div><h2>{_e(result["retention"]["kind"].title())} cohort retention</h2><p>First-seen cohort · return activity by later period</p></div><span class="section-tag">{_e(result["retention"]["kind"].upper())}</span></div>{_retention_table(result["retention"])}</section>
<section class="panel"><div class="section-head"><div><h2>Segment comparison</h2><p>First observed label per user · same funnel rule</p></div><span class="section-tag">DESCRIPTIVE</span></div>{_segments_table(result["segments"])}<p class="quiet-note">A difference between segments is an association. User mix, tenure, and acquisition source may explain part of it.</p></section>
<section class="panel"><div class="section-head"><div><h2>Common next events</h2><p>Adjacent events within one user's sorted journey</p></div><span class="section-tag">TRANSITIONS</span></div>{_transition_table(result["transitions"])}<p class="quiet-note">A transition count describes observed order; it does not show that one event caused another.</p></section>
<section class="panel wide"><div class="section-head"><div><h2>Data quality</h2><p>Invalid rows are excluded; exact duplicates are kept and flagged.</p></div><span class="section-tag">AUDIT</span></div><div class="quality-grid">{quality}</div>{f'<ul class="warnings">{warnings}</ul>' if warnings else '<p class="quiet-note"><strong>No audit warnings.</strong> Review the CSV rules and confirm the event definitions match your product question.</p>'}</section>
</div><footer class="footer"><span>Source: {_e(meta.get("input_file", "event CSV"))} · {_e(meta["first_event_utc"])} → {_e(meta["last_event_utc"])}</span><span>Generated locally by CohortAtlas · No network calls</span></footer>
</main></body></html>'''


def render_summary(result: dict[str, Any], title: str) -> str:
    meta = result["metadata"]
    funnel = result["funnel"]
    lines = [
        f"# {title}", "", "## Snapshot", "",
        f"- Users: {meta['unique_users']:,}",
        f"- Valid events: {meta['valid_event_rows']:,}",
        f"- Date coverage: {meta['first_event_utc']} to {meta['last_event_utc']}",
        f"- Funnel: {' → '.join(stage['name'] for stage in funnel['stages'])} ({funnel['window_days']} days)",
        f"- Overall conversion: {funnel['completed_users']:,} / {funnel['starting_users']:,} ({_pct(funnel['overall_conversion'])})",
        f"- Median time to convert: {_number(funnel['conversion_time_days']['median'])} days",
        "", "## Funnel", "", "| Stage | Users | From prior | From start |", "|---|---:|---:|---:|",
    ]
    lines.extend(f"| {stage['name']} | {stage['users']:,} | {_pct(stage['from_previous'])} | {_pct(stage['from_start'])} |" for stage in funnel["stages"])
    lines.extend(["", "## Interpretation guardrails", "", "Segment and transition results are descriptive associations, not causal estimates. The conversion interval summarizes bootstrap resampling variability in completed journeys.", ""])
    if result["warnings"]:
        lines.extend(["## Warnings", ""])
        lines.extend(f"- {warning}" for warning in result["warnings"])
        lines.append("")
    return "\n".join(lines)
