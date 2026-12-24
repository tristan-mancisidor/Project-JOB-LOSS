"""Project JOB LOSS: local MCP server for Claude Desktop. Free, no network."""

from mcp.server.fastmcp import FastMCP

from classify import CANONICAL_FIELDS, EVIDENCE_TAGS
from metrics import describe
from query import corpus_stats as _corpus_stats, query_corpus
from scoreboard import describe as _scoreboard

mcp = FastMCP("JOB_LOSS")


@mcp.tool()
def query_job_loss(question: str, k: int = 6, since: str = "", evidence: str = "") -> str:
    """Search the JOB LOSS library: is AI removing human jobs, and how fast?

    Keyword search over local files. No model call and no cost. Every passage
    starts with its title, kind, publish date, evidence tag and link.

    Kind:
      full text - the words of the source. You can quote it.
      summary   - a short description of the source. Do not quote it as the source.

    Evidence tag, strongest first. Say which one you rely on:
      measured       - a government survey counted it
      study          - researchers estimated it
      employer_claim - a company said it
      forecast       - somebody predicts it
      commentary     - somebody gives a view, or repeats numbers

    A tag describes the document, not each sentence in it. Do not present a
    forecast or a company's claim as a measured fact.

    At most 3 passages come from one document. "No passages match" means the
    library does not hold it. Say so.

    Args:
        question: names and exact terms work better than a full sentence.
        k: number of passages (default 6).
        since: only documents published on or after this date, YYYY-MM-DD or
            YYYY-MM. Documents with an unknown date are left out and named.
        evidence: one tag or more, with commas, such as "measured,study".
    """
    return query_corpus(question, k=k, since=since, evidence=evidence)


@mcp.tool()
def get_metric(metric_id: str = "", start: str = "", end: str = "") -> str:
    """Return one number over time, with every revision, date and source.

    Examples: unemployment_rate, payroll_change, ai_cited_cuts_ytd. Leave
    metric_id empty to get the list of numbers.

    Each month shows the newest print first, then the older prints. "current
    vintage" means that the value was read later, after revisions, and that the
    first print is not in the library. Do not compare it with a first print.
    "no data" is not zero. Give the publish date when you quote a number.

    Args:
        metric_id: the name of the number.
        start: first month, YYYY-MM. Empty gives the newest 24.
        end: last month, YYYY-MM.
    """
    try:
        return describe(metric_id, start, end)
    except (OSError, ValueError) as exc:
        return f"JOB LOSS: could not read metrics.csv. {exc} This does NOT mean no data."


@mcp.tool()
def scoreboard(as_of: str = "") -> str:
    """Return the verdict on AI and jobs, and the five dials behind it.

    The verdict is FAST, SLOW, NO SIGN or CAN'T TELL. A fixed rule makes it. Do not
    change it or add your own. Give it with its date, and say what each dial is:
    dial 1 is a claim by companies, and dial 2 is a study, not proof.

    Args:
        as_of: a date, YYYY-MM-DD. Uses only numbers published by then. Empty is
            today. Older months of BLS data were loaded on 2026-12-23, so an
            earlier date shows "no data" for some of them.
    """
    try:
        return _scoreboard(as_of)
    except (OSError, ValueError) as exc:
        return f"JOB LOSS: could not read metrics.csv. {exc} This does NOT mean no data."


@mcp.tool()
def list_fields() -> str:
    """List the subjects and evidence tags, and how many documents each has."""
    try:
        stats = _corpus_stats()
    except Exception as exc:
        return f"JOB LOSS: could not read the index. {exc}"

    def count(table, name):
        return f"{table[name]} document(s)" if table.get(name) else "no documents yet"

    lines = ["Fields:"]
    lines += [f"  {f}: {count(stats['by_field'], f)}" for f in CANONICAL_FIELDS]
    lines += ["Evidence tags:"]
    lines += [f"  {t} ({meaning}): {count(stats['by_evidence'], t)}"
              for t, meaning in EVIDENCE_TAGS.items()]
    return "\n".join(lines)


@mcp.tool()
def corpus_stats() -> str:
    """Report the size of the library, so you know how far to trust an answer."""
    try:
        s = _corpus_stats()
    except Exception as exc:
        return (f"JOB LOSS: could not read the index. {exc} "
                "This does NOT mean that the library is empty.")
    return (f"JOB LOSS: {s['documents']} documents, {s['documents_full_text']} with full "
            f"text, {s['passages']} passages. {s['undated']} have no known publish date.")


if __name__ == "__main__":
    mcp.run(transport="stdio")
