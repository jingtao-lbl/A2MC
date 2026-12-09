#!/usr/bin/env python3
"""Validate the EcoSIM codebase wiki against the EcoSIM source: boundary, pins, namelist and field names.

visibility: public

The EcoSIM member of the per-model wiki validator family (`tools/validate_ats_wiki.py`,
`tools/validate_pflotran_wiki.py`). The generic `tools/validate_wiki_vs_source.py` checks that
every citation resolves. This adds the three checks a citation cannot carry; S1 and S2 are the
shared ones in `tools/validate_model_wiki.py`.

    S1  boundary    a named routine or module file not in the source is declared external
    S2  pins        every page pins the expected commit and carries a verified date
    S3  names       namelist members and column, plant and layer variable names are in the source

Why S3. An EcoSIM run is configured by a namelist file, and a case scores history fields by name
(`ECO_ET_col`). A wiki that prints a namelist member the model does not declare, or a field it
does not write, passes every citation check and still sends a user to a run file the model
rejects or a target that reads nothing. Two parts:

    members   in a wiki table whose first header cell is `member`, the backticked name that
              starts each row must be declared in a `namelist /group/` statement.
    fields    every backticked name ending `_col`, `_pft` or `_vr` must be in the source, as a
              history field (`fname='...'`) or as a variable. The report counts each role.

The wiki's generated parameter pages are held to the source by
`tools/check_ecosim_tested_params_in_kb.py` and `tools/ecosim_param_source_map.py`, not here.

What makes S3 FAIL: a `member` row whose name no namelist statement declares, or a `_col`, `_pft`
or `_vr` name that is neither a history field nor an identifier in the source. A name on a line
that says it is gone ("removed `X`", "`X` is gone") is counted apart when the source agrees. Fortran is
case-insensitive, so both comparisons are.

Read-only. Exit 0 when no check fails, 1 otherwise.

Usage:
    python tools/validate_ecosim_wiki.py \
        --wiki docs/ecosim-knowledge-base/ecosim-codebase-wiki-cb243228 \
        --source <an EcoSIM checkout AT the wiki's commit> [--commit cb243228] [--output REPORT.md]

A wiki patched to a later commit (its `index.md` lists the patches) is validated against a
checkout at the patched commit; pass the wiki's own commit with `--commit` for the pin check.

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

MODEL = "ecosim"

_FIELD_RE = re.compile(r"`([A-Za-z][A-Za-z0-9_]*_(?:col|pft|vr))`")
_FNAME_RE = re.compile(r"fname\s*=\s*['\"]([^'\"]+)['\"]", re.IGNORECASE)
_WORD_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_NAMELIST_RE = re.compile(r"^\s*namelist\s*/\s*\w+\s*/(.*)$", re.IGNORECASE)
_ROW_NAME_RE = re.compile(r"^\|\s*`([A-Za-z_][A-Za-z0-9_]*)`")


def namelist_members(text: str) -> Set[str]:
    """Names declared by the `namelist /group/ a, b, &` statements of one source file, lower-cased."""
    out: Set[str] = set()
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        m = _NAMELIST_RE.match(lines[i])
        if not m:
            i += 1
            continue
        stmt = m.group(1).split("!")[0]
        while stmt.rstrip().endswith("&") and i + 1 < len(lines):
            i += 1
            stmt = stmt.rstrip()[:-1] + " " + lines[i].split("!")[0].lstrip().lstrip("&")
        out.update(w.lower() for w in _WORD_RE.findall(stmt))
        i += 1
    return out


def member_rows(text: str) -> List[str]:
    """The backticked first-cell names of every table whose first header cell is `member`."""
    names, in_table = [], False
    for line in text.split("\n"):
        if not line.startswith("|"):
            in_table = False
            continue
        first = line.strip("|").split("|")[0].strip().lower()
        if first == "member":
            in_table = True
            continue
        if in_table:
            m = _ROW_NAME_RE.match(line)
            if m:
                names.append(m.group(1))
    return names


def check_names(corpus, source_root: Path, spec) -> Tuple[dict, List[str]]:
    declared: Set[str] = set()
    fnames: Set[str] = set()
    words: Set[str] = set()
    for p in source_files(source_root, spec):
        text = read_source(p)
        declared |= namelist_members(text)
        fnames.update(m.group(1).strip().lower() for m in _FNAME_RE.finditer(text))
        words.update(w.lower() for w in _WORD_RE.findall(text))

    bad_members: Dict[str, List[str]] = {}
    bad_fields: Dict[str, List[str]] = {}
    members: Set[str] = set()
    fields: Set[str] = set()
    said_absent: Set[str] = set()
    for page, text in corpus.files.items():
        for name in member_rows(text):
            members.add(name)
            if name.lower() not in declared:
                bad_members.setdefault(page, []).append(name)
        used: Set[str] = set()
        for line in text.split("\n"):
            found = _FIELD_RE.findall(line)
            if declares_absent(line):       # "removed `X`", "`X` is gone": a statement, not a use
                said_absent.update(n for n in found
                                   if n.lower() not in fnames and n.lower() not in words)
            else:
                used.update(found)
        fields |= used
        for name in sorted(used):
            if name.lower() not in fnames and name.lower() not in words:
                bad_fields.setdefault(page, []).append(name)
    n_hist = sum(1 for n in fields if n.lower() in fnames)
    absent_m = sorted({n for v in bad_members.values() for n in v})
    absent_f = sorted({n for v in bad_fields.values() for n in v})
    said_absent -= set(absent_f)

    report = ["## S3 — Namelist members and field names", "",
              f"- Namelist members listed in `member` tables: {len(members)} · names the source's "
              f"namelist statements declare: {len(declared)} · **not declared: {len(absent_m)}**",
              f"- Distinct backticked `_col`, `_pft`, `_vr` names: {len(fields)} · history fields "
              f"(`fname=`): {n_hist} · identifiers only: {len(fields) - n_hist - len(absent_f)} · "
              f"**in the source in neither role: {len(absent_f)}**",
              f"- Named only on a line that says the name is gone, and gone: {len(said_absent)}"
              + (f" ({', '.join(f'`{n}`' for n in sorted(said_absent))})" if said_absent else ""), ""]
    for label, bad in (("Namelist members no `namelist` statement declares", bad_members),
                       ("Field or variable names the source does not hold", bad_fields)):
        if bad:
            report.append(f"**{label}:**")
            for page in sorted(bad):
                report.append(f"- `{page}`: " + ", ".join(f"`{k}`" for k in bad[page]))
            report.append("")
    if not bad_members and not bad_fields:
        report += ["Every listed namelist member is declared and every field name is in the "
                   "source. ✓", ""]
    n = len(absent_m) + len(absent_f)
    return ({"name": "S3 names", "pass": n == 0,
             "detail": f"{len(absent_m)} members, {len(absent_f)} field names not in source"},
            report)


def main(argv=None) -> int:
    return run(MODEL, "EcoSIM", check_names, argv)


if __name__ == "__main__":
    sys.exit(main())
