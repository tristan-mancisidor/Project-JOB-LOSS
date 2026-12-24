"""Project JOB LOSS: local keyword search (SQLite FTS5, ranked with BM25).

Usage:
    python3 query.py "junior bankers"
    python3 query.py "layoffs" --since 2026-10 --evidence measured,study

Returns raw passages. There is no model call here: the Claude that asks reads
the passages and answers, so a search costs nothing. Every passage shows its
publish date and its evidence tag.
"""

import argparse
import os
import re
import sqlite3

from classify import EVIDENCE_TAGS
from frontmatter import valid_date

SYNTHESIS_DIR = os.path.join(os.path.dirname(__file__), "synthesis", "by_field")
CORPUS_DIR = os.path.join(os.path.dirname(__file__), "corpus")

MAX_SECTION_CHARS = 1500

_FRONTMATTER_RE = re.compile(r"\A---\n.*?\n---\n", re.DOTALL)
_TITLE_RE = re.compile(r'^title:\s*"?(.*?)"?\s*$', re.MULTILINE)
_SOURCE_RE = re.compile(r"^(published|source_url|evidence):[ \t]*(\S+)[ \t]*$", re.MULTILINE)
_FIELDS_RE = re.compile(r"^fields:\s*\[(.*?)\]\s*$", re.MULTILINE)
# A corpus file whose header names a superseded_by id is an older
# revision kept for provenance and for the synthesis links that point at it.
# It is not indexed, so the live revision is the only copy that answers.
_SUPERSEDED_RE = re.compile(r"^superseded_by:\s*\S", re.MULTILINE)
# The synthesis-side twin: a field-file entry for a superseded revision keeps
# its text (synthesis is append-only) but carries this line, and is not indexed.
_SYNTH_SUPERSEDED_RE = re.compile(r"^\*\*Superseded by:\*\*\s*\S", re.MULTILINE)

# A markdown heading is 1-6 hashes followed by a space. "#ufo #uap" (hashtags)
# and "#531 had been..." (a numbered subject) are ordinary text.
_HEADING_RE = re.compile(r"^\s*#{1,6}\s+(.*\S)\s*$")

_TOKEN_RE = re.compile(r"[^a-z0-9]+")


def tokenize(text):
    """Lowercase, strip punctuation, split on whitespace."""
    return [t for t in _TOKEN_RE.split(text.lower()) if t]


def _split_oversized(text):
    """Split a single paragraph that exceeds MAX_SECTION_CHARS.

    Full-text transcripts are frequently one unbroken block with no blank lines,
    so paragraph splitting alone can leave a chunk hundreds of thousands of
    characters long. Prefer sentence boundaries, then fall back to a hard slice
    so no chunk can ever exceed the limit.
    """
    pieces = []
    current = ""
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if not sentence:
            continue
        candidate = (current + " " + sentence) if current else sentence
        if len(candidate) > MAX_SECTION_CHARS and current:
            pieces.append(current)
            current = sentence
        else:
            current = candidate
        # A single "sentence" can still be huge (unpunctuated transcripts).
        while len(current) > MAX_SECTION_CHARS:
            pieces.append(current[:MAX_SECTION_CHARS])
            current = current[MAX_SECTION_CHARS:]
    if current:
        pieces.append(current)
    return pieces


def _split_long_section(text):
    """Split a section exceeding MAX_SECTION_CHARS on blank-line paragraph
    boundaries, accumulating paragraphs until the size limit."""
    if len(text) <= MAX_SECTION_CHARS:
        return [text]

    paragraphs = re.split(r"\n\s*\n", text)
    pieces = []
    current = ""
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        candidate = (current + "\n\n" + para) if current else para
        if len(candidate) > MAX_SECTION_CHARS and current:
            pieces.append(current)
            current = para
        else:
            current = candidate
    if current:
        pieces.append(current)

    # Any piece still over the limit is a single oversized paragraph.
    out = []
    for piece in pieces:
        out.extend(_split_oversized(piece) if len(piece) > MAX_SECTION_CHARS else [piece])
    return out


