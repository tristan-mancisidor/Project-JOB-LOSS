"""Read the metadata block at the top of a document.

    ---
    title: "..."
    published: 2026-12-22
    source_url: https://...
    source_kind: transcript
    evidence: commentary
    fields: [labor_market_data, macro_economy]
    key_concepts: [payrolls, revisions]
    summary: >
      Two or three sentences.
    ---

This is a small fixed part of YAML, so no YAML library is needed. The block must
be the first thing in the file, between two "---" lines.
"""

import re

from classify import CANONICAL_FIELDS, EVIDENCE_TAGS, SOURCE_KINDS

BLOCK_RE = re.compile(
    "\\A\ufeff?\\s*---[ \\t]*\\r?\\n(.*?)\\r?\\n---[ \\t]*(?:\\r?\\n|\\Z)", re.DOTALL)
_KEY_RE = re.compile(r"^([a-z_]+)\s*:\s*(.*)$")
_QUOTES = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'", "\u00a0": " "})

LIST_KEYS = {"fields", "key_concepts"}
READ_KEYS = LIST_KEYS | {"title", "published", "source_url", "source_kind",
                         "evidence", "summary"}

# A full date, or a year and month when the day is not known.
_DATE_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?$")


def valid_date(value):
    return bool(_DATE_RE.match(value or ""))


# A value must pass its check. A wrong tag shown as fact is worse than no tag.
CHECKS = {
    "published": valid_date,
    "evidence": EVIDENCE_TAGS.__contains__,
    "source_kind": SOURCE_KINDS.__contains__,
    "source_url": lambda v: v.startswith(("https://", "http://")),
}


def parse_frontmatter(text):
    """Return (metadata, body). metadata is {} when there is no block.

    A value that is not allowed is dropped and named in metadata["problems"].
    "unknown" is an honest answer: it is dropped, but it is not a problem.
    """
    match = BLOCK_RE.match(text or "")
    if not match:
        return {}, text

    raw, key = {}, None
    for line in match.group(1).splitlines():
        m = _KEY_RE.match(line)
        if m:
            key = m.group(1)
            raw[key] = [] if m.group(2).strip() in ("", ">", "|") else [m.group(2)]
        elif key and line.strip():  # a wrapped value, or a "- item" line
            raw[key].append(re.sub(r"^\s*-\s+", "", line) if key in LIST_KEYS else line)

    meta, problems = {}, []
    for key in READ_KEYS & raw.keys():
        parts = [p.translate(_QUOTES).strip() for p in raw[key]]
        if key in LIST_KEYS:
            items = ",".join(parts).strip("[]").split(",")
            meta[key] = [i.strip().strip("'\"") for i in items if i.strip()]
            continue
        value = " ".join(parts).strip()
        if len(value) > 1 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        if key in CHECKS and not CHECKS[key](value):
            if value.lower() not in ("", "unknown"):
                problems.append(f"{key} {value!r}")
            continue
        meta[key] = value

    problems += [f"field {f!r}" for f in meta.get("fields", []) if f not in CANONICAL_FIELDS]
    meta["fields"] = [f for f in meta.get("fields", []) if f in CANONICAL_FIELDS]
    if problems:
        meta["problems"] = problems
    return meta, text[match.end():]
