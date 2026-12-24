"""Control: the privacy check finds private words, and stops a real commit.

The names here are made up. Run: python3 tests/test_privacy.py
"""

import os
import shutil
import subprocess
import tempfile

from ingest_sandbox import REPO, finish

import check_privacy as cp


def main():
    checks = {}
    with tempfile.TemporaryDirectory() as d:
        words_file = os.path.join(d, "words")
        with open(words_file, "w") as f:
            f.write("# a note\nZelda\nAcme Widgets\n!Zelda Fitzgerald\n")
        words = cp.load_words(words_file)

        def hit(text):
            return bool(cp.find_private(text, words))

        checks["a word, in any case"] = hit("talk with ZELDA.")
        checks["words joined with - or _"] = hit("acme-widgets_notes.md")
        checks["part of another word is fine"] = not hit("Zeldaville")
        checks["an allowed public name is fine"] = not hit("Zelda Fitzgerald wrote it")
        checks["the private word is still found next to it"] = hit("Zelda Fitzgerald, Zelda")
        checks["email address"] = hit("write to someone" + "@mail.example.org")
        checks["a YouTube name is not an email"] = not hit("@financial_freedom101")
        checks["home folder path"] = hit("/Users/" + "zoe/file") and hit("C:\\Users\\" + "zoe")
        checks["line number is right"] = (
            cp.find_private("a\nb\nZelda", words)[0][0] == 3)
        checks["the report does not repeat the word"] = (
            "zelda" not in str(cp.find_private("Zelda", words)).lower())

        repo = os.path.join(d, "repo")
        os.makedirs(repo)
        shutil.copytree(os.path.join(REPO, ".githooks"), os.path.join(repo, ".githooks"))
        for name in ("check_privacy.py", "setup.sh", ".gitignore"):
            shutil.copy(os.path.join(REPO, name), repo)

        # Git gives hooks and tests these variables. They would point at this repo.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

        def git(*args):
            return subprocess.run(["git", "-C", repo, *args], env=env,
                                  capture_output=True).returncode == 0

        def commit(text, message="msg"):
            with open(os.path.join(repo, "a.md"), "w") as f:
                f.write(text)
            git("add", "-A")
            return git("commit", "-m", message)

        git("init")
        subprocess.run(["sh", os.path.join(repo, "setup.sh")], env=env, capture_output=True)
        checks["a commit with no word list is stopped"] = not commit("clean")
        shutil.copy(words_file, os.path.join(repo, ".private-words"))
        checks["a commit with a private word is stopped"] = not commit("about Zelda")
        checks["a private word in the message is stopped"] = not commit("clean", "for Zelda")
        checks["a clean commit goes in"] = commit("clean")
        checks["the word list is not in git"] = not git("ls-files", "--error-unmatch",
                                                        ".private-words")
        git("config", "user.name", "Zelda")
        checks["a private author name is stopped"] = not commit("clean two")
    finish(checks)


if __name__ == "__main__":
    main()