def chunk_markdown(filename, content, title=None):
    """Split a markdown document into passages on heading lines. Each passage
    retains source filename, nearest preceding header, and text. Sections over
    MAX_SECTION_CHARS are further split on blank lines.

    The heading line opens its section's text, so words that appear only in a
    heading are searchable. A heading with no text of its own is carried into
    the next section instead of becoming a passage with nothing to read. A
    heading equal to title is left out: the title has its own index column, and
    repeating it in the text would count it twice.
    """
    chunks = []
    current_header = "(no header)"
    buffer = []
    pending = []  # headings not yet attached to any text

    def flush():
        text = "\n".join(buffer).strip()
        if not text:
            return
        if pending:
            text = "\n".join(pending) + "\n" + text
            pending.clear()
        for piece in _split_long_section(text):
            piece = piece.strip()
            if piece:
                chunks.append(
                    {"source": filename, "header": current_header, "text": piece}
                )

    for line in content.splitlines():
        heading = _HEADING_RE.match(line)
        if heading:
            flush()
            buffer = []
            current_header = heading.group(1)
            if title is None or current_header != title.strip():
                pending.append(line.strip())
        else:
            buffer.append(line)
    flush()
    if pending:  # headings at the very end, with no text after them
        chunks.append({"source": filename, "header": current_header,
                       "text": "\n".join(pending)})
    return chunks


def chunk_synthesis(filename, content):
    """Chunk a synthesis field file. Every heading there is a document title,
    which is indexed as the title, so no heading is repeated in the text."""
    chunks = []
    header, buffer = "(no header)", []

    def flush():
        for chunk in chunk_markdown(filename, "\n".join(buffer)):
            chunk["header"] = header
            chunks.append(chunk)

    for line in content.splitlines():
        heading = _HEADING_RE.match(line)
        if heading:
            flush()
            header, buffer = heading.group(1), []
        else:
            buffer.append(line)
    flush()
    return chunks


def load_chunks():
    """Read all .md files in synthesis/by_field/ and return deduplicated chunks.

    A document is appended to every field file it matches, so the same passage
    text appears verbatim in up to four field files. Indexing each copy lets one
    document occupy most of a top-k result set, crowding out other documents.
    Identical texts are collapsed into a single chunk whose "fields" lists every
    field file it came from.
    """
    if not os.path.isdir(SYNTHESIS_DIR):
        return []

    by_text = {}
    for name in sorted(os.listdir(SYNTHESIS_DIR)):
        if not name.endswith(".md"):
            continue
        path = os.path.join(SYNTHESIS_DIR, name)
        with open(path, "r") as f:
            content = f.read()
        if not content.strip():
            continue
        field = name[:-3]
        # A long section is split into several chunks and the flag sits in
        # only the first, so find flagged sections by header, not by chunk.
        section_chunks = chunk_synthesis(name, content)
        superseded = {
            c["header"] for c in section_chunks
            if _SYNTH_SUPERSEDED_RE.search(c["text"])
        }
        for chunk in section_chunks:
            if chunk["header"] in superseded:
                continue
            key = (chunk["header"], chunk["text"])
            existing = by_text.get(key)
            if existing is None:
                chunk["fields"] = [field]
                chunk["kind"] = "summary"
                chunk["title"] = chunk["header"]
                by_text[key] = chunk
            elif field not in existing["fields"]:
                existing["fields"].append(field)
    return list(by_text.values())


def load_corpus_chunks():
    """Read full-text documents from corpus/ and return passage chunks.

    Corpus files carry the complete source text, so a hit here is primary
    material that can be quoted, unlike the synthesis summaries. The YAML
    frontmatter is stripped from the indexed body but supplies the document
    title and field list used for provenance.
    """
    if not os.path.isdir(CORPUS_DIR):
        return []

    chunks = []
    for name in sorted(os.listdir(CORPUS_DIR)):
        if not name.endswith(".md"):
            continue
        path = os.path.join(CORPUS_DIR, name)
        with open(path, "r") as f:
            content = f.read()
        if not content.strip():
            continue
        header = _FRONTMATTER_RE.match(content)
        if header and _SUPERSEDED_RE.search(header.group(0)):
            continue

        title_match = _TITLE_RE.search(content)
        fields_match = _FIELDS_RE.search(content)
        title = title_match.group(1).strip() if title_match else name[:-3]
        fields = (
            [f.strip() for f in fields_match.group(1).split(",") if f.strip()]
            if fields_match else []
        )

        # "unknown" is stored as empty, so a date filter can never match it.
        source = {k: "" if v == "unknown" else v
                  for k, v in _SOURCE_RE.findall(header.group(0) if header else "")}

        body = _FRONTMATTER_RE.sub("", content)
        # corpus.py writes "# <title>" as the first line of the body. The
        # title in the YAML header has '"' swapped for "'", so match on the line.
        first, _, rest = body.lstrip("\n").partition("\n")
        if first.startswith("# ") and first[2:].strip().replace('"', "'") == title:
            body = rest
        for chunk in chunk_markdown(name, body):
            chunk["fields"] = fields
            chunk["kind"] = "full text"
            chunk["title"] = title
            chunk.update(source)
            chunks.append(chunk)
    return chunks


