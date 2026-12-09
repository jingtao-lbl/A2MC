#!/usr/bin/env python3
"""A new script in a phase folder names the case template it came from, or says there was none.

visibility: public

WHY. The three-tier rule says a phase starts from the case's template in `use_cases/<Model>_<Case>/scripts/`,
copies it into `memory/phase_results/{stem}/` and adapts it there. Nothing recorded whether that
happened, so a script written from scratch beside a template that already did the job looked exactly
like a legitimate first use. `check_case_script_tier.py` sees only byte-identical duplicates, after
the fact. This makes the choice explicit at the moment the script is added: its docstring (a shell
script's header comment) carries ONE line

    Template: scripts/<name>.py          an adapted copy of that case script template
    Template: case_template/<name>       an adapted copy of one of the case's run files (a launcher)
    Template: <Model>_template/scripts/<name>   an adapted copy of the MODEL's template, which every
                                         case of the model shares (`use_cases/<Model>_template/`)
    Template: tools/<name>               an adapted copy of an A2MC-level tool that serves every
                                         model (one run in place needs no copy and no line)
    Template: none (first use)           written here because no template covers it

and the line is checked:

  * a NEW phase script with neither the line nor byte-identity to a template is reported;
  * the named file must exist in the case's `scripts/` or `case_template/` (a bare name is looked
    up in `scripts/` first), or in its model template's, which must be THIS case's model's: the
    case folder's first token names the model, so `EcoSIM_Lusignan` inherits `EcoSIM_template`;
  * a `tools/<name>` must exist in the repository's `tools/`;
  * `Template: none` is refused when the case, its model template or `tools/` has a template, run
    file or tool of the SAME file name, since that is a copy whose line was never updated, or a rewrite of
    something that exists.

An UNEDITED copy needs no line: byte-identity to a file in any of those folders is its provenance. Archived run files
(`run_tracking/`, `submit_scripts/`) are records, not scripts written for the phase, and are skipped.

SCOPE. Only scripts ADDED in the commit (`--staged`), so nothing written before the rule is
re-litigated; `--all` audits every phase script and reports, for a deliberate review.

    python3 tools/check_script_provenance.py --staged | --all | FILE ...

Exit 0 clean, 1 a violation (blocking in pre-commit check 33).

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PHASE_SCRIPT = re.compile(r"^use_cases/([^/]+)/memory/phase_results/.+\.(py|sh)$")
ARCHIVES = ("/run_tracking/", "/submit_scripts/")
LINE = re.compile(r"^\s*(?:#\s*)?Template:\s*(\S.*?)\s*$", re.M)
HEAD_LINES = 60
TIERS = ("scripts", "case_template")
MODEL_TIER = re.compile(r"(?:^|/)([A-Za-z0-9-]+_template)/(scripts|case_template)/(.+)$")


def model_template(case_name: str, root: Path = ROOT) -> Path | None:
    """The model template folder a case inherits from, `use_cases/<Model>_template`, or None when
    the case folder's first token names no model with a template here, or the folder IS a template."""
    d = root / "use_cases" / (case_name.split("_", 1)[0] + "_template")
    return d if d.is_dir() and d.name != case_name else None


def declared(path: Path) -> str | None:
    """The value of the first `Template:` line in the file's opening lines, or None."""
    try:
        head = "\n".join(path.read_text(errors="replace").splitlines()[:HEAD_LINES])
    except OSError:
        return None
    m = LINE.search(head)
    return m.group(1) if m else None


