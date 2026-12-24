"""Full-text corpus writer for Project JOB LOSS.

Stores the complete text of each source document once, in corpus/, under a
header that carries its date, link and evidence tag. Nothing here calls an API.
"""

import logging
import os
import re
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

CORPUS_DIR = os.path.join(os.path.dirname(__file__), "corpus")

_SLUG_STRIP_RE = re.compile(r"[^a-z0-9]+")
MAX_SLUG_CHARS = 80

SOURCE_KEYS = ("published", "source_url", "source_kind", "evidence")

# Exported transcripts prefix each line with a timecode immediately followed by
# the same offset spelled out, fused together with no separator:
#     "2:01:462 hours, 1 minute, 46 secondsBut do you think..."
# The spelled-out half is pure noise: it is redundant with the timecode, it
# pollutes BM25 with "hours"/"minutes"/"seconds" tokens on every line, and it
# corrupts any passage quoted from the transcript. The timecode itself is kept,
# normalized to "[2:01:46] ", since it is what makes a quote citable.
_TIMESTAMP_RE = re.compile(
    r"^(\d{1,2}:\d{2}(?::\d{2})?)(?:\d+\s+(?:hours?|minutes?|seconds?),?\s*)+",
    re.MULTILINE,
)


def clean_transcript_text(text):
    """Normalize fused transcript timestamps. Non-transcript docs pass through."""
    return _TIMESTAMP_RE.sub(r"[\1] ", text)


def slugify(file_name):
    """Turn a document title into a filesystem-safe slug."""
    slug = _SLUG_STRIP_RE.sub("-", file_name.lower()).strip("-")
    return slug[:MAX_SLUG_CHARS].rstrip("-") or "untitled"


def corpus_filename(file_name, file_id):
    """Build a stable corpus filename for a document.

    The file id suffix keeps two documents with similar titles — and the
    known duplicate ingests of the same interview — from colliding on one file.
    """
    return f"{slugify(file_name)}--{file_id[:8]}.md"


def _yaml_list(values):
    return "[" + ", ".join(values) + "]"


def write_corpus_file(file_info, text, fields=None, key_concepts=None,
                      summary=None, ingested=None, source=None):
    """Write one document's full text to corpus/ with a provenance header.

    Args:
        file_info: dict with id, name, mimeType, modifiedTime.
        text: The full extracted document text.
        fields: List of canonical field slugs (from the registry).
        key_concepts: List of key concept strings (from the registry).
        summary: Existing summary string, preserved in the header if present.
        ingested: ISO date string. Defaults to today.
        source: Dict that may hold published, source_url, source_kind, evidence.
            A missing value is written as "unknown", never guessed.

    Returns:
        Repo-relative path to the written file.
    """
    if ingested is None:
        ingested = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    fields = fields or []
    key_concepts = key_concepts or []

    os.makedirs(CORPUS_DIR, exist_ok=True)

    filename = corpus_filename(file_info["name"], file_info["id"])
    filepath = os.path.join(CORPUS_DIR, filename)
    relative_path = f"corpus/{filename}"

    # Quote the title: it routinely contains ':' and '-', which are YAML syntax.
    title = file_info["name"].replace('"', "'")

    header_lines = [
        "---",
        f'title: "{title}"',
        *(f"{key}: {(source or {}).get(key) or 'unknown'}" for key in SOURCE_KEYS),
        f'file_id: {file_info["id"]}',
        f'mime_type: {file_info["mimeType"]}',
        f'last_modified: {file_info.get("modifiedTime", "")}',
        f"ingested: {ingested}",
        f"fields: {_yaml_list(fields)}",
        f"key_concepts: {_yaml_list(key_concepts)}",
    ]
    if summary:
        collapsed = " ".join(summary.split()).replace('"', "'")
        header_lines.append(f'summary: "{collapsed}"')
    header_lines += ["---", "", f"# {file_info['name']}", ""]

    cleaned = clean_transcript_text(text).strip()
    # The heading is written above, so do not repeat one the document has.
    first, _, rest = cleaned.partition("\n")
    if first.strip() == f"# {file_info['name']}":
        cleaned = rest.strip()

    with open(filepath, "w") as f:
        f.write("\n".join(header_lines))
        f.write(cleaned)
        f.write("\n")

    logger.info(
        "Wrote corpus file: %s (%d chars, %d stripped from timestamps)",
        relative_path, len(cleaned), len(text) - len(cleaned),
    )
    return relative_path
