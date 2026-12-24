"""Control: a running server answers from a rebuilt index without a restart.

Builds a temporary index, queries it, replaces the file the way build_index.py
does, and queries again in the same process.

Run: python3 tests/test_index_reopens.py
"""

import os
import sqlite3
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

import query  # noqa: E402


def write_index(path, text):
    conn = sqlite3.connect(path + ".tmp")
    query.fill_index(conn, [{"title": "Doc", "text": text, "kind": "full text"}])
    conn.close()
    os.replace(path + ".tmp", path)


def main():
    with tempfile.TemporaryDirectory() as d:
        path = query.INDEX_PATH = os.path.join(d, "index.db")
        write_index(path, "the old quokka passage")
        before = "quokka passage" in query.query_corpus("quokka")

        write_index(path, "the new zebrafinch passage")
        after = "zebrafinch passage" in query.query_corpus("zebrafinch")
        gone = "quokka passage" not in query.query_corpus("quokka")

        with open(path + ".tmp", "w") as f:
            f.write("not a database")
        os.replace(path + ".tmp", path)
        survives = "zebrafinch passage" in query.query_corpus("zebrafinch")
        query.FTS.close()

    checks = {
        "first index answers": before,
        "rebuilt index answers in the same process": after,
        "old passages are gone": gone,
        "an unreadable new file leaves the open index in use": survives,
    }
    for name, ok in checks.items():
        print("PASS" if ok else "FAIL", name)
    sys.exit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
