![A modern office at dawn. The desks on the left look used. The desks on the right are empty, next to rows of computer servers. The title says JOB LOSS.](images/banner.jpg)

# Project JOB LOSS

Is AI removing human jobs, and is it slow or fast?

Project JOB LOSS is a short, plain monthly report on that one question. It uses official job numbers, studies and news. Read one report per month. You will know the verdict, how sure the evidence is, and where to check it.

**Newest verdict: SLOW (December 2026).** AI closes the door for beginners more than it takes jobs from people who have one.

## Read the reports

| Month | Report | Verdict | US unemployment |
|---|---|---|---|
| December 2026 | [December 2026 report](corpus/job-loss-monthly-pulse-december-2026--ee7673c5.md) | **SLOW** | 4.0% (November) |

A new report comes out each month. The newest one is at the top.

## How to read a verdict

Five dials show the job market. A fixed rule turns three of them into one verdict.

| Verdict | What it means |
|---|---|
| **FAST** | AI has a clear effect on the whole economy, and at least one sign is worse than one year before. |
| **SLOW** | There is no clear effect on the whole economy, but at least one sign is worse than one year before. |
| **NO SIGN** | There is no clear effect on the whole economy, and the signs are not worse. |
| **CAN'T TELL** | The evidence is missing, too old or mixed. |

There are two signs: the share of job cuts that companies blame on AI, and how far young workers are behind in the jobs most open to AI. [CLAUDE.md](CLAUDE.md#the-verdict-rule) has the full rule.

## How to read the evidence

Each item in the library has one of five tags. A government count and a company's claim are not equal.

| Tag | What it means |
|---|---|
| `measured` | A government survey counted it. |
| `study` | Researchers worked it out from data. |
| `employer_claim` | A company said it. |
| `forecast` | It is a guess about the future. |
| `commentary` | It is an opinion, or a summary such as our own reports. |

## What JOB LOSS is not

- It is not proof that AI took a certain job. Most sources cannot show that.
- It is not a copy of other people's work. The notes are in our own words and link to the original. The rights to the original works stay with their owners.
- It is not financial, legal or career advice.
- It is not perfect. AI writes the notes mostly from summaries of web pages. Open the source before you quote a number.

## More

- [All notes and reports](corpus)
- [The numbers over time](metrics.csv), each with its source and its revisions
- [The sources we check each month](SOURCES.md)
- [The log of monthly reports](LOG.md)

AI (Claude) helps to research and write these reports. Google Gemini made the banner picture. It does not show a real office. A person approves each monthly report before it goes in. If you find a mistake, please open an issue.

## Search it on your computer

It is free and runs on your own computer.

```
python3 scoreboard.py                  # five dials and the verdict
python3 query.py "junior bankers"      # search the library
python3 query.py "layoffs" --since 2026-10 --evidence measured,study
python3 metrics.py payroll_change --start 2026-09
python3 load_bls.py                    # get new official numbers (needs internet)
python3 tests/run_all.py
```

Only `mcp_server.py` needs a package (`pip install -r requirements.txt`). To make commits, run `sh setup.sh` one time and put a list of private words in `.private-words`. Git ignores that file.

## License

You may reuse the notes, the reports and `metrics.csv` if you give credit to Project JOB LOSS ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). The code is under the MIT license. See [LICENSE](LICENSE).
