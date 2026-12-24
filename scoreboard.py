"""Five dials and one verdict: is AI removing human jobs, and how fast?

    python3 scoreboard.py
    python3 scoreboard.py --as-of 2026-12-12    # what was known on that day

The verdict rule is in CLAUDE.md. Only dials 1, 2 and 3 decide it.
"""

import argparse
from datetime import date

import metrics
from frontmatter import valid_date

STALE_MONTHS = 3   # dials 1 and 3
NEAR_MONTHS = 2    # how far "one year before" may be off for dial 2


def month_index(period):
    year, month = period.split("-")[:2]
    return int(year) * 12 + int(month) - 1


def add_months(day, months):
    """Return the text date that many months later. 2026-12 counts as its 1st."""
    index = month_index(day) + months
    return f"{index // 12}-{index % 12 + 1:02d}-{day[8:] or '01'}"


def newest_values(rows, metric_id):
    """Return {period: newest print} for one number."""
    return {p: r[-1] for p, r in metrics.prints(rows, metric_id).items()}


def pair(values, slack=0):
    """Return (newest row, row from one year before). Each can be None.

    slack lets the older row be some months off, for a study with few updates.
    """
    if not values:
        return None, None
    newest = max(values)
    target = month_index(newest) - 12
    near = [p for p in values if abs(month_index(p) - target) <= slack]
    before = min(near, key=lambda p: abs(month_index(p) - target), default=None)
    return values[newest], values.get(before)


def ai_share(rows):
    """Return {month: row} with the AI share of announced cuts, year to date."""
    ai = newest_values(rows, "ai_cited_cuts_ytd")
    total = newest_values(rows, "announced_cuts_total_ytd")
    return {p: {**ai[p], "value": 100 * ai[p]["value"] / total[p]["value"],
                "published": min(ai[p]["published"], total[p]["published"]),
                "sources": [ai[p]["source"], total[p]["source"]],
                "detail": f"{metrics.number(ai[p]['value'])} of "
                          f"{metrics.number(total[p]['value'])} cuts"}
            for p in ai.keys() & total.keys() if total[p]["value"]}


def compute(rows, as_of):
    """Return (verdict, reason, dials). A dial is (name, tag, now, before, worse)."""
    rows = [r for r in rows if r["published"] <= as_of]

    def compare(name, values, tag, higher_is_worse=None, slack=0):
        now, before = pair(values, slack)
        worse = None
        if higher_is_worse is not None and now and before:
            change = now["value"] - before["value"]
            worse = change > 0 if higher_is_worse else change < 0
        return name, tag, now, before, worse

    dials = [
        compare("1. Share of announced job cuts that companies blame on AI, year to date",
                ai_share(rows), "employer_claim", True),
        compare("2. Gap for workers aged 22 to 25 in the jobs most open to AI",
                newest_values(rows, "young_worker_gap"), "study", False, NEAR_MONTHS),
        compare("3. Clear AI effect in the whole economy",
                newest_values(rows, "whole_economy_ai_effect"), "study", slack=NEAR_MONTHS),
        compare("4a. Hires rate", newest_values(rows, "hires_rate"), "measured"),
        compare("4b. Layoffs rate", newest_values(rows, "layoffs_rate"), "measured"),
        compare("5. Share of jobless people out of work 27 weeks or more",
                newest_values(rows, "long_term_unemployed_share"), "measured"),
    ]
    return (*verdict(dials, as_of), dials)


def verdict(dials, as_of):
    """Apply the rule. Return (verdict, reason)."""
    for number, dial in ((1, dials[0]), (3, dials[2])):
        if dial[2] is None:
            return "CAN'T TELL", f"Dial {number} has no data."
        if add_months(dial[2]["published"], STALE_MONTHS) <= as_of:
            return "CAN'T TELL", (f"Dial {number} has no update for {STALE_MONTHS} months "
                                  f"(last: {dial[2]['published']}).")
    effect = dials[2][2]["value"] == 1
    worse = {1: dials[0][4], 2: dials[1][4]}
    worse_names = " and ".join(f"dial {n}" for n, w in worse.items() if w)
    if worse_names:
        verb = "are" if " and " in worse_names else "is"
        return ("FAST" if effect else "SLOW",
                f"Dial 3 says {'yes' if effect else 'no'}, and {worse_names} {verb} "
                "worse than one year before.")
    if effect:
        return "CAN'T TELL", "Dial 3 says yes, but dials 1 and 2 are not shown to be worse."
    if None in worse.values():
        missing = " and ".join(f"dial {n}" for n, w in worse.items() if w is None)
        return "CAN'T TELL", f"There is no value from one year before for {missing}."
    return "NO SIGN", "Dial 3 says no, and dials 1 and 2 are not worse than one year before."


def show(row, name):
    if row is None:
        return "no data"
    if name.startswith("3."):
        value = "yes" if row["value"] == 1 else "no"
    elif name.startswith("2."):
        value = f"{abs(row['value']):.0f}% {'behind' if row['value'] < 0 else 'ahead'}"
    else:
        value = f"{row['value']:.1f}%"
    detail = f"{row['detail']}, " if row.get("detail") else ""
    return f"{value} ({detail}{row['period']}, published {row['published']})"


def describe(as_of="", path=None):
    """Return the scoreboard as text."""
    as_of = as_of.strip() or date.today().isoformat()
    if not valid_date(as_of) or len(as_of) != 10:
        return "as_of must be a full date, YYYY-MM-DD."
    rows = metrics.load(path)
    word, reason, dials = compute(rows, as_of)
    known = [r for r in rows if r["published"] <= as_of]
    lines = [f"JOB LOSS scoreboard, as of {as_of}"]
    for name, metric_id in (("US unemployment", "unemployment_rate"),
                            ("Participation", "participation_rate")):
        now, before = pair(newest_values(known, metric_id))
        lines.append(f"{name}: {show(now, '')} | one year before: {show(before, '')}")
    lines += ["", f"VERDICT: {word}", f"Why: {reason}", ""]
    for name, tag, now, before, worse in dials:
        mark = {True: " | worse", False: " | not worse", None: ""}[worse]
        lines.append(f"{name} [{tag}]: {show(now, name)} | one year before: "
                     f"{show(before, name)}{mark}")
    lines += ["", "Read with care:",
              "- Dial 1 is what companies say. It is not a count of jobs that AI took.",
              "- Dial 2 is not proof. The study's estimate with all controls is smaller "
              "and not significant.",
              "- Dials 4 and 5 show the whole job market. They do not decide the verdict.",
              "", "Sources:"]
    seen = dict.fromkeys(source for _, _, now, before, _ in dials for r in (now, before)
                         if r for source in r.get("sources", [r["source"]]))
    return "\n".join(lines + [f"- {source}" for source in seen])


def main():
    ap = argparse.ArgumentParser(description="Show the five dials and the verdict.")
    ap.add_argument("--as-of", default="", help="YYYY-MM-DD; the default is today")
    print(describe(ap.parse_args().as_of))


if __name__ == "__main__":
    main()
