"""Control: the verdict follows the rule in CLAUDE.md.

Run: python3 tests/test_scoreboard.py
"""

from ingest_sandbox import finish

import metrics
import scoreboard

DAY = "2026-12-23"


def rows(ai=(20, 5), gap=(-19, -15), effect=0, published="2026-12-01"):
    """Made-up rows. Each pair is (now, one year before). None leaves it out."""
    out = []

    def add(metric_id, period, value):
        if value is not None:
            out.append({"metric_id": metric_id, "period": period, "value": float(value),
                        "published": published, "source": "https://example.com"})
    for period, share, young in (("2026-11", ai[0], gap[0]), ("2025-11", ai[1], gap[1])):
        add("ai_cited_cuts_ytd", period, share)
        add("announced_cuts_total_ytd", period, 100)
        add("young_worker_gap", period, young)
    add("whole_economy_ai_effect", "2026-12", effect)
    return out


def verdict(data, day=DAY):
    return scoreboard.compute(data, day)[0]


def main():
    real = metrics.load()
    checks = {"the real December 2026 data say SLOW": verdict(real) == "SLOW"}
    text = scoreboard.describe(DAY)
    checks["each dial shows its date"] = all(
        "published 20" in line for line in text.splitlines()
        if line[:2] in ("1.", "2.", "3.", "4a", "4b", "5."))
    checks["both sources of dial 1 are named"] = "cfodive" in text and "stockanalysis" in text
    checks["the numbers match the sources"] = all(s in text for s in (
        "4.0% (2026-11", "20.6% (142,393 of 692,510 cuts, 2026-11", "4.7% (54,694 of",
        "19% behind (2026-06", "15% behind (2025-07", "28.0% (2026-11"))
    no_dial_1 = [r for r in real if r["metric_id"] != "ai_cited_cuts_ytd"]
    checks["the real data without dial 1 say CAN'T TELL"] = verdict(no_dial_1) == "CAN'T TELL"
    checks["a missing dial is no data, not zero"] = (
        scoreboard.show(scoreboard.compute(no_dial_1, DAY)[2][0][2], "1.") == "no data")

    cases = {
        "FAST: effect, and worse": (rows(effect=1), "FAST"),
        "SLOW: no effect, only dial 1 worse": (rows(gap=(-10, -15)), "SLOW"),
        "SLOW: no effect, only dial 2 worse": (rows(ai=(5, 5)), "SLOW"),
        "NO SIGN: no effect, none worse": (rows(ai=(5, 5), gap=(-15, -15)), "NO SIGN"),
        "effect, but none worse": (rows(ai=(5, 5), gap=(-15, -15), effect=1), "CAN'T TELL"),
        "not worse, and one is not known": (rows(ai=(5, 5), gap=(-15, None)), "CAN'T TELL"),
        "no dial 3": (rows(effect=None), "CAN'T TELL"),
    }
    for name, (data, want) in cases.items():
        checks[name] = verdict(data) == want
    checks["3 months with no update is too old"] = (
        verdict(rows(), "2027-02-28") == "SLOW"
        and verdict(rows(), "2027-03-01") == "CAN'T TELL")
    checks["a number from the future is not used"] = verdict(rows(), "2026-11-30") == "CAN'T TELL"
    # 14 months before is near enough for a study. 15 is not.
    checks["one year before may be 2 months off for dial 2"] = [
        scoreboard.pair({"2026-06": 1, old: 2}, 2)[1] for old in ("2025-04", "2025-03")
    ] == [2, None]
    finish(checks)


if __name__ == "__main__":
    main()
