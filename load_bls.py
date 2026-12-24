"""Get the official job numbers from the BLS data service. Free, no key.

    python3 load_bls.py --dry-run      # show what is new, write nothing
    python3 load_bls.py

A row is added to metrics.csv only when BLS has a new month, or a value that is
not the same as the newest one in the file. Old rows are never changed.

BLS gives today's value for each month, not the first one. "published" is thus
the day this script read the value. The first prints of old months are not here.
"""

import argparse
import csv
import json
import sys
import urllib.request
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

import metrics

URL = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
FIRST_MONTH = "2019-01"  # before the pandemic, and before ChatGPT
YEARS_PER_REQUEST = 10   # the limit of version 1, which needs no key

# metric_id: (series, kind, unit). BLS counts people and jobs in thousands.
#   rate   = as BLS gives it
#   count  = thousands to people
#   change = this month less the month before, to the nearest thousand jobs,
#            which is how the BLS news release gives it
SERIES = {
    "unemployment_rate": ("LNS14000000", "rate", "percent"),
    "participation_rate": ("LNS11300000", "rate", "percent"),
    "long_term_unemployed_share": ("LNS13025703", "rate", "percent of unemployed"),
    "want_job_not_in_labor_force": ("LNS15026639", "count", "people"),
    "part_time_want_full_time": ("LNS12032194", "count", "people"),
    "payroll_change": ("CES0000000001", "change", "jobs"),
    "payroll_change_health_care": ("CES6562000101", "change", "jobs"),
    "payroll_change_retail": ("CES4200000001", "change", "jobs"),
    "job_openings_rate": ("JTS000000000000000JOR", "rate", "percent"),
    "hires_rate": ("JTS000000000000000HIR", "rate", "percent"),
    "quits_rate": ("JTS000000000000000QUR", "rate", "percent"),
    "layoffs_rate": ("JTS000000000000000LDR", "rate", "percent"),
}


def request(series_ids, first_year, last_year):
    """Return the reply of BLS for these years, as a dict."""
    body = json.dumps({"seriesid": series_ids, "startyear": str(first_year),
                       "endyear": str(last_year)}).encode()
    call = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(call, timeout=60) as reply:
        return json.load(reply)


def fetch(last_year, request=request):
    """Return {series: {month: Decimal}}. Raises if any series is missing."""
    ids = [series for series, _, _ in SERIES.values()]
    found = {series: {} for series in ids}
    # One year more than needed: a change needs the month before.
    for year in range(int(FIRST_MONTH[:4]) - 1, last_year + 1, YEARS_PER_REQUEST):
        reply = request(ids, year, min(year + YEARS_PER_REQUEST - 1, last_year))
        if reply.get("status") != "REQUEST_SUCCEEDED":
            raise RuntimeError(f"BLS said {reply.get('status')}: {reply.get('message')}")
        for series in reply["Results"]["series"]:
            for item in series["data"]:
                month = item["period"][1:]
                # M13 is a yearly average. "-" means that BLS has no value.
                if month <= "12" and item["value"] != "-":
                    found[series["seriesID"]][f"{item['year']}-{month}"] = Decimal(
                        item["value"].replace(",", ""))
    empty = [series for series, values in found.items() if not values]
    if empty:
        raise RuntimeError(f"BLS gave no data for {', '.join(empty)}")
    return found


def to_metric(values, kind):
    """Turn BLS values into the values of one metric, from FIRST_MONTH on."""
    if kind == "change":
        months = sorted(values)
        values = {b: (values[b] - values[a]).quantize(Decimal(1), ROUND_HALF_UP) * 1000
                  for a, b in zip(months, months[1:])
                  if len(metrics.months_between(a, b)) == 2}  # no gap between them
    elif kind == "count":
        values = {month: value * 1000 for month, value in values.items()}
    return {month: v for month, v in sorted(values.items()) if month >= FIRST_MONTH}


def new_rows(found, rows, read_on):
    """Return the rows to add: new months, and values that changed."""
    added = []
    for metric_id, (series, kind, unit) in SERIES.items():
        known = metrics.prints(rows, metric_id)
        values = to_metric(found[series], kind)
        for month, value in values.items():
            if month in known:
                if known[month][-1]["value"] == float(value):
                    continue
                note = "revised"
            else:
                note = "first print" if month == max(values) else "current vintage"
            added.append([metric_id, month, str(value), unit, read_on,
                          f"https://data.bls.gov/timeseries/{series}", "measured", note])
    return added


def main(argv=None):
    ap = argparse.ArgumentParser(description="Add new BLS numbers to metrics.csv.")
    ap.add_argument("--dry-run", action="store_true", help="write nothing")
    args = ap.parse_args(argv)
    today = date.today()
    try:
        found = fetch(today.year)
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Nothing loaded. {exc}")
        return 1
    added = new_rows(found, metrics.load(), today.isoformat())
    if not args.dry_run and added:
        with open(metrics.METRICS_PATH, "a", encoding="utf-8", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows(added)
        metrics.load()  # raises if the file is not good any more
    old = [row for row in added if row[-1] == "current vintage"]
    for row in added:
        if row not in old:
            print(f"{row[0]} {row[1]}: {row[2]} {row[3]} ({row[-1]})")
    print(f"{len(added)} row(s) {'to add' if args.dry_run else 'added'}, "
          f"{len(old)} of them for older months.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
