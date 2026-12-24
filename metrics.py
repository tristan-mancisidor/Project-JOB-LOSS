"""Read metrics.csv: numbers over time, with every revision.

    python3 metrics.py                                    # list the numbers
    python3 metrics.py payroll_change --start 2026-09

One row is one published value. A revised number is a new row, never a change to
an old one, so the file shows what was known on each date.
"""

import argparse
import csv
import os
from collections import defaultdict

from classify import EVIDENCE_TAGS
from frontmatter import valid_date

METRICS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "metrics.csv")
COLUMNS = ["metric_id", "period", "value", "unit", "published", "source", "evidence", "note"]
DEFAULT_PERIODS = 24


def load(path=None):
    """Return every row, oldest print first. Raises ValueError on a bad row."""
    path = path or METRICS_PATH
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f"the columns of {os.path.basename(path)} must be {COLUMNS}")
        rows = list(reader)
    for n, row in enumerate(rows, 2):
        try:
            row["value"] = float(row["value"])
        except (TypeError, ValueError):
            raise ValueError(f"row {n}: the value is not a number") from None
        if None in row or None in row.values():
            raise ValueError(f"row {n}: wrong number of columns")
        if not valid_date(row["published"]) or row["evidence"] not in EVIDENCE_TAGS:
            raise ValueError(f"row {n}: bad published date or evidence tag")
    # The sort is stable: two prints of one day stay in file order.
    return sorted(rows, key=lambda r: r["published"])


def prints(rows, metric_id):
    """Return {period: [row, ...]} for one number, oldest print first."""
    by_period = defaultdict(list)
    for row in rows:
        if row["metric_id"] == metric_id:
            by_period[row["period"]].append(row)
    return dict(sorted(by_period.items()))


def months_between(first, last):
    """Return every month from first to last, both included, as YYYY-MM."""
    (y1, m1), (y2, m2) = (map(int, p.split("-")) for p in (first, last))
    return [f"{i // 12}-{i % 12 + 1:02d}" for i in range(y1 * 12 + m1 - 1, y2 * 12 + m2)]


def number(value):
    return f"{value:,.0f}" if abs(value) >= 1000 or value == 0 else f"{value:,.1f}"


def list_metrics(rows):
    lines = ["Numbers in the library (newest period, and how many periods):"]
    for metric_id in sorted({r["metric_id"] for r in rows}):
        series = prints(rows, metric_id)
        period, last = list(series.items())[-1]
        lines.append(f"  {metric_id}: {number(last[-1]['value'])} {last[-1]['unit']} "
                     f"in {period} ({len(series)}) [{last[-1]['evidence']}]")
    return "\n".join(lines)


def describe(metric_id="", start="", end="", path=None):
    """Return one number over time as text, with its revisions and sources."""
    metric_id, start, end = metric_id.strip(), start.strip(), end.strip()
    rows = load(path)
    if not metric_id:
        return list_metrics(rows)
    series = prints(rows, metric_id)
    if not series:
        return f"No data: there is no number called {metric_id!r}.\n{list_metrics(rows)}"

    # "2026" as an end takes in all of 2026.
    periods = [p for p in series if p >= start and (not end or p[:len(end)] <= end)]
    if not periods:
        return (f"No data for {metric_id} in that time. The library holds "
                f"{min(series)} to {max(series)}.")
    left_out = 0
    if not start and len(periods) > DEFAULT_PERIODS:
        left_out = len(periods) - DEFAULT_PERIODS
        periods = periods[-DEFAULT_PERIODS:]

    shown = [row for p in periods for row in series[p]]
    units = sorted({r["unit"] for r in shown})
    tags = sorted({r["evidence"] for r in shown})
    lines = [f"{metric_id} ({', '.join(units)}) [{', '.join(tags)}]"]
    if left_out:
        lines.append(f"{left_out} earlier periods are not shown. Set start to see them.")
    sources = {}
    monthly = all(len(p) == 7 for p in periods)
    for period in months_between(periods[0], periods[-1]) if monthly else periods:
        if period not in series:
            lines.append(f"{period}: no data")
            continue
        parts = []
        for row in reversed(series[period]):
            ref = sources.setdefault(row["source"], len(sources) + 1)
            note = f"; {row['note']}" if row["note"] else ""
            parts.append(f"{number(row['value'])} (published {row['published']}{note}) [{ref}]")
        count = f" ({len(parts)} prints, newest first)" if len(parts) > 1 else ""
        lines.append(f"{period}{count}: " + " | before: ".join(parts))
    lines += ["Sources:"] + [f"  [{n}] {source}" for source, n in sources.items()]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="Show a number over time.")
    ap.add_argument("metric_id", nargs="?", default="")
    ap.add_argument("--start", default="", help="YYYY-MM")
    ap.add_argument("--end", default="", help="YYYY-MM")
    args = ap.parse_args()
    print(describe(args.metric_id, args.start, args.end))


if __name__ == "__main__":
    main()
