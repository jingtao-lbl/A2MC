#!/usr/bin/env python3
"""Validate the DVM-DOS-TEM codebase wiki against the DVM-DOS-TEM source: boundary, commit pins, and the model's own names.

visibility: public

The DVM-DOS-TEM member of the per-model wiki validators (`tools/validate_ecosim_wiki.py`,
`tools/validate_pflotran_wiki.py`, `tools/validate_ats_wiki.py`). The first two checks are the
shared part, `tools/validate_model_wiki.py`: S1, a file or symbol the wiki names exists in the
source; S2, every page pins the profile's commit. S3 is the model's own.

S3, THE NAMES A USER OF THIS MODEL WRITES. They are in three places of the checkout, and none is
a C++ symbol, so S1 cannot check them:

  * PARAMETER LABELS, the `// name:` text of each data line of `parameters/cmt_*.txt`. A wiki page
    named after a parameter file (`cmt_calparbgc.md` for `cmt_calparbgc.txt`) is that file's
    reference: every label of the file must be named on it in backticks (COVERAGE), and the first
    cell of each row of its tables, when it is one backticked name, must be a label of that file
    (TRUTH).
  * OUTPUT VARIABLES, the `Name` column of `config/output_spec.csv`. Every one must be named in
    backticks somewhere in the wiki (COVERAGE). In a table whose header's first cell is `variable`,
    `output` or `name`, a first cell that is one backticked capitalised name must be a row of the
    table (TRUTH).
  * COMMAND-LINE OPTIONS, the long names `src/ArgHandler.cpp` declares for the model, and the
    ones the model's own Python tools declare with `add_argument` (under `pyddt/` and `scripts/`).
    Every backticked `--name` in the wiki must be one of them (TRUTH), unless the line says the
    option is absent.

What makes it FAIL: a parameter file's page that leaves a label out or lists one the file does not
have; an output variable no page names, or one listed that the table does not have; an option the
program does not declare. A parameter file with no page of its name is reported and fails
coverage, since its parameters are then documented nowhere by rule.

usage: validate_dvmdostem_wiki.py --wiki DIR --source CHECKOUT [--commit SHA[,SHA]] [--output REPORT.md]

Author: Jing Tao with Claude
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO))

from validate_model_wiki import declares_absent, run  # noqa: E402

from models.dvmdostem.parameter_parser import read_blocks  # noqa: E402

MODEL = "dvmdostem"
_TICK = re.compile(r"`([^`\n]+)`")
_OPTION = re.compile(r"`(--[a-z][a-z0-9-]*)[^`]*`")
_DECLARED_OPTION = re.compile(r'\(\s*"([a-z][a-z0-9-]*)(?:,[A-Za-z])?"')
_TOOL_OPTION = re.compile(r"""add_argument\(\s*(?:['"]-\w['"]\s*,\s*)?['"](--[a-z][a-z0-9-]*)['"]""")
_OUTPUT_HEADS = ("variable", "output", "name", "output variable")


def parameter_labels(source_root: Path) -> Dict[str, Set[str]]:
    """{file stem: every label any community-type block of the file carries}."""
    out: Dict[str, Set[str]] = {}
    for f in sorted((Path(source_root) / "parameters").glob("cmt_*.txt")):
        out[f.stem] = {p.name for b in read_blocks(f).values() for p in b["params"] if p.name}
    return out


def output_names(source_root: Path) -> Set[str]:
    with open(Path(source_root) / "config" / "output_spec.csv", newline="") as fh:
        return {r["Name"].strip() for r in csv.DictReader(fh) if (r.get("Name") or "").strip()}


def declared_options(source_root: Path) -> Set[str]:
    """The model's options, and those of the Python tools it ships."""
    text = (Path(source_root) / "src" / "ArgHandler.cpp").read_text(errors="replace")
    found = {"--" + m.group(1) for m in _DECLARED_OPTION.finditer(text)}
    for sub in ("pyddt", "scripts"):
        root = Path(source_root) / sub
        if root.is_dir():
            for f in root.rglob("*.py"):
                found |= set(_TOOL_OPTION.findall(f.read_text(errors="replace")))
    return found


def table_first_cells(text: str):
    """(header's first cell lowercased, first cell of a body row) for every table body row."""
    head = None
    for line in text.split("\n"):
        if not line.lstrip().startswith("|"):
            head = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if head is None:
            head = cells[0].lower()
            continue
        if set(cells[0]) <= set("-: "):
            continue
        yield head, cells[0]


def check_names(corpus, source_root: Path, spec) -> Tuple[dict, List[str]]:
    labels = parameter_labels(source_root)
    outputs = output_names(source_root)
    options = declared_options(source_root)

    ticked_all: Set[str] = set()
    missing: Dict[str, List[str]] = {}
    untrue: Dict[str, List[str]] = {}
    pages_of = {Path(page).stem: page for page in corpus.files}
    for page, text in corpus.files.items():
        ticked = {m.group(1).strip() for m in _TICK.finditer(text)}
        ticked_all |= ticked
        stem = Path(page).stem
        if stem in labels:                                         # a parameter file's reference page
            absent = sorted(labels[stem] - ticked)
            if absent:
                missing[page] = [f"parameter `{n}` of {stem}.txt is not named" for n in absent]
            for _head, cell in table_first_cells(text):
                m = re.fullmatch(r"`([^`]+)`", cell)
                if m and m.group(1).strip() not in labels[stem]:
                    untrue.setdefault(page, []).append(f"`{m.group(1)}` is listed and is not a label of {stem}.txt")
        for head, cell in table_first_cells(text):                 # an output-variable table
            m = re.fullmatch(r"`([A-Z][A-Z0-9]{2,})`", cell)
            if m and head in _OUTPUT_HEADS and stem not in labels and m.group(1) not in outputs:
                untrue.setdefault(page, []).append(f"`{m.group(1)}` is listed as an output and is not in output_spec.csv")
        for line in text.split("\n"):                              # command-line options
            for opt in _OPTION.findall(line):
                if opt not in options and not declares_absent(line):
                    untrue.setdefault(page, []).append(f"`{opt}` is not an option ArgHandler.cpp or a shipped Python tool declares")

    no_page = sorted(s for s in labels if s not in pages_of)
    undocumented = sorted(outputs - ticked_all)
    n_missing = sum(len(v) for v in missing.values())
    n_untrue = sum(len(set(v)) for v in untrue.values())
    ok = not (no_page or undocumented or n_missing or n_untrue)

    report = ["## S3 — Parameter labels, output variables and command-line options", "",
              f"- Parameter files: {len(labels)}, labels in all: {sum(len(v) for v in labels.values())} · "
              f"files with no reference page of their name: **{len(no_page)}**"
              + (f" ({', '.join(no_page)})" if no_page else ""),
              f"- Labels a file's own page does not name: **{n_missing}**",
              f"- Output variables of `config/output_spec.csv`: {len(outputs)} · named by no page: "
              f"**{len(undocumented)}**" + (f" ({', '.join(undocumented[:12])}{' ...' if len(undocumented) > 12 else ''})"
                                             if undocumented else ""),
              f"- Options `src/ArgHandler.cpp` and the shipped Python tools declare: {len(options)}",
              f"- Names listed that the checkout does not have: **{n_untrue}**", ""]
    for title, found in (("Labels missing from a parameter file's page", missing), ("Names the checkout does not have", untrue)):
        if found:
            report += [f"### {title}", ""]
            for page in sorted(found):
                for item in sorted(set(found[page]))[:40]:
                    report.append(f"- `{page}`: {item}")
            report.append("")
    detail = (f"{len(no_page)} parameter file(s) without a page, {n_missing} label(s) missing, "
              f"{len(undocumented)} output(s) unnamed, {n_untrue} untrue name(s)")
    return {"name": "S3 input names", "pass": ok, "detail": detail}, report


def main(argv=None) -> int:
    return run(MODEL, "DVM-DOS-TEM", check_names, argv)


if __name__ == "__main__":
    sys.exit(main())
