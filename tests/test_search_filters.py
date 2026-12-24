"""Control: date and evidence filters, and no crowding by one long document.

Run: python3 tests/test_search_filters.py
"""

import os

from ingest_sandbox import finish

import query


def chunk(title, text, published="", evidence=""):
    return {"title": title, "text": text, "kind": "full text", "fields": ["x"],
            "published": published, "evidence": evidence}


def main():
    query.INDEX_PATH = os.path.join(os.path.dirname(__file__), "no-such-index")
    query._FTS_SIGNATURE = None
    chunks = [chunk("Old", "quokka report", "2026-01-05", "study"),
              chunk("New", "quokka report two", "2026-11-05", "commentary"),
              chunk("Month", "quokka report three", "2026-11", "measured"),
              chunk("Undated", "quokka report four", "", "forecast")]
    chunks += [chunk("Long", f"zebrafinch zebrafinch {i}") for i in range(300)]
    chunks += [chunk("Short", "zebrafinch and other words here")]
    query.load_all_chunks = lambda: chunks
    query.FTS = query._memory_index()

    def titles(*args, **kw):
        return {h["title"] for h in query.search(*args, **kw)}

    dated = query.query_corpus("quokka", since="2026-11-03")
    checks = {
        "no filter returns all": titles("quokka") == {"Old", "New", "Month", "Undated"},
        "since keeps new ones and a month-only date":
            titles("quokka", since="2026-11-03") == {"New", "Month"},
        "undated documents are named, not hidden":
            "not known: Undated" in dated and "[Undated" not in dated,
        "evidence filter": titles("quokka", tags=["study", "measured"]) == {"Old", "Month"},
        "a bad tag is an error, not an empty result":
            query.query_corpus("quokka", evidence="proof").startswith("Bad filter"),
        "a bad date is an error, not an empty result":
            query.query_corpus("quokka", since="last month").startswith("Bad date"),
        "a missing date shows as unknown":
            "published: unknown" in query.query_corpus("quokka", evidence="forecast"),
        "a long document does not hide a short one":
            titles("zebrafinch") == {"Long", "Short"},
        "no match says so": "No passages" in query.query_corpus("axolotl"),
    }
    finish(checks)


if __name__ == "__main__":
    main()
