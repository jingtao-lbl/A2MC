#!/usr/bin/env python3
"""Check the DVM-DOS-TEM curated seed against the source and the model files it cites.

visibility: public

DVM-DOS-TEM-specific by design, the sibling of tools/check_ecosim_seed_citations.py,
tools/check_pflotran_seed_citations.py and tools/check_ats_seed_citations.py: each seed has its
own citation conventions. This seed (models/dvmdostem/curated_seed.yaml) keys a parameter by its
label in `parameters/cmt_*.txt`, cites source as `src/File.cpp:NNN` (a line, a range `NNN-MMM`, or
several separated by commas) in `code_reference`, `code_location` and inline `[src: ...]`, and
names outputs by their `Name` in `config/output_spec.csv`. Four checks:

  S1  every source citation resolves: the file is in the checkout, each line is in range and the
      first line of each citation is not blank.
  S2  a parameter's citation into `src/CohortLookup.cpp` is THE line that reads it. The model
      reads a block by position, so the k-th read call of a file's reader routine reads the k-th
      line of the block; the seed's cited line for the parameter at position k must be that call.
      A citation can resolve and still point at another parameter's read; this catches it. A
      position after a loop in the reader cannot be counted and is reported as not checked.
  S3  names are the model's: every parameter key is a label of the parameter files, every output
      named anywhere is a `Name` of the output table, every mechanism a parameter lists under
      `controls` exists, every parameter a mechanism or an output names is under `parameters:`.
  S4  a parameter declared `inert: true` is named by no mechanism and no output driver list.

Exit 0 when every check passes, 1 when one fails, 2 when the checks could not run: no checkout is
given and none is in $A2MC_MODEL_PATH, or, with `--profile`, the checkout found is not AT the
profile's commit (the checks read the checkout's files, so another commit's line numbers would be
judged against this seed).

`--profile` takes the seed from the profile's entry in rag/milestones.json and finds a checkout
that holds its commit (tools/kb_profile.py), which is how the knowledge-base builder calls it.

usage: check_dvmdostem_seed_citations.py [--profile P] [--source CHECKOUT] [--yaml SEED]

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from models.dvmdostem.parameter_parser import read_blocks  # noqa: E402

DEFAULT_SEED = REPO / "models" / "dvmdostem" / "curated_seed.yaml"
READER = "src/CohortLookup.cpp"
READER_ROUTINE = {"cmt_calparbgc": "assignBgcCalpar", "cmt_bgcvegetation": "assignBgc4Vegetation",
                  "cmt_bgcsoil": "assignBgc4Ground", "cmt_dimvegetation": "assignVegDimension",
                  "cmt_dimground": "assignGroundDimension", "cmt_envcanopy": "assignEnv4Canopy",
                  "cmt_envground": "assignEnv4Ground", "cmt_firepar": "assignFirePar"}
_CITE = re.compile(r"((?:src|include)/[A-Za-z0-9_]+\.(?:cpp|h)):(\d+(?:-\d+)?(?:,\s*\d+(?:-\d+)?)*)")
_READ_CALL = re.compile(r"\bpfll2data(?:_pft)?\s*\(")


def citations(text: str) -> List[Tuple[str, int, int]]:
    """(file, first line, last line) for every citation in a text."""
    out = []
    for m in _CITE.finditer(text or ""):
        for part in re.split(r",\s*", m.group(2)):
            a, _, b = part.partition("-")
            out.append((m.group(1), int(a), int(b or a)))
    return out


def reader_lines(source: Path) -> Dict[str, List]:
    """{file stem: the line of the k-th read call of its reader routine, or None from the first
    loop on, where position can no longer be counted}."""
    lines = (source / READER).read_text(errors="replace").split("\n")
    out: Dict[str, List] = {}
    for stem, routine in READER_ROUTINE.items():
        start = next((i for i, l in enumerate(lines) if re.search(r"CohortLookup::%s\s*\(" % routine, l)), None)
        if start is None:
            out[stem] = []
            continue
        calls, in_loop, depth, opened = [], False, 0, False
        for i in range(start, len(lines)):
            l = lines[i]
            if re.search(r"\bfor\s*\(", l):
                in_loop = True
            if _READ_CALL.search(l):
                calls.append(None if in_loop else i + 1)
            depth += l.count("{") - l.count("}")
            opened = opened or "{" in l
            if opened and depth <= 0:
                break
        out[stem] = calls
    return out


def texts_of(seed: dict):
    """(where, text) for every text of the seed that may carry a citation."""
    for kind in ("categories", "mechanisms", "parameters", "outputs"):
        for name, entry in (seed.get(kind) or {}).items():
            for key in ("description", "code_reference", "code_location", "calibration_notes", "notes", "diagnostic_value"):
                if isinstance(entry.get(key), str):
                    yield f"{kind}/{name}/{key}", entry[key]


def check(seed: dict, source: Path) -> Dict[str, List[str]]:
    bad: Dict[str, List[str]] = {"S1": [], "S2": [], "S3": [], "S4": []}
    cache: Dict[str, List[str]] = {}
    n_cites = 0
    for where, text in texts_of(seed):                                   # S1
        for f, a, b in citations(text):
            n_cites += 1
            if f not in cache:
                p = source / f
                cache[f] = p.read_text(errors="replace").split("\n") if p.is_file() else None
            if cache[f] is None:
                bad["S1"].append(f"{where}: {f} is not in the checkout")
            elif not (1 <= a <= b <= len(cache[f])):
                bad["S1"].append(f"{where}: {f}:{a}-{b} is outside the file's {len(cache[f])} lines")
            elif not cache[f][a - 1].strip():
                bad["S1"].append(f"{where}: {f}:{a} is a blank line")

    labels: Dict[str, Tuple[str, int]] = {}                              # label -> (file stem, position)
    for f in sorted((source / "parameters").glob("cmt_*.txt")):
        blocks = read_blocks(f)
        for p in blocks[sorted(blocks)[0]]["params"]:
            labels.setdefault(p.name, (f.stem, p.position))
        for b in blocks.values():
            for p in b["params"]:
                labels.setdefault(p.name, (f.stem, p.position))
    reads = reader_lines(source)
    params = seed.get("parameters") or {}
    unchecked = 0
    for name, entry in params.items():                                   # S2
        if name not in labels:
            continue
        stem, pos = labels[name]
        cited = [a for f, a, _b in citations(entry.get("code_location", "")) if f == READER]
        want = reads.get(stem, [])[pos] if pos < len(reads.get(stem, [])) else None
        if not cited:
            bad["S2"].append(f"{name}: code_location cites no line of {READER}")
        elif want is None:
            unchecked += 1
        elif cited[0] != want:
            bad["S2"].append(f"{name}: cites {READER}:{cited[0]}, but line {pos + 1} of a {stem}.txt block is read at {READER}:{want}")

    with open(source / "config" / "output_spec.csv", newline="") as fh:   # S3
        outputs = {r["Name"].strip() for r in csv.DictReader(fh) if (r.get("Name") or "").strip()}
    mechs, outs = seed.get("mechanisms") or {}, seed.get("outputs") or {}
    for name in params:
        if name not in labels:
            bad["S3"].append(f"parameter `{name}` is not a label of any parameters/cmt_*.txt")
    named_outputs = set(outs)
    for name, e in params.items():
        named_outputs |= set(e.get("affects") or [])
        for m in e.get("controls") or []:
            if m not in mechs:
                bad["S3"].append(f"parameter `{name}` lists mechanism `{m}`, which the seed does not have")
    for cname, c in (seed.get("categories") or {}).items():
        named_outputs |= set(c.get("key_outputs") or [])
        for m in c.get("mechanisms") or []:
            if m not in mechs:
                bad["S3"].append(f"category `{cname}` lists mechanism `{m}`, which the seed does not have")
    used = set()
    for mname, m in mechs.items():
        named_outputs |= set(m.get("affects") or [])
        used |= set(m.get("parameters") or [])
        for p in m.get("parameters") or []:
            if p not in params:
                bad["S3"].append(f"mechanism `{mname}` names parameter `{p}`, which is not under parameters:")
    for oname, o in outs.items():
        for p in (o.get("direct_drivers") or []) + (o.get("indirect_drivers") or []):
            used.add(p)
            if p not in params:
                bad["S3"].append(f"output `{oname}` names driver `{p}`, which is not under parameters:")
    for o in sorted(named_outputs - outputs):
        bad["S3"].append(f"output `{o}` is not a Name of config/output_spec.csv")

    for name, e in params.items():                                       # S4
        if e.get("inert") and (name in used or e.get("controls")):
            bad["S4"].append(f"`{name}` is declared inert and is named by a mechanism, an output or its own controls")
    bad["_counts"] = [f"{n_cites} citation(s), {len(params)} parameter(s), {len(mechs)} mechanism(s), {len(outs)} output(s); "
                      f"{unchecked} read position(s) after a loop, not checked"]
    return bad


def main(argv=None) -> int:
    import yaml
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--source", default=os.environ.get("A2MC_MODEL_PATH"), help="the dvm-dos-tem checkout (default $A2MC_MODEL_PATH)")
    ap.add_argument("--yaml", default=str(DEFAULT_SEED), help="the seed (default models/dvmdostem/curated_seed.yaml)")
    ap.add_argument("--profile", help="take the seed and the commit from this profile of rag/milestones.json")
    a = ap.parse_args(argv)
    if a.profile:
        import json
        import subprocess
        sys.path.insert(0, str(REPO / "tools"))
        from kb_profile import find_checkout, kb_commit
        ms = json.loads((REPO / "rag/milestones.json").read_text())["milestones"][a.profile]
        if ms.get("curated_yaml_path"):
            a.yaml = str(REPO / ms["curated_yaml_path"])
        found, tried = find_checkout(ms, a.source)
        if not found:
            print(f"NOT CHECKED: no checkout holds {a.profile}'s commit (tried: {', '.join(tried) or 'none'})", file=sys.stderr)
            return 2
        head = subprocess.run(["git", "-C", found, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        if head != kb_commit(ms):
            print(f"NOT CHECKED: {found} is at {head[:9]}, not {a.profile}'s commit {str(kb_commit(ms))[:9]}; "
                  f"the checks read the checkout's files", file=sys.stderr)
            return 2
        a.source = found
    if not a.source or not (Path(a.source) / READER).is_file():
        print(f"NOT CHECKED: no dvm-dos-tem checkout at --source or $A2MC_MODEL_PATH ({a.source})", file=sys.stderr)
        return 2
    seed = yaml.safe_load(Path(a.yaml).read_text()) or {}
    bad = check(seed, Path(a.source))
    print(f"seed: {a.yaml}\nsource: {a.source}\n{bad.pop('_counts')[0]}")
    titles = {"S1": "source citations resolve", "S2": "a parameter's reader citation is the line that reads it",
              "S3": "names are the model's", "S4": "inert parameters are named by nothing"}
    fail = False
    for k in ("S1", "S2", "S3", "S4"):
        print(f"  {k} {titles[k]}: {'PASS' if not bad[k] else 'FAIL (%d)' % len(bad[k])}")
        for line in bad[k][:25]:
            print(f"       {line}")
        fail = fail or bool(bad[k])
    print("OVERALL: " + ("FAIL" if fail else "PASS"))
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
