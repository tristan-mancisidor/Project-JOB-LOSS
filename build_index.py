"""Build index.db, the search index, from corpus/ and synthesis/.

Usage:
    python3 build_index.py            # rebuild
    python3 build_index.py --stats    # what the index holds
"""

import argparse
import os
import sqlite3
import sys

from query import INDEX_PATH, corpus_stats, fill_index, load_all_chunks


def build(index_path=INDEX_PATH):
    """Rebuild the index. Returns the number of passages."""
    chunks = load_all_chunks()
    # Build a temporary file, then swap: a crash leaves the old index in place.
    tmp_path = index_path + ".tmp"
    if os.path.exists(tmp_path):
        os.remove(tmp_path)
    conn = sqlite3.connect(tmp_path)
    try:
        fill_index(conn, chunks)
    finally:
        conn.close()
    os.replace(tmp_path, index_path)
    return len(chunks)


def rebuild_after_ingest(logger, processed, enabled=True, index_path=INDEX_PATH):
    """Rebuild after an ingest. Never raises: the documents are already saved, so
    a failed rebuild is a warning and not a failed run."""
    if not enabled or not processed:
        logger.info("Search index not rebuilt (nothing new, or --no-index).")
        return False
    try:
        n = build(index_path)
    except Exception as exc:
        logger.warning("Search index rebuild FAILED: %s. The documents are saved. "
                       "Run: python3 build_index.py", exc)
        return False
    logger.info("Search index rebuilt: %d passages.", n)
    return True


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stats", action="store_true")
    if ap.parse_args().stats:
        for key, value in corpus_stats().items():
            print(f"{key}: {value}")
    else:
        print(f"Indexed {build()} passages.")
    sys.exit(0)
