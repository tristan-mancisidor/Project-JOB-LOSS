"""Load files into the library. This is the only way in: no Google Drive, no network.

Usage:
    python3 add_local.py path/to/file.md [more files]
    python3 add_local.py --verify          # check the list against corpus/

Each file must start with the metadata block (see CLAUDE.md). Load a corrected
file with the same file name to replace its entry. A file that the library
already holds is not loaded again: the link is compared, then the text.
"""

import argparse
import hashlib
import logging
import os
import re
import sys
from datetime import datetime, timezone

import corpus
from corpus import SOURCE_KEYS, write_corpus_file
from frontmatter import parse_frontmatter
from registry import find_document, load_registry, save_registry, upsert_document
from synthesis import remove_entry, write_synthesis

logger = logging.getLogger(__name__)

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))


def previous_synthesis(registry, file_id):
    """Return (title, paths) of a document's own synthesis entries.

    Entries are found by title, and titles are not unique in this archive. If
    another document shares the title, whose entry it is cannot be told, so
    (None, []) is returned and the existing entry is left as it is.
    """
    _, existing = find_document(registry, file_id)
    paths = (existing or {}).get("synthesis_path") or []
    if not paths:
        return None, []
    title = existing["file_name"]
    if any(d["file_name"].strip() == title.strip() and d.get("file_id") != file_id
           for d in registry["documents"]):
        logger.warning("Another document is also titled %r; its summary in "
                       "synthesis/ was not updated", title[:60])
        return None, []
    return title, [paths] if isinstance(paths, str) else list(paths)


def link_key(url):
    """Reduce a link to what identifies the page, so two forms of it compare equal."""
    if not url:
        return None
    video = re.search(r"(?:youtu\.be/|youtube\.com/(?:watch\?(?:.*&)?v=|live/|shorts/))"
                      r"([\w-]{11})", url)
    if video:
        return "youtube:" + video.group(1)
    return re.sub(r"^https?://(www\.)?", "", url.split("#")[0]).rstrip("/")


def text_key(text):
    """Fingerprint of the words, so spacing and punctuation do not matter."""
    words = " ".join(re.findall(r"[a-z0-9]+", text.lower()))
    return hashlib.sha256(words.encode()).hexdigest()[:16]


def find_copy(registry, file_id, meta, fingerprint):
    """Return the entry this document repeats, or None.

    The link is compared first, then the words. One link can give two real
    documents: a transcript and notes on it (different source_kind), or a page
    that is replaced each month (different published date). Those are kept.
    """
    link = link_key(meta.get("source_url"))
    for doc in registry["documents"]:
        if doc.get("file_id") == file_id or doc.get("status") != "processed":
            continue
        if (link and link == link_key(doc.get("source_url"))
                and meta.get("source_kind") == doc.get("source_kind")
                and (not meta.get("published") or not doc.get("published")
                     or meta["published"] == doc["published"])):
            return doc
        if fingerprint == doc.get("text_key"):
            return doc
    return None


def ingest_text(registry, f, text):
    """File one document: corpus, registry and synthesis. Returns (status, detail).

    f holds id, name, mimeType and modifiedTime.
    """
    meta, body = parse_frontmatter(text)
    fields, summary = meta.get("fields"), meta.get("summary")
    if not fields or not summary:
        return "error", "the metadata block needs a valid field and a summary"
    if not body.strip():
        return "error", "there is no text below the metadata block"
    for problem in meta.get("problems", []):
        logger.warning("Ignored %s in %s: not on the closed list", problem, f["name"][:60])
    if not meta.get("evidence"):
        logger.warning("No evidence tag on %s", f["name"][:60])

    _, existing = find_document(registry, f["id"])
    existing = existing or {}
    source_info = {k: meta.get(k) for k in SOURCE_KEYS}
    file_info = dict(f, name=meta.get("title") or f["name"])
    key_concepts = meta.get("key_concepts", [])

    fingerprint = text_key(body)
    if not existing.get("corpus_path"):
        copy_of = find_copy(registry, f["id"], source_info, fingerprint)
        if copy_of:
            return "duplicate", f"copy of {copy_of['file_name']!r}"

    # Read before upsert_document overwrites the title and paths on record.
    replaces, old_paths = previous_synthesis(registry, f["id"])

    corpus_path = write_corpus_file(
        file_info, body, fields=fields, key_concepts=key_concepts, summary=summary,
        source=source_info,
    )
    # A new title gives a new file name. Without this the old text stays in search.
    old_path = existing.get("corpus_path")
    if old_path and old_path != corpus_path:
        old_file = os.path.join(corpus.CORPUS_DIR, os.path.basename(old_path))
        if os.path.exists(old_file):
            os.remove(old_file)

    synthesis_paths = write_synthesis(
        fields=fields, file_name=file_info["name"], summary=summary,
        key_concepts=key_concepts, replaces=replaces,
    )
    if replaces:  # leave the fields the document no longer declares
        for path in old_paths:
            if path not in synthesis_paths:
                remove_entry(path, replaces)

    upsert_document(
        registry, file_info, status="processed", corpus_path=corpus_path,
        synthesis_path=synthesis_paths,
        fields=fields, summary=summary, key_concepts=key_concepts,
        text_key=fingerprint, **source_info,
    )
    return "processed", f"{len(body)} chars, fields={','.join(fields)}"


def add_file(registry, path):
    """Load one file. Returns (status, detail)."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    name = os.path.splitext(os.path.basename(path))[0]
    modified = datetime.fromtimestamp(os.path.getmtime(path), timezone.utc)
    return ingest_text(registry, {
        # Made from the file name, so loading the file again updates its entry.
        "id": hashlib.sha256(name.encode()).hexdigest()[:8] + "-local",
        "name": name,
        "mimeType": "text/markdown",
        "modifiedTime": modified.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }, text)


def verify(registry):
    """Return the problems between the document list and the files in corpus/."""
    listed = {os.path.basename(d.get("corpus_path") or ""): d["file_name"]
              for d in registry["documents"]}
    on_disk = {n for n in os.listdir(corpus.CORPUS_DIR) if n.endswith(".md")}
    return ([f"MISSING: {title}: no file {name or 'on record'}"
             for name, title in listed.items() if name not in on_disk]
            + [f"NOT LISTED: corpus/{name}" for name in sorted(on_disk - set(listed))])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--no-index", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")

    registry = load_registry()
    if args.verify:
        problems = verify(registry)
        print("\n".join(problems) or f"Verified: {len(registry['documents'])} document(s).")
        return 1 if problems else 0
    if not args.files:
        ap.error("name a file to load, or use --verify")

    counts = {}
    for path in args.files:
        status, detail = add_file(registry, path)
        counts[status] = counts.get(status, 0) + 1
        print(f"{status}: {os.path.basename(path)}: {detail}")
    if counts.get("processed"):
        save_registry(registry)
        from build_index import rebuild_after_ingest  # it reads the corpus on import
        rebuild_after_ingest(logger, True, enabled=not args.no_index)
    return 1 if counts.get("error") else 0


if __name__ == "__main__":
    sys.exit(main())
