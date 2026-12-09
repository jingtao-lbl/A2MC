#!/usr/bin/env python3
"""Validate the PFLOTRAN codebase wiki against the PFLOTRAN source: boundary, pins and deck cards.

visibility: public

The PFLOTRAN member of the per-model wiki validator family (`tools/validate_ats_wiki.py`,
`tools/validate_ecosim_wiki.py`). The generic `tools/validate_wiki_vs_source.py` checks that every
citation resolves. This adds the three checks a citation cannot carry; S1 and S2 are the shared
ones in `tools/validate_model_wiki.py`.

    S1  boundary     a named routine or module file not in the source is declared external
    S2  pins         every page pins the expected commit and carries a verified date
    S3  deck cards   every upper-case name the wiki prints in backticks is in the source

Why S3. A PFLOTRAN run is driven by an input deck of upper-case cards (`RATE_CONSTANT`,
`PERM_ISO`), which the source matches as string literals in `select case`. A wiki that prints a
card the source does not read passes every citation check and still sends a user to a deck
PFLOTRAN rejects, or worse, to a card it silently never reads. The same backticked upper-case form
is used for Fortran constants (`UNINITIALIZED_DOUBLE`), so S3 asks for each such name to be in the
source in either role, and reports how many are cards (found as a string literal) and how many
are identifiers only. Fortran is case-insensitive, so the comparison is too.

What makes S3 FAIL: a backticked upper-case name of four or more characters that is neither a
string literal nor an identifier anywhere in the source. Two things are not names in use and are
left out: a fragment ending in an underscore (`GAS_`, a prefix), and a name on a line that says it
is absent ("`X` is NOT FOUND at this commit", "there is no `X` keyword"), which is counted
separately when the source agrees. A name that starts with a string literal ending in an
underscore passes, since the source compares such a literal as a prefix (`END_`, so `END_SUBSURFACE`).

Read-only. Exit 0 when no check fails, 1 otherwise.

Usage:
    python tools/validate_pflotran_wiki.py \
        --wiki docs/pflotran-knowledge-base/pflotran-codebase-wiki-157a26f7 \
        --source <a PFLOTRAN checkout AT 157a26f7> [--commit 157a26f7] [--output REPORT.md]

Author: Jing Tao with Claude
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
for _p in (REPO_ROOT, REPO_ROOT / "tools"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from validate_model_wiki import declares_absent, read_source, run, source_files  # noqa: E402

MODEL = "pflotran"

# A backticked name written wholly in upper case: a deck card or a Fortran constant.
_UPPER_RE = re.compile(r"`([A-Z][A-Z0-9_]{3,})`")
_LITERAL_RE = re.compile(r"'([^'\n]{2,})'|\"([^\"\n]{2,})\"")
_WORD_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def source_names(source_root: Path, spec) -> Tuple[Set[str], Set[str]]:
    """(string literals, identifiers) of the source, upper-cased."""
    literals: Set[str] = set()
    words: Set[str] = set()
    for p in source_files(source_root, spec):
        text = read_source(p)
        for m in _LITERAL_RE.finditer(text):
            lit = (m.group(1) or m.group(2)).strip().upper()
            literals.add(lit)
            # A card can be one word of a longer literal ('RATE_CONSTANT,PREFACTOR').
            literals.update(_WORD_RE.findall(lit))
        words.update(w.upper() for w in _WORD_RE.findall(text))
    return literals, words


def check_deck_cards(corpus, source_root: Path, spec) -> Tuple[dict, List[str]]:
    literals, words = source_names(source_root, spec)
    missing: Dict[str, List[str]] = {}
    names: Set[str] = set()
    said_absent: Set[str] = set()
    by_prefix: Set[str] = set()
    # A string literal that ends in an underscore is compared as a prefix (the block terminator
    # `END_` is matched by StringStartsWith), so any word that starts with it is one the source reads.
    prefixes = {lit for lit in literals if len(lit) >= 4 and lit.endswith("_") and _WORD_RE.fullmatch(lit)}
    for page, text in corpus.files.items():
        used: Set[str] = set()
        for line in text.split("\n"):
            found = [n for n in _UPPER_RE.findall(line) if not n.endswith("_")]   # `GAS_` is a prefix
            if declares_absent(line):
                said_absent.update(n for n in found if n not in literals and n not in words)
            else:
                used.update(found)
        names |= used
        for name in sorted(used):
            if name in literals or name in words:
                continue
            if any(name.startswith(p) for p in prefixes):
                by_prefix.add(name)             # `END_SUBSURFACE`: the source matches `END_` and on
                continue
            missing.setdefault(page, []).append(name)
    said_absent -= {n for v in missing.values() for n in v}
    cards = sum(1 for n in names if n in literals)
    idents = sum(1 for n in names if n not in literals and n in words)
    absent = sorted({n for v in missing.values() for n in v})

    report = ["## S3 — Deck cards and upper-case names", "",
              f"- Distinct backticked upper-case names: {len(names)} · found as a string literal "
              f"(a deck card or keyword): {cards} · found as an identifier only: {idents}",
              f"- Named only on a line that says the name is absent, and absent: "
              f"{len(said_absent)}" + (f" ({', '.join(f'`{n}`' for n in sorted(said_absent))})"
                                       if said_absent else ""),
              f"- Matched by a prefix the source compares (a literal ending in `_`): {len(by_prefix)}"
              + (f" ({', '.join(f'`{n}`' for n in sorted(by_prefix))})" if by_prefix else ""),
              f"- **In the source in neither role: {len(absent)}**", ""]
    if missing:
        report.append("**Names the wiki prints that the source does not hold (a wrong card or "
                      "constant):**")
        for page in sorted(missing):
            report.append(f"- `{page}`: " + ", ".join(f"`{k}`" for k in missing[page]))
        report.append("")
    else:
        report += ["Every backticked upper-case name is in the source. ✓", ""]
    return ({"name": "S3 deck-cards", "pass": not absent,
             "detail": f"{len(absent)} names not in source"}, report)


def main(argv=None) -> int:
    return run(MODEL, "PFLOTRAN", check_deck_cards, argv)


if __name__ == "__main__":
    sys.exit(main())
