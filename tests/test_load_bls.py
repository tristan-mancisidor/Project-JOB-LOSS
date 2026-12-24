"""Control: the loader adds new and revised values, and changes no old row.

Uses a made-up BLS reply. No network. Run: python3 tests/test_load_bls.py
"""

import contextlib
import io
import os
import tempfile
from unittest import mock

from ingest_sandbox import finish

import load_bls
import metrics

JOBS = "CES0000000001"


def reply(jobs, rate="4.0", status="REQUEST_SUCCEEDED"):
    """One value for each series, and a full list for the job count."""
    def item(month, value):
        return {"year": month[:4], "period": "M" + month[5:], "value": value}
    series = [{"seriesID": s, "data": [item("2026-11", rate)]}
              for s, _, _ in load_bls.SERIES.values() if s != JOBS]
    series.append({"seriesID": JOBS, "data": [item(m, v) for m, v in jobs.items()]})
    return {"status": status, "message": [], "Results": {"series": series}}


def run(answer, *args):
    """Run the loader on one reply. Later year blocks come back empty."""
    answers = iter([answer])
    empty = {"status": "REQUEST_SUCCEEDED", "Results": {"series": []}}
    with mock.patch.object(load_bls.fetch, "__defaults__",
                           (lambda *a: next(answers, empty),)), \
            contextlib.redirect_stdout(io.StringIO()):
        return load_bls.main(list(args))


def main():
    checks = {}
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "metrics.csv")
        with open(path, "w") as f:
            f.write(",".join(metrics.COLUMNS) + "\n")

        def read():
            with open(path) as f:
                return f.read()

        def jobs():
            return {m: [r["value"] for r in rows] for m, rows in
                    metrics.prints(metrics.load(), "payroll_change").items()}

        first = {"2018-12": "100000", "2019-01": "100200.4", "2019-02": "-",
                 "2019-03": "100300", "2026-13": "9", "2026-09": "159000",
                 "2026-10": "159144.4", "2026-11": "159138.6"}
        with mock.patch.object(metrics, "METRICS_PATH", path):
            checks["a dry run writes nothing"] = (
                run(reply(first), "--dry-run") == 0 and read().count("\n") == 1)
            run(reply(first))
            # March 2019 has no month before it, so its change is not known.
            checks["changes are right, with gaps left out"] = jobs() == {
                "2019-01": [200000], "2026-10": [144000], "2026-11": [-6000]}
            checks["counts are people, and rates stay as they are"] = (
                metrics.prints(metrics.load(), "want_job_not_in_labor_force")
                ["2026-11"][0]["value"] == 4000
                and metrics.prints(metrics.load(), "hires_rate")["2026-11"][0]["value"] == 4.0)
            before = read()
            run(reply(first))
            checks["a second run adds nothing"] = read() == before
            run(reply({**first, "2026-10": "159100"}))
            checks["a revision is a new row, and old rows stay"] = (
                read().startswith(before) and jobs()["2026-10"] == [144000, 100000])
            before = read()
            lost = reply(first)
            lost["Results"]["series"].pop(0)
            checks["a bad reply loads nothing"] = (
                run(reply(first, "9.9", "REQUEST_NOT_PROCESSED")) == 1
                and run(lost) == 1 and read() == before)
    finish(checks)


if __name__ == "__main__":
    main()