def judge(path: Path, root: Path = ROOT) -> str | None:
    """A problem with this phase script's provenance, or None when it is stated and true."""
    rel = path.resolve().relative_to(root.resolve()).as_posix()
    m = PHASE_SCRIPT.match(rel)
    if not m or any(a in "/" + rel for a in ARCHIVES):
        return None
    case = root / "use_cases" / m.group(1)
    model = model_template(m.group(1), root)
    tiers = [case / t for t in TIERS if (case / t).is_dir()]
    tiers += [model / t for t in TIERS if model is not None and (model / t).is_dir()]
    try:
        body = path.read_bytes()
    except OSError:
        return None
    for d in tiers:
        for t in d.iterdir():
            if t.is_file() and t.suffix == path.suffix and t.read_bytes() == body:
                return None                       # an unedited copy: identity is its provenance
    tool_twin = root / "tools" / path.name
    if tool_twin.is_file() and tool_twin.read_bytes() == body:
        return None
    value = declared(path)
    if value is None:
        return (f"{rel}: no `Template:` line. Name what it was adapted from (`Template: scripts/<name>`, "
                f"`Template: case_template/<name>`, `Template: <Model>_template/scripts/<name>` or "
                f"`Template: tools/<name>`), or "
                f"write `Template: none (first use)`")
    if value.lower().startswith("none"):
        twins = ["use_cases/" + (d / path.name).relative_to(root / "use_cases").as_posix() for d in tiers
                 if (d / path.name).is_file()]
        twins += [f"tools/{path.name}"] if tool_twin.is_file() else []
        if twins:
            return (f"{rel}: says `Template: none`, but {twins[0]} has the same name; "
                    f"name it, or explain the rewrite in the docstring and rename")
        return None
    name = value.split()[0].strip("`'\"")
    mt = MODEL_TIER.search(name)
    if mt:
        if model is None or mt.group(1) != model.name:
            want = model.name if model is not None else "no model template"
            return (f"{rel}: `Template: {value}` names {mt.group(1)}, but this case's model template "
                    f"is {want}")
        return None if (model / mt.group(2) / mt.group(3)).is_file() else \
            f"{rel}: `Template: {value}` names no file in use_cases/{model.name}/{mt.group(2)}/"
    if name.startswith("tools/"):                   # an A2MC-level tool, shared by every model
        return None if (root / name).is_file() else f"{rel}: `Template: {value}` names no file in tools/"
    for t in TIERS:                                # strip a use_cases/<Model>_<Case>/ or bare tier prefix
        if f"/{t}/" in name:
            return None if (case / t / name.split(f"/{t}/", 1)[-1]).is_file() else \
                f"{rel}: `Template: {value}` names no file in use_cases/{m.group(1)}/{t}/"
        if name.startswith(t + "/"):
            return None if (case / name).is_file() else \
                f"{rel}: `Template: {value}` names no file in use_cases/{m.group(1)}/{t}/"
    if any((case / t / name).is_file() for t in TIERS):
        return None
    return f"{rel}: `Template: {value}` names no file in use_cases/{m.group(1)}/scripts/ or case_template/"


FIGURE_CALL = re.compile(r"\b(?:savefig|save_figure)\s*\(")
FIGURE_TEMPLATE = re.compile(r"(?:figure|plot)", re.I)


def figure_advice(path: Path, root: Path = ROOT) -> str | None:
    """ADVISORY, never blocking: a phase script that saves a figure says `Template: none` while the case
    or its model template holds a figure template.

    The write-time reminder names the case's templates as a script is created, and a figure script
    can still decline them with `none (first use)`, which this checker otherwise accepts whenever no
    template shares the file's NAME. Whether the figure half of a new script should have started from
    the house-style template is a judgement, so this only says so."""
    rel = path.resolve().relative_to(root.resolve()).as_posix()
    m = PHASE_SCRIPT.match(rel)
    value = declared(path)
    if not m or not value or not value.lower().startswith("none"):
        return None
    try:
        if not FIGURE_CALL.search(path.read_text(errors="replace")):
            return None
    except OSError:
        return None
    model = model_template(m.group(1), root)
    dirs = [root / "use_cases" / m.group(1) / "scripts"] + ([model / "scripts"] if model is not None else [])
    found = ["use_cases/" + t.relative_to(root / "use_cases").as_posix() for d in dirs if d.is_dir()
             for t in sorted(d.iterdir()) if t.suffix == ".py" and FIGURE_TEMPLATE.search(t.name)]
    if not found:
        return None
    return (f"{rel}: saves a figure and says `Template: none (first use)`, while {', '.join(found[:3])} "
            f"exist; if the figure half started from one of them, name it on the `Template:` line")


def staged_added(root: Path = ROOT) -> list[Path]:
    names = subprocess.run(["git", "-C", str(root), "diff", "--cached", "--name-only",
                            "--diff-filter=A"], capture_output=True, text=True).stdout.split()
    return [root / n for n in names if PHASE_SCRIPT.match(n)]


def all_phase_scripts(root: Path = ROOT) -> list[Path]:
    names = subprocess.run(["git", "-C", str(root), "ls-files", "--", "use_cases/*/memory/phase_results/*"],
                           capture_output=True, text=True).stdout.split()
    return [root / n for n in names if PHASE_SCRIPT.match(n)]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", type=Path)
    ap.add_argument("--staged", action="store_true", help="phase scripts ADDED in the staged diff")
    ap.add_argument("--all", action="store_true", help="audit every tracked phase script")
    a = ap.parse_args(argv)
    files = [f if f.is_absolute() else ROOT / f for f in a.files]
    if a.staged:
        files += staged_added()
    if a.all:
        files += all_phase_scripts()
    problems = [p for f in files if f.is_file() for p in [judge(f)] if p]
    for f in files:
        adv = figure_advice(f) if f.is_file() else None
        if adv:
            print(f"check_script_provenance: advisory: {adv}")
    if not problems:
        print(f"check_script_provenance: {len(files)} phase script(s) checked, provenance stated")
        return 0
    for p in problems:
        print(f"check_script_provenance: {p}")
    print("  Read the case's template index (use_cases/<Model>_<Case>/scripts/README.md) before writing a "
          "phase script; the three-tier rule is in each phase skill's 'Scripts' section.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
