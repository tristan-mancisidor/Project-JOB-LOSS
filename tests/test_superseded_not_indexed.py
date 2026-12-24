"""Control: a corpus file marked superseded_by is not indexed.

A running report that moves to a new id gets a new corpus file. The old
revision's file is kept, with superseded_by in its header, so its registry
entry and synthesis links still resolve. It must not be indexed, or a search
returns two live copies of the same report.

Uses a temporary corpus folder.

Run: python3 tests/test_superseded_not_indexed.py
"""

import os
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

import query  # noqa: E402

LIVE = """---
title: "Running Report REPORT"
file_id: NEWID
fields: [labor_market_data]
---
The zebrafinch outage is described here.
"""

OLD = """---
title: "Running Report REPORT"
file_id: OLDID
superseded_by: NEWID
fields: [labor_market_data]
---
The zebrafinch outage is described here.
"""


def main():
    failures = []
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "live--NEWID.md"), "w") as f:
            f.write(LIVE)
        with open(os.path.join(d, "old--OLDID.md"), "w") as f:
            f.write(OLD)
        saved = query.CORPUS_DIR
        query.CORPUS_DIR = d
        try:
            chunks = query.load_corpus_chunks()
        finally:
            query.CORPUS_DIR = saved

    sources = {c.get("source") or c.get("file") or c.get("path") for c in chunks}
    hits = [c for c in chunks if "zebrafinch" in c["text"]]
    if len(hits) != 1:
        failures.append(f"expected 1 live passage, got {len(hits)} ({sources})")

    real = query.load_corpus_chunks()
    if not real:
        failures.append("real corpus/ loaded no passages")

    if failures:
        for f in failures:
            print("FAIL:", f)
        sys.exit(1)
    print("PASS: superseded corpus file is not indexed")


if __name__ == "__main__":
    main()
