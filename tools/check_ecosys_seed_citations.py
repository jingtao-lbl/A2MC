#!/usr/bin/env python3
"""Check the ecosys curated seed against the source, the field map and the output registry it cites.

visibility: public

ecosys-specific by design, the sibling of tools/check_dvmdostem_seed_citations.py,
tools/check_ecosim_seed_citations.py, tools/check_pflotran_seed_citations.py and
tools/check_ats_seed_citations.py: each seed has its own citation conventions. This seed
(models/ecosys/curated_seed.yaml) keys a parameter by the Fortran variable its input position fills,
as the field map `docs/ecosys-knowledge-base/ecosys_input_fields_<commit>.yaml` names it; cites
source as `f77src/ecosys_core/<file>.f:NNN` (a line, a range `NNN-MMM`, or several separated by
commas) in `code_reference`, `code_location` and inline `[src: ...]`; and names outputs by their
column header in the output registry. Four checks:

  S1  every source citation resolves: the file is in the checkout, each line is in range and the
      first line of each citation is not blank.
  S2  a parameter's `code_location` cites the line that reads it: one of its citations covers the
      first line of the field map's `read_at` for that field. ecosys reads its inputs by position,
      so a citation can resolve and still point at another field's read; this catches it.
  S3  names are the model's: every parameter key is a field-map variable of the plant-type, soil,
      site or topography file; every output named anywhere is a column of the output registry;
      every mechanism named exists; every parameter a mechanism or an output names is under
      `parameters:`.
  S4  a parameter declared `inert: true` is named by no mechanism, no output driver list and not
      by its own `controls`.

What makes it FAIL: any of S1 to S4. Exit 0 when every check passes, 1 when one fails, 2 when the
checks could not run: no checkout is given and none is in $A2MC_MODEL_PATH, or, with `--profile`,
the checkout found is not AT the profile's commit (the checks read the checkout's files, so another
commit's line numbers would be judged against this seed).

usage: check_ecosys_seed_citations.py [--profile P] [--source CHECKOUT] [--yaml SEED]

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

DEFAULT_SEED = REPO / "models" / "ecosys" / "curated_seed.yaml"
KINDS = ("plant_type", "soil", "site", "topography")
MARKER = "f77src/ecosys_driver/main.f"
_CITE = re.compile(r"(f77src/[A-Za-z0-9_/]+\.[fhc]):(\d+(?:-\d+)?(?:,\s*\d+(?:-\d+)?)*)")


def citations(text: str) -> List[Tuple[str, int, int]]:
    """(file, first line, last line) for every citation in a text."""
    out = []
    for m in _CITE.finditer(text or ""):
        for part in re.split(r",\s*", m.group(2)):
            a, _, b = part.partition("-")
            out.append((m.group(1), int(a), int(b or a)))
    return out


def texts_of(seed: dict):
    """(where, text) for every text of the seed that may carry a citation."""
    for kind in ("categories", "mechanisms", "parameters", "outputs"):
        for name, entry in (seed.get(kind) or {}).items():
            for key in ("description", "code_reference", "code_location", "calibration_notes", "notes",
                        "diagnostic_value"):
                if isinstance((entry or {}).get(key), str):
                    yield f"{kind}/{name}/{key}", entry[key]


def field_reads(fmap: dict) -> Dict[str, Tuple[str, int]]:
    """{variable: (file, first reading line)} for every named field of the four parameter files."""
    out: Dict[str, Tuple[str, int]] = {}
    for kind in KINDS:
        for rec in fmap["file_kinds"][kind].get("records") or []:
            fields = rec.get("fields")
            for f in fields if isinstance(fields, list) else []:
                if not f.get("name"):
                    continue
                c = citations(f.get("read_at") or "")
                out.setdefault(f["name"], (c[0][0], c[0][1]) if c else ("", 0))
    return out


def check(seed: dict, source: Path, fmap: dict, registry: dict) -> Dict[str, List[str]]:
    bad: Dict[str, List[str]] = {"S1": [], "S2": [], "S3": [], "S4": []}
    cache: Dict[str, List[str]] = {}
    n_cites = 0
    for where, text in texts_of(seed):                                   # S1
        for f, a, b in citations(text):
            n_cites += 1
            if f not in cache:
                p = source / f
                cache[f] = p.read_text(errors="replace").replace("\r", "").split("\n") if p.is_file() else None
            if cache[f] is None:
                bad["S1"].append(f"{where}: {f} is not in the checkout")
            elif not (1 <= a <= b <= len(cache[f])):
                bad["S1"].append(f"{where}: {f}:{a}-{b} is outside the file's {len(cache[f])} lines")
            elif not cache[f][a - 1].strip():
                bad["S1"].append(f"{where}: {f}:{a} is a blank line")

    reads = field_reads(fmap)
    params = seed.get("parameters") or {}
    for name, entry in params.items():                                   # S2
        if name not in reads or not reads[name][0]:
            continue
        rf, rl = reads[name]
        cited = [(f, a, b) for f, a, b in citations((entry or {}).get("code_location", ""))]
        if not any(f == rf and a <= rl <= b for f, a, b in cited):
            bad["S2"].append(f"{name}: code_location does not cite its reading line {rf}:{rl}")

    columns = {c["name"] for t in registry["tapes"].values() for c in t["columns"]}   # S3
    mechs, outs = seed.get("mechanisms") or {}, seed.get("outputs") or {}
    for name in params:
        if name not in reads:
            bad["S3"].append(f"parameter `{name}` is not a field of the plant-type, soil, site or topography file")
    named_outputs = set(outs)
    for name, e in params.items():
        named_outputs |= set((e or {}).get("affects") or [])
        for m in (e or {}).get("controls") or []:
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
    for o in sorted(named_outputs - columns):
        bad["S3"].append(f"output `{o}` is not a column of the output registry")

    for name, e in params.items():                                       # S4
        if (e or {}).get("inert") and (name in used or e.get("controls")):
            bad["S4"].append(f"`{name}` is declared inert and is named by a mechanism, an output or its own controls")
    bad["_counts"] = [f"{n_cites} citation(s), {len(params)} parameter(s), {len(mechs)} mechanism(s), "
                      f"{len(outs)} output(s)"]
    return bad


def main(argv=None) -> int:
    import yaml
    from models.ecosys.output_parser import REGISTRY
    from models.ecosys.parameter_parser import FIELD_MAP
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--source", default=os.environ.get("A2MC_MODEL_PATH"), help="the ecosys checkout (default $A2MC_MODEL_PATH)")
    ap.add_argument("--yaml", default=str(DEFAULT_SEED), help="the seed (default models/ecosys/curated_seed.yaml)")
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
    if not a.source or not (Path(a.source) / MARKER).is_file():
        print(f"NOT CHECKED: no ecosys checkout at --source or $A2MC_MODEL_PATH ({a.source})", file=sys.stderr)
        return 2
    seed = yaml.safe_load(Path(a.yaml).read_text()) or {}
    fmap = yaml.safe_load(FIELD_MAP.read_text())
    registry = yaml.safe_load(REGISTRY.read_text())
    bad = check(seed, Path(a.source), fmap, registry)
    print(f"seed: {a.yaml}\nsource: {a.source}\n{bad.pop('_counts')[0]}")
    titles = {"S1": "source citations resolve", "S2": "a parameter's code_location cites the line that reads it",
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