def load_all_chunks():
    """Every passage in the library: summaries and full text.

    A summary entry has no date or tag of its own, so it takes them from the
    corpus file with the same title.
    """
    full = load_corpus_chunks()
    source = {c["title"]: {k: c.get(k, "") for k in ("published", "source_url", "evidence")}
              for c in full}
    summaries = load_chunks()
    for chunk in summaries:
        chunk["title"] = chunk["title"].replace('"', "'")
        chunk.update(source.get(chunk["title"], {}))
    return summaries + full


SCHEMA = """
DROP TABLE IF EXISTS chunks;
CREATE VIRTUAL TABLE chunks USING fts5(
    title,
    text,
    kind UNINDEXED,
    fields UNINDEXED,
    published UNINDEXED,
    evidence UNINDEXED,
    source_url UNINDEXED,
    tokenize = 'porter unicode61'
);
"""


def fill_index(conn, chunks):
    """Write the chunks into an empty database. Used for index.db and in memory."""
    conn.executescript(SCHEMA)
    conn.executemany(
        "INSERT INTO chunks VALUES (?, ?, ?, ?, ?, ?, ?)",
        [(c["title"], c["text"], c["kind"], ", ".join(c.get("fields") or []),
          c.get("published", ""), c.get("evidence", ""), c.get("source_url", ""))
         for c in chunks],
    )
    conn.execute("INSERT INTO chunks(chunks) VALUES('optimize')")
    conn.commit()


INDEX_PATH = os.path.join(os.path.dirname(__file__), "index.db")


def _open_fts():
    """Open index.db, or return None when it is missing or not readable."""
    if not os.path.exists(INDEX_PATH):
        return None
    try:
        conn = sqlite3.connect(f"file:{INDEX_PATH}?mode=ro", uri=True,
                               check_same_thread=False)
        conn.execute("SELECT published, evidence FROM chunks LIMIT 1").fetchone()
        return conn
    except sqlite3.Error:
        return None


def _memory_index():
    """Build the same index in memory, so a fresh clone works with no build step."""
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    fill_index(conn, load_all_chunks())
    return conn


def _index_signature():
    """Identify the index file now on disk, or None when there is none."""
    try:
        st = os.stat(INDEX_PATH)
    except OSError:
        return None
    return (st.st_ino, st.st_mtime_ns, st.st_size)


_FTS_SIGNATURE = _index_signature()
FTS = _open_fts() or _memory_index()


def refresh_index():
    """Reopen index.db when build_index.py has replaced it.

    A rebuild swaps in a new file, but an open connection keeps reading the old
    one, so a running MCP server answered from the old index until Claude
    Desktop was restarted. Called before every query. If the new file cannot be
    opened, the current connection stays in use and the next call tries again.
    """
    global FTS, _FTS_SIGNATURE
    signature = _index_signature()
    if signature is None or signature == _FTS_SIGNATURE:
        return
    conn = _open_fts()
    if conn is None:
        return
    old, FTS, _FTS_SIGNATURE = FTS, conn, signature
    old.close()


def _fts_query(question):
    """Turn a natural-language question into an FTS5 MATCH expression.

    Terms are OR-ed and each is quoted, so punctuation and FTS5 operators in a
    user's question cannot change the query's meaning or raise a syntax error.
    """
    terms = [t for t in tokenize(question) if len(t) > 1]
    if not terms:
        return None
    return " OR ".join(f'"{t}"' for t in terms)


def parse_evidence(evidence):
    """Turn "measured, study" into a list of tags. Raises ValueError on a bad tag."""
    tags = [t.strip().lower() for t in (evidence or "").split(",") if t.strip()]
    bad = [t for t in tags if t not in EVIDENCE_TAGS]
    if bad:
        raise ValueError(f"unknown evidence tag {bad[0]!r}. Use: {', '.join(EVIDENCE_TAGS)}")
    return tags


def _filter_sql(since, tags):
    """Return (sql, params) for the date and evidence filters."""
    sql, params = "", []
    if since:
        # A document dated only 2026-09 counts as inside "since 2026-09-15".
        sql += " AND published != '' AND published >= substr(?, 1, length(published))"
        params.append(since)
    if tags:
        sql += f" AND evidence IN ({', '.join('?' * len(tags))})"
        params += tags
    return sql, params


