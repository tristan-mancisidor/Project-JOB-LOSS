![A modern office at dawn. The desks on the left look used. The desks on the right are empty, next to rows of computer servers. The title says JOB LOSS.](images/banner.jpg)

# Project JOB LOSS

A public, searchable library that tracks one question: **is AI removing human jobs,
and is it slow or fast?**

**Answer for December 2026: SLOW.** AI closes the door for beginners more than it takes
jobs from people who have one. Read the
[December 2026 report](corpus/job-loss-monthly-pulse-december-2026--ee7673c5.md). A new report comes out each month.

## What is here

| Part | Where |
|---|---|
| Monthly reports, and short notes on news, studies and videos | `corpus/` |
| Numbers over time, each with its source and all its revisions | `metrics.csv` |
| Five dials and one verdict, by a fixed rule | `scoreboard.py`, rule in `CLAUDE.md` |
| The sources we check each month | `SOURCES.md` |

Each item has an evidence tag: `measured`, `study`, `employer_claim`, `forecast` or
`commentary`. A government count and a company's claim are not equal.

## Use it

```
python3 scoreboard.py                  # five dials and the verdict
python3 query.py "junior bankers"
python3 query.py "layoffs" --since 2026-10 --evidence measured,study
python3 metrics.py payroll_change --start 2026-09
python3 load_bls.py                    # get new official numbers (needs internet)
python3 tests/run_all.py
```

It is free and runs on your own computer. Only `mcp_server.py` needs a package
(`pip install -r requirements.txt`). To make commits, run `sh setup.sh` one time and put
a list of private words in `.private-words`. Git ignores that file.

## Read with care

- AI (Claude) writes the notes and the reports, mostly from summaries of web pages. Open
  the source before you quote a number.
- This is information. It is not financial, legal or career advice.
- The notes are in our own words. The rights to the original works stay with their owners.

## License

Code: MIT. Notes, reports and `metrics.csv`: CC BY 4.0. See `LICENSE`.

Google Gemini made the picture at the top. It is not a photo of a real office.
