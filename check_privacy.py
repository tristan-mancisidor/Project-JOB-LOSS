"""Stop private facts before they get into this repo.

Usage:
    python3 check_privacy.py                  # every file git would keep
    python3 check_privacy.py --staged         # what the next commit holds
    python3 check_privacy.py --message FILE   # a commit message

.githooks/ runs the last two on each commit. setup.sh turns the hooks on.

The private words are in .private-words, one per line. Git ignores that file. A
line that starts with "!" allows a public phrase that holds a private word, for
example "!Jane Public". With no list the check FAILS on purpose: a check with
nothing to look for must not say "clean".

Two things are stopped with or without a list: email addresses, and folder paths
that hold a user name.

Limit: it finds words, not meaning. It cannot see a private fact that is written
with none of the words on the list.
"""

import argparse
import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.abspath(__file__))
WORDS_FILE = os.path.join(REPO, ".private-words")

PATTERNS = [
    ("email address", re.compile(
        r"(?<![\w.+-])[\w.+-]+@(?!users\.noreply\.github\.com|anthropic\.com|example\.com)"
        r"(?:[\w-]+\.)+[a-z]{2,}", re.IGNORECASE)),
    ("folder path with a user name", re.compile(
        r"(?:/Users/|/home/|[A-Za-z]:\\+Users\\+)(?!user\b|YOU\b|Shared\b)[\w.-]+")),
]


def word_pattern(term):
    """Match whole words, in any case, with spaces, "-" or "_" between them."""
    parts = [re.escape(p) for p in re.split(r"[\s_-]+", term) if p]
    return re.compile(r"(?<![^\W_])" + r"[\s_-]+".join(parts) + r"(?![^\W_])", re.IGNORECASE)


def load_words(path=None):
    """Return (private, allowed) patterns. Raises FileNotFoundError with no list."""
    private, allowed = [], []
    with open(path or WORDS_FILE, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.startswith("!"):
                allowed.append(word_pattern(line[1:]))
            elif line and not line.startswith("#"):
                private.append(word_pattern(line))
    if not private:
        raise FileNotFoundError("the list is empty")
    return private, allowed


def find_private(text, words):
    """Return [(line number, reason)]. The reason never repeats the private word."""
    private, allowed = words
    for pattern in allowed:
        # Same length, and line breaks kept, so the line numbers stay right.
        text = pattern.sub(lambda m: re.sub(r"[^\n]", " ", m.group()), text)
    found = []
    checks = [(f"word {i} on the private list", p) for i, p in enumerate(private, 1)]
    for reason, pattern in checks + PATTERNS:
        found += [(text.count("\n", 0, m.start()) + 1, reason)
                  for m in pattern.finditer(text)]
    return sorted(found)


def git(*args):
    return subprocess.run(["git", "-C", REPO, *args], check=True,
                          capture_output=True).stdout


def sources(args):
    """Yield (name, text) for everything to check."""
    if args.message:
        with open(args.message, encoding="utf-8", errors="replace") as f:
            yield "commit message", f.read()
        return
    if args.staged:
        # The author's name goes into the history with every commit.
        yield "commit author", git("var", "GIT_AUTHOR_IDENT").decode()
        yield "commit committer", git("var", "GIT_COMMITTER_IDENT").decode()
        names = git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z")
    else:
        names = git("ls-files", "--cached", "--others", "--exclude-standard", "-z")
    for name in filter(None, names.decode().split("\0")):
        yield f"file name of {name}", name
        if args.staged:
            data = git("show", f":{name}")
        else:
            path = os.path.join(REPO, name)
            if not os.path.isfile(path):
                continue
            with open(path, "rb") as f:
                data = f.read()
        yield name, data.decode("utf-8", errors="replace")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--staged", action="store_true")
    ap.add_argument("--message", metavar="FILE")
    args = ap.parse_args(argv)
    try:
        words = load_words()
    except FileNotFoundError as exc:
        print(f"PRIVACY CHECK FAILED: no private word list at .private-words ({exc}).")
        return 2

    n_found = n_checked = 0
    for name, text in sources(args):
        n_checked += 1
        for line, reason in find_private(text, words):
            n_found += 1
            print(f"PRIVATE: {name}:{line}: {reason}")
    if n_found:
        print(f"PRIVACY CHECK FAILED: {n_found} match(es).")
        return 1
    print(f"Privacy check passed: {n_checked} item(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
