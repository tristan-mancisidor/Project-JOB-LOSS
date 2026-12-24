"""Control: a synthesis entry marked **Superseded by:** is not indexed.

Synthesis is append-only, so an entry for a superseded revision keeps its
text. It carries a "**Superseded by:** <live id>" line under its heading, and
query.load_chunks must skip every chunk of that section, including the later
pieces of a section long enough to be split. Other entries are unaffected.

Uses a temporary synthesis folder.

Run: python3 tests/test_superseded_synthesis_not_indexed.py
"""

import os
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

import query  # noqa: E402

LONG_TAIL = "\n\n".join(
    f"Paragraph {i} about the zebrafinch outage, padded. " + "x " * 400
    for i in range(10)
)

FIELD_FILE = f"""# Field

## Old Revision REPORT
**Full text:** [corpus/old--OLDID.md](../../corpus/old--OLDID.md)
**Processed:** 2026-11-20
**Superseded by:** NEWID (Revision 6, 2026-11-27). Not served.

Old summary of the zebrafinch outage.

{LONG_TAIL}

---

## Other Document REPORT
**Full text:** [corpus/other--OTHER.md](../../corpus/other--OTHER.md)
**Processed:** 2026-11-21

The quokka summary stays live.
"""


def main():
    failures = []
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "labor_market_data.md"), "w") as f:
            f.write(FIELD_FILE)
        saved = query.SYNTHESIS_DIR
        query.SYNTHESIS_DIR = d
        try:
            chunks = query.load_chunks()
        finally:
            query.SYNTHESIS_DIR = saved

    old = [c for c in chunks if c["title"] == "Old Revision REPORT"]
    if old:
        failures.append(f"superseded entry served {len(old)} chunk(s)")
    if not any("quokka" in c["text"] for c in chunks):
        failures.append("live entry was dropped")

    if failures:
        for f in failures:
            print("FAIL:", f)
        sys.exit(1)
    print("PASS: superseded synthesis entry is not indexed")


if __name__ == "__main__":
    main()
