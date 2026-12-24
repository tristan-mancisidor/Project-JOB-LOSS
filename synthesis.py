"""Synthesis writer for Project JOB LOSS.

Writes per-field markdown files to synthesis/by_field/ with document
summaries grouped by research domain. A single document may be written
to multiple field files.
"""

import logging
import os
import re
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

SYNTHESIS_DIR = os.path.join(os.path.dirname(__file__), "synthesis", "by_field")


_SUPERSEDED_RE = re.compile(r"^\*\*Superseded by:\*\*", re.MULTILINE)
_LINK_RE = re.compile(r"^\*\*Full text:\*\*.*\n", re.MULTILINE)


def _find_entry(content, file_name):
    """Return (start, end) of the live "## file_name" entry, or None.

    An entry runs to the next "## " heading. Entries marked "Superseded by:"
    belong to a retired revision and are never matched.
    """
    heading = re.compile(rf"^## {re.escape(file_name)}[ \t]*$", re.MULTILINE)
    for m in heading.finditer(content):
        following = re.compile(r"^## ", re.MULTILINE).search(content, m.end())
        end = following.start() if following else len(content)
        if not _SUPERSEDED_RE.search(content, m.start(), end):
            return m.start(), end
    return None


def remove_entry(relative_path, file_name):
    """Drop a document's live entry from one field file. True if removed."""
    filepath = os.path.join(SYNTHESIS_DIR, os.path.basename(relative_path))
    if not os.path.exists(filepath):
        return False
    with open(filepath, "r") as f:
        content = f.read()
    span = _find_entry(content, file_name)
    if span is None:
        return False
    with open(filepath, "w") as f:
        f.write(content[:span[0]] + content[span[1]:])
    logger.info("Removed old synthesis entry for %s from %s", file_name, relative_path)
    return True


def write_synthesis(fields, file_name, summary, key_concepts=None, date_processed=None,
                    replaces=None):
    """Append a document summary to each matching field markdown file.

    Args:
        fields: List of research domain slugs (e.g., ["advanced_propulsion"]).
        file_name: Name of the source document.
        summary: 2-3 sentence summary string.
        key_concepts: List of key concept strings.
        date_processed: ISO date string. Defaults to now.
        replaces: Title of this same document's existing entry. When given,
            that entry is rewritten in place. Leave it None unless the entry is
            known to belong to this document: titles are not unique.

    Returns:
        List of paths (relative to repo root) for every field file written.
    """
    if date_processed is None:
        date_processed = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if key_concepts is None:
        key_concepts = []

    paths = []
    for field in fields:
        safe_field = field.lower().replace(" ", "_")
        filename = f"{safe_field}.md"
        filepath = os.path.join(SYNTHESIS_DIR, filename)
        relative_path = f"synthesis/by_field/{filename}"

        header = f"# {field.replace('_', ' ').title()}\n\n"

        concepts_line = ", ".join(key_concepts) if key_concepts else ""
        entry = (
            f"## {file_name}\n"
            f"**Processed:** {date_processed}\n\n"
            f"{summary}\n\n"
            f"**Key Concepts:** {concepts_line}\n\n"
            f"---\n\n"
        )

        if os.path.exists(filepath):
            with open(filepath, "r") as f:
                content = f.read()
            span = _find_entry(content, replaces) if replaces else None
            if span:
                old = content[span[0]:span[1]]
                link = _LINK_RE.search(old)
                if link:
                    heading, rest = entry.split("\n", 1)
                    entry = f"{heading}\n{link.group(0)}{rest}"
                content = content[:span[0]] + entry + content[span[1]:]
                with open(filepath, "w") as f:
                    f.write(content)
                logger.info("Updated synthesis for %s → %s", file_name, relative_path)
                paths.append(relative_path)
                continue
            if replaces:
                logger.warning("No live entry titled %r in %s to update",
                               replaces, relative_path)
            if f"## {file_name}" in content:
                logger.debug("Skipping %s — already in %s", file_name, relative_path)
                paths.append(relative_path)
                continue
            content += entry
        else:
            content = header + entry

        with open(filepath, "w") as f:
            f.write(content)

        logger.info("Wrote synthesis for %s → %s", file_name, relative_path)
        paths.append(relative_path)

    return paths
