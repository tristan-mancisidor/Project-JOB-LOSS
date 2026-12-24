"""Shared set-up for the tests: temporary folders. Not a test.

Nothing here writes to the repo's own files.
"""

import contextlib
import logging
import os
import sys
import tempfile
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

import add_local  # noqa: E402
import corpus  # noqa: E402
import synthesis  # noqa: E402


def report(summary, fields="labor_market_data", body=None):
    body = body or f"Body of {summary} " * 60  # two documents never share one text
    return f"---\nfields: [{fields}]\nkey_concepts: [a]\nsummary: {summary}\n---\n{body}"


class Library:
    """A temporary library. put() loads a file and returns its status."""

    def __init__(self, folder):
        self.folder = folder
        self.corpus = os.path.join(folder, "corpus")
        self.synthesis = os.path.join(folder, "synthesis")
        self.registry = {"documents": []}
        os.makedirs(self.corpus)
        os.makedirs(self.synthesis)

    def put(self, name, text):
        path = os.path.join(self.folder, name + ".md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return add_local.add_file(self.registry, path)[0]


@contextlib.contextmanager
def sandbox():
    logging.disable(logging.CRITICAL)
    with tempfile.TemporaryDirectory() as d:
        library = Library(d)
        with mock.patch.object(corpus, "CORPUS_DIR", library.corpus), \
                mock.patch.object(synthesis, "SYNTHESIS_DIR", library.synthesis):
            yield library


def finish(checks):
    for name, ok in checks.items():
        print("PASS" if ok else "FAIL", name)
    sys.exit(0 if checks and all(checks.values()) else 1)
