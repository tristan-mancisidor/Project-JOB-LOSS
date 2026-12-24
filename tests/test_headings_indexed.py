"""Control: words that appear only in a heading are searchable.

Until 2026-12-21 chunk_markdown treated every line starting with '#' as a
divider and dropped its text, so section titles, hashtag lines and lines like
"#531 had been successful" could not be found.

No network needed.

Run: python3 tests/test_headings_indexed.py
"""

import os
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

import query  # noqa: E402

DOC = """---
title: "Quokka's Report"
fields: [labor_market_data]
---

# Quokka's Report
Opening text.

## Zebrafinch finding
### Narwhal detail
Body of the finding.
#ufo #axolotl
#531 had been successful.

## Closing pangolin
"""


def main():
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "quokka.md"), "w") as f:
            f.write(DOC)
        saved, query.CORPUS_DIR = query.CORPUS_DIR, d
        try:
            chunks = query.load_corpus_chunks()
        finally:
            query.CORPUS_DIR = saved

    texts = [c["text"] for c in chunks]
    finding = next((t for t in texts if "Body of the finding" in t), "")
    checks = {
        "heading is in its section's passage": "Zebrafinch finding" in finding,
        "sub-heading is in the same passage": "Narwhal detail" in finding,
        "hashtag line is kept as text": "#axolotl" in finding,
        "numbered line is kept as text": "#531 had been" in finding,
        "heading at the end is kept": any("Closing pangolin" in t for t in texts),
        "document title is not repeated in the text":
            not any("Quokka" in t for t in texts),
    }
    for name, ok in checks.items():
        print("PASS" if ok else "FAIL", name)
    sys.exit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
