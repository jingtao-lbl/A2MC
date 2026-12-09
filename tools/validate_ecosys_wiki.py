#!/usr/bin/env python3
"""Validate the Ecosys codebase wiki against the Ecosys source: boundary, commit pins, and the model's own names.

visibility: public

The Ecosys member of the per-model wiki validators (`tools/validate_ecosim_wiki.py`,
`tools/validate_pflotran_wiki.py`, `tools/validate_ats_wiki.py`). The first two checks are the
shared part, `tools/validate_model_wiki.py`: S1, a file or symbol the wiki names exists in the
source; S2, every page pins the profile's commit. S3 is the model's own. ecosys reads its inputs by
position, so the names a user meets are the Fortran variables each position fills, which the
field map beside the wiki (`docs/ecosys-knowledge-base/ecosys_input_fields_<commit>.yaml`) lists:
S3 checks that every field-map variable appears on the source line the map says reads it, and that
every variable the wiki's inputs section lists in a table is a field-map name or occurs in the source.

What makes it FAIL: a wiki page naming a source file or symbol that is not there, a page pinned to
another commit, a field mapped to a source line that does not read it, or an input variable the
wiki lists that neither the field map nor the source has.

usage: validate_ecosys_wiki.py --wiki DIR --source CHECKOUT [--commit SHA[,SHA]] [--output REPORT.md]

Author: Jing Tao with Claude
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Dict, List, Set

sys.path.insert(0, str(Path(__file__).resolve().parent))

from validate_model_wiki import read_source, run, source_files  # noqa: E402

MODEL = "ecosys"
_CITE = re.compile(r"^(f77src/[\w/]+\.[fhc]):(\d+)(?:-(\d+))?$")
_TABLE_NAME = re.compile(r"^\|[^|\n]*\|\s*`([A-Z][A-Z0-9]*(?:\([^`)]*\))?)`\s*\|", re.M)
_INPUTS_SECTION = "02_inputs_and_initialization/"


def _base(name: str) -> str:
    """`RSC(1,0)` -> `RSC`, `DATAX(NZ)` -> `DATAX`: the Fortran variable a field is stored in."""
    return name.split("(")[0].strip()


def check_field_map(fmap: dict, source_root: Path) -> tuple:
    """(fields, fields with a reading-line citation, fields not on their line, every map name)."""
    n_fields, n_cited, off_line = 0, 0, []
    map_names: Set[str] = set()
    cache: Dict[str, List[str]] = {}
    for kind, k in fmap["file_kinds"].items():
        for rec in k.get("records") or []:
            fields = rec.get("fields")
            for f in fields if isinstance(fields, list) else []:
                n_fields += 1
                if not f.get("name"):          # a value the reader drops, which fills no variable
                    continue
                map_names.add(_base(f["name"]).upper())
                cite = (f.get("read_at") or "").split(";")[0].strip()
                m = _CITE.match(cite)
                if not m:
                    continue
                n_cited += 1
                rel = m.group(1)
                if rel not in cache:
                    path = source_root / rel
                    cache[rel] = read_source(path).split("\n") if path.is_file() else []
                lo = int(m.group(2))
                hi = int(m.group(3) or lo)
                text = " ".join(cache[rel][lo - 1:hi]).upper()
                if _base(f["name"]).upper() not in re.findall(r"[A-Z][A-Z0-9]*", text):
                    off_line.append(f"{kind}: `{f['name']}` is not on `{cite}`")
    return n_fields, n_cited, off_line, map_names


def check_names(corpus, source_root: Path, spec):
    """S3: the variables a user writes in an ecosys input, against the source. Returns (result, report lines)."""
    import yaml
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from models.ecosys.parameter_parser import FIELD_MAP
    fmap = yaml.safe_load(FIELD_MAP.read_text())
    n_fields, n_cited, off_line, map_names = check_field_map(fmap, source_root)

    words: Set[str] = set()
    for p in source_files(source_root, spec):
        words.update(w.upper() for w in re.findall(r"\b[A-Za-z][A-Za-z0-9_]*\b", read_source(p)))
    unknown: Dict[str, List[str]] = {}
    listed = 0
    for page, text in corpus.files.items():
        if not page.startswith(_INPUTS_SECTION):
            continue
        for name in _TABLE_NAME.findall(text):
            listed += 1
            b = _base(name).upper()
            if b not in map_names and b not in words:
                unknown.setdefault(page, []).append(name)

    n_unknown = sum(len(v) for v in unknown.values())
    ok = n_cited > 0 and not off_line and not n_unknown
    report = ["## S3 — Input field names", "",
              f"- Field-map fields: {n_fields} · with a reading-line citation: {n_cited} · "
              f"**not on their reading line: {len(off_line)}**",
              f"- Variables in the first column of the inputs section's tables: {listed} · "
              f"**in neither the field map nor the source: {n_unknown}**", ""]
    report += [f"  - {x}" for x in off_line[:40]]
    for page, names in sorted(unknown.items()):
        report.append(f"  - `{page}`: {', '.join(sorted(set(names)))}")
    report.append("")
    return ({"name": "S3 input names", "pass": ok,
             "detail": f"{n_cited} field(s) checked, {len(off_line)} off their line, {n_unknown} unknown name(s)"},
            report)


def main(argv=None) -> int:
    return run(MODEL, "Ecosys", check_names, argv)


if __name__ == "__main__":
    sys.exit(main())
