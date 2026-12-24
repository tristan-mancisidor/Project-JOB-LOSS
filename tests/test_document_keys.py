"""Control: date, link, kind and evidence go from a file to the search result.

Run: python3 tests/test_document_keys.py
"""

import os
from unittest import mock

from ingest_sandbox import finish, sandbox

import add_local
import query
from frontmatter import parse_frontmatter

DOC = """---
title: "AI and jobs: what is next"
published: 2026-12-06
source_url: https://example.com/a
source_kind: transcript
evidence: commentary
fields: [entry_level_hiring]
key_concepts: [quokka]
summary: >
  The evidence: thin. He lists
  new jobs too.
---

# AI and jobs: what is next

The quokka text.
"""
WANT = {"title": "AI and jobs: what is next", "published": "2026-12-06",
        "source_url": "https://example.com/a", "source_kind": "transcript",
        "evidence": "commentary", "fields": ["entry_level_hiring"],
        "key_concepts": ["quokka"], "summary": "The evidence: thin. He lists new jobs too."}


def main():
    meta, body = parse_frontmatter(DOC)
    checks = {"all keys read": meta == WANT,
              "the block is not in the body": "quokka text" in body and "source_url" not in body}
    windows = "\ufeff" + DOC.replace("\n", "\r\n").replace('"', "\u201d")
    checks["Windows line ends and curly quotes"] = parse_frontmatter(windows)[0] == WANT
    dashes = DOC.replace("[quokka]", "\n  - quokka\n  - year-end")
    checks["a list with one item per line"] = (
        parse_frontmatter(dashes)[0]["key_concepts"] == ["quokka", "year-end"])
    bad, _ = parse_frontmatter(DOC.replace("commentary", "proven")
                               .replace("2026-12-06", "2026-13-06"))
    checks["a tag or date that is not valid is dropped and named"] = (
        "evidence" not in bad and "published" not in bad and len(bad["problems"]) == 2)
    unknown, _ = parse_frontmatter(DOC.replace("2026-12-06", "unknown"))
    checks["unknown is allowed"] = "published" not in unknown and "problems" not in unknown

    with sandbox() as lib:
        checks["a file with no block is not loaded"] = lib.put("bare", "Text.") == "error"
        checks["a file with no text is not loaded"] = (
            lib.put("empty", DOC.split("# AI")[0]) == "error")
        lib.put("one", DOC)
        with mock.patch.object(query, "CORPUS_DIR", lib.corpus), \
                mock.patch.object(query, "SYNTHESIS_DIR", lib.synthesis), \
                mock.patch.object(query, "INDEX_PATH", os.path.join(lib.folder, "none")):
            query.FTS = query._memory_index()
            hits = query.search("quokka text") + query.search("evidence thin")
        checks["summary and full text both show the date and tag"] = (
            {h["kind"] for h in hits} == {"summary", "full text"}
            and all(h["published"] == "2026-12-06" and h["evidence"] == "commentary"
                    for h in hits))

        lib.put("one", DOC.replace("what is next", "a new name"))
        checks["a new title leaves one entry and one file"] = (
            len(lib.registry["documents"]) == len(os.listdir(lib.corpus)) == 1)
        checks["verify is clean"] = add_local.verify(lib.registry) == []
        os.rename(os.path.join(lib.corpus, os.listdir(lib.corpus)[0]),
                  os.path.join(lib.corpus, "stray.md"))
        checks["verify finds a missing file and a stray file"] = (
            len(add_local.verify(lib.registry)) == 2)
    finish(checks)


if __name__ == "__main__":
    main()
