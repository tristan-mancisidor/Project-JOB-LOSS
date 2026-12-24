"""Control: a copy is not loaded twice, and a real second document is kept.

Run: python3 tests/test_copies_not_loaded.py
"""

import os

from ingest_sandbox import finish, report, sandbox

VIDEO = "https://www.youtube.com/watch?v=abcdefghijk"


def doc(summary, url=VIDEO, kind="transcript", published="2026-12-01", body=None):
    return report(summary, body=body).replace(
        "---\n", f"---\nsource_url: {url}\nsource_kind: {kind}\npublished: {published}\n", 1)


def main():
    checks = {}
    with sandbox() as lib:
        first = doc("One.", body="Same words here. " * 50)
        lib.put("first", first)
        checks["same video, other form of the link"] = lib.put(
            "b", doc("Two.", url="https://youtu.be/abcdefghijk?t=9")) == "duplicate"
        checks["same words, other link"] = lib.put(
            "c", doc("Three.", url="https://example.com/z",
                     body="Same  WORDS, here! " * 50)) == "duplicate"
        checks["notes on the same video are kept"] = lib.put(
            "d", doc("Four.", kind="analyst_notes")) == "processed"
        page = "https://www.bls.gov/news.release/empsit.htm"
        lib.put("e", doc("Five.", page, "data_release", "2026-11-06"))
        checks["same page, next month, is kept"] = lib.put(
            "f", doc("Six.", page, "data_release", "2026-12-04")) == "processed"
        checks["the same file again is an update, not a copy"] = (
            lib.put("first", first) == "processed")
        checks["copies leave nothing behind"] = (
            len(os.listdir(lib.corpus)) == len(lib.registry["documents"]) == 4)
    finish(checks)


if __name__ == "__main__":
    main()
