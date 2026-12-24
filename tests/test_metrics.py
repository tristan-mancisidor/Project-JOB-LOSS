"""Control: a number keeps all its prints, and "no data" is never zero.

Run: python3 tests/test_metrics.py
"""

import csv
import os
import tempfile

from ingest_sandbox import finish

import metrics


def write(folder, *rows):
    path = os.path.join(folder, "m.csv")
    with open(path, "w", newline="") as f:
        csv.writer(f).writerows([metrics.COLUMNS, *rows])
    return path


def row(period, value, published="2026-12-04", evidence="measured"):
    return ["quokkas", period, value, "jobs", published, "https://example.com", evidence, ""]


def refused(path):
    try:
        metrics.load(path)
    except ValueError:
        return True
    return False


def main():
    # The real file.
    september = metrics.prints(metrics.load(), "payroll_change")["2026-09"]
    checks = {"September 2026 payrolls start with 3 prints": (
        [r["value"] for r in september[:3]] == [29000, 60000, 3000])}
    text = metrics.describe("payroll_change", "2026-09", "2026-09")
    checks["the newest print comes first"] = (
        text.index("3,000 (") < text.index("60,000 (") < text.index("29,000 ("))
    rows = metrics.load()
    keys = [(r["metric_id"], r["period"], r["published"], r["value"]) for r in rows]
    checks["no row is there twice"] = len(keys) == len(set(keys))
    checks["one unit for each number"] = (
        len({(r["metric_id"], r["unit"]) for r in rows}) == len({r["metric_id"] for r in rows}))
    checks["the list has every number"] = all(
        r["metric_id"] in metrics.describe() for r in rows)

    with tempfile.TemporaryDirectory() as d:
        # The older print is lower in the file. The date decides.
        path = write(d, row("2025-11", 5), row("2026-01", 0),
                     row("2026-01", 7, "2026-02-01"))
        text = metrics.describe("quokkas", path=path)
        checks["a month that is not there is no data"] = "2025-12: no data" in text
        checks["a real zero is shown"] = "2026-01 (2 prints, newest first): 0 (" in text
        checks["a year as the end takes in the whole year"] = (
            "2025-11" in metrics.describe("quokkas", end="2025", path=path)
            and "2026-01" not in metrics.describe("quokkas", end="2025", path=path))
        checks["no data for an unknown name or time"] = all(
            metrics.describe(*args, path=path).startswith("No data")
            for args in (("wombats",), ("quokkas", "2027-01")))
        checks["a long line says what it leaves out"] = "6 earlier periods" in metrics.describe(
            "quokkas", path=write(d, *(row(f"20{y}-{m:02d}", 1) for y in (20, 21)
                                       for m in range(1, 13)),
                                  *(row(f"2022-{m:02d}", 1) for m in range(1, 7))))
        checks["bad rows are refused"] = all(refused(write(d, bad)) for bad in (
            row("2026-01", "n/a"), row("2026-01", 1, evidence="proven"),
            row("2026-01", 1, "soon"), row("2026-01", 1)[:-1]))
    finish(checks)


if __name__ == "__main__":
    main()