MAX_PER_DOC = 3

# Passages that score below this part of the best hit are dropped. Almost any
# question matches a word somewhere, so "scores above zero" separates nothing.
RELATIVE_FLOOR = 0.35


def search(question, k=6, since=None, tags=(), max_per_doc=MAX_PER_DOC):
    """Return up to k passages as dicts, best first.

    At most max_per_doc come from one document, so one long transcript cannot
    fill the result. The rows are read until k are found, with no row limit: a
    limit let a long document use up all the rows and hide the others.
    """
    match = _fts_query(question)
    if not match:
        return []
    where, params = _filter_sql(since, tags)
    # bm25() is negative, and more negative is a better match.
    rows = FTS.execute(
        "SELECT title, text, kind, fields, published, evidence, source_url, "
        f"bm25(chunks) AS score FROM chunks WHERE chunks MATCH ?{where} ORDER BY score",
        [match, *params],
    )
    names = [c[0] for c in rows.description]
    out, per_doc, seen, best = [], {}, set(), None
    for row in rows:
        hit = dict(zip(names, row))
        best = best or abs(hit["score"])
        if abs(hit["score"]) < best * RELATIVE_FLOOR or len(out) >= max(1, k):
            break
        if per_doc.get(hit["title"], 0) >= max_per_doc or hit["text"] in seen:
            continue
        seen.add(hit["text"])
        per_doc[hit["title"]] = per_doc.get(hit["title"], 0) + 1
        out.append(hit)
    return out


def undated_matches(question, tags=()):
    """Titles that match the question but have no known publish date."""
    match = _fts_query(question)
    if not match:
        return []
    where, params = _filter_sql(None, tags)
    return [t for (t,) in FTS.execute(
        f"SELECT DISTINCT title FROM chunks WHERE chunks MATCH ?{where} AND published = ''",
        [match, *params])]


def format_hit(h):
    return (f"[{h['title']} — {h['kind']} — published: {h['published'] or 'unknown'} — "
            f"evidence: {h['evidence'] or 'not tagged'} — fields: {h['fields']}"
            f"{' — ' + h['source_url'] if h['source_url'] else ''}]\n{h['text']}")


def query_corpus(question, k=6, since=None, evidence=None):
    """Search and return the passages as one string. No model call."""
    since = (since or "").strip() or None
    if since and not valid_date(since):
        return f"Bad date {since!r}. Use YYYY-MM-DD or YYYY-MM."
    try:
        tags = parse_evidence(evidence)
    except ValueError as exc:
        return f"Bad filter: {exc}"

    refresh_index()
    hits = search(question, k, since, tags)
    blocks = [format_hit(h) for h in hits]
    if not hits:
        filters = "".join([f", since {since}" if since else "",
                           f", evidence {'/'.join(tags)}" if tags else ""])
        blocks.append(f"No passages in JOB LOSS match: {question!r}{filters}")
    if since:
        undated = undated_matches(question, tags)
        if undated:
            blocks.append("Left out, because the publish date is not known: "
                          + "; ".join(undated))
    return "\n\n".join(blocks)


def corpus_stats():
    """Count what search can reach. Raises when the index is empty: a clean zero
    would be read as "the library is empty"."""
    refresh_index()
    n_docs, n_passages = FTS.execute(
        "SELECT count(DISTINCT title), count(*) FROM chunks").fetchone()
    if not n_passages:
        raise RuntimeError("The JOB LOSS index is empty. Run build_index.py.")
    full = "FROM chunks WHERE kind = 'full text'"
    by_field = {}
    for (fields,) in FTS.execute(f"SELECT fields {full} GROUP BY title"):
        for field in fields.split(", "):
            by_field[field] = by_field.get(field, 0) + 1
    return {
        "documents": n_docs,
        "documents_full_text": FTS.execute(f"SELECT count(DISTINCT title) {full}").fetchone()[0],
        "passages": n_passages,
        "by_field": by_field,
        "by_evidence": dict(FTS.execute(
            f"SELECT evidence, count(DISTINCT title) {full} GROUP BY evidence")),
        "undated": FTS.execute(
            f"SELECT count(DISTINCT title) {full} AND published = ''").fetchone()[0],
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("-k", type=int, default=6)
    ap.add_argument("--since")
    ap.add_argument("--evidence")
    a = ap.parse_args()
    print(query_corpus(a.question, a.k, a.since, a.evidence))
