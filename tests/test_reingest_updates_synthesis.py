"""Control: loading a corrected file updates its summary entry.

Run: python3 tests/test_reingest_updates_synthesis.py
"""

import os

from ingest_sandbox import finish, report, sandbox


def titled(text, title="Quokka REPORT"):
    return text.replace("---\n", f'---\ntitle: "{title}"\n', 1)


def main():
    checks = {}
    with sandbox() as lib:
        def read(field):
            with open(os.path.join(lib.synthesis, field + ".md")) as f:
                return f.read()

        lib.put("a", titled(report("Old quokka summary.")))
        lib.put("b", titled(report("Neighbour summary."), "Other REPORT"))
        lib.put("a", titled(report("New quokka summary.")))
        text = read("labor_market_data")
        checks["new summary replaces the old one"] = (
            "New quokka" in text and "Old quokka" not in text
            and text.count("## Quokka REPORT") == 1)
        checks["neighbour entry untouched"] = "Neighbour summary." in text

        lib.put("a", titled(report("Third.", "ai_layoffs")))
        checks["entry moves when the fields change"] = (
            "Third." in read("ai_layoffs") and "Quokka" not in read("labor_market_data"))

        # Same title, different document: the entry's owner cannot be told.
        lib.put("c", titled(report("Namesake.", "ai_layoffs")))
        lib.put("c", titled(report("Namesake two.", "ai_layoffs")))
        checks["a document with the same title is not overwritten"] = (
            "Third." in read("ai_layoffs"))
    finish(checks)


if __name__ == "__main__":
    main()
