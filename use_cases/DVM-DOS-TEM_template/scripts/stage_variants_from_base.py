#!/usr/bin/env python
"""Stage a Phase-5 experiment's variants of DVM-DOS-TEM as copies of one base case's workspace, each with the values of a design file written by the adapter's writer, and verify every one by reading it back from disk.

The design is a JSON file `{"variants": {"V0": {}, "V1": {"<canonical id>": <value>, ...}, ...}}`, where a
canonical id is a parameter label with its plant-type column (`nmax_5`, `cmax_1`, `frprod[6]_3`) or a bare
label for a value of the whole community type (`kn2`). Values are absolute. The variant with no edits is the
control. Two optional parts:

  - `extra_arms`, `{"D0": {"base_dir": <workspace>, "changes": {}}}`: arms staged like the variants, each from
    its own base workspace and read back against that base.
  - `diagnostic_outputs`, one group `{"arms": [...], "monthly_by_layer": [...], "monthly_by_pft": [...]}` or a
    list of groups: outputs switched on monthly in the named arms only. The words after each variable come from
    the base's own `config/output_spec.csv`: `layer` where its Layers column is neither `invalid` nor `forced`,
    `pft` where its PFT column is not `invalid`. `--diag VAR:res,res` with `--diag-arm` adds one more group
    from the command line.

The model writes one time step per variable (src/ModelData.cpp:385-405), so a monthly switch on a variable a
target or a yearly `--extra` reads removes its yearly file. The script refuses that before anything is made,
unless `--diag-replaces-yearly ARM:VAR,VAR` names the arm and the variables: a diagnostic arm may then give
up those yearly outputs, does not switch them on as extras, and the record lists what it gave up, so its
scorer knows which targets it cannot read.

For each arm: the base case's `parameters/` folder is copied and the arm's values written with the adapter's
writer (in place, by position); the adapter's `create_case` then makes the workspace from the base workspace
of the case config. Extra yearly outputs are switched on in every arm with the model's own tool, the
diagnostic outputs in their arms. Then everything is read back from disk:

  - every value of the design is in the file, read through the adapter's parser;
  - every edit the writer is required to add is in the file too: a sampled root share `cpartr` brings its
    plant type's stem share `cpartw` and initial carbon `initvegc*` (models/dvmdostem/allocation.py,
    `coupled_allocation_changes`, the function the writer calls), and those lines are listed in the record;
  - every other parameter line of every file equals the arm's base case's, in every community type;
  - an arm with no edits has parameter files byte-identical to its base case's;
  - `config/config.js` and `submit.sh` equal the base case's once the case directory and name are put back;
    `run-mask.nc` is byte-identical; `config/output_spec.csv` differs from the workspace it was made from
    only in the rows switched on here, and from the base case's also where the base wrote a monthly
    diagnostic this arm does not.

It exits non-zero on any departure, and writes the staging record and a worklist. Nothing is submitted.
What the output-selection tool prints for each arm is kept in <run root>/logs/outspec_<case>.log.
The record carries the command line it was run with, the working directory, the output-selection tool's
resolved path, the prefix and the base root, so the next cycle copies its command from the record.

Run (site config sourced, from the repository root, after copying this script into the phase's results folder):
  python stage_variants_from_base.py --base-case <base case> --base-root <its run root> --design <design.json> \
      --run-root <new run root> --prefix <cycle>_V --extra NETNMIN:yearly --extra INNUPTAKE:yearly,pft \
      --diag-replaces-yearly D1:AVLN,NETNMIN

Author: Jing Tao with Claude Code
"""
import argparse
import filecmp
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent


def _repo():
    for p in [HERE, *HERE.parents]:
        if (p / "models" / "dvmdostem").is_dir():
            return p
    sys.exit("cannot find the repository root above this script")


REPO = _repo()
sys.path.insert(0, str(REPO))
from models.dvmdostem.parameter_parser import DvmdostemParameterParser, parameter_files, read_blocks  # noqa: E402
from models.dvmdostem.allocation import coupled_allocation_changes  # noqa: E402


def read_value(parsed, cid):
    name, _, tail = cid.rpartition("_")
    if name in parsed and tail.isdigit() and parsed[name].kind == "pft":
        return parsed[name].values[int(tail) - 1]
    return parsed[cid].values[0]


def coupled_edits(parsed, edits):
    """The edits the adapter's writer will make for `edits`: the design's own and the ones coupled to a sampled
    root share, as {canonical id: value}. Uses the writer's own function, so the check cannot disagree with it."""
    changes = {}
    for cid, v in edits.items():
        name, _, tail = cid.rpartition("_")
        if name in parsed and tail.isdigit() and parsed[name].kind == "pft":
            changes[(name, int(tail) - 1)] = v
        else:
            changes[(cid, None)] = v
    full = coupled_allocation_changes(parsed, changes)
    return {(n if c is None else f"{n}_{c + 1}"): v for (n, c), v in full.items()}


def parse_outputs(specs):
    return [(e.split(":")[0], e.split(":")[1].split(",") if ":" in e else ["yearly"]) for e in specs]


def spec_columns(spec_path):
    """{variable: {column: cell}} of an output_spec.csv."""
    lines = Path(spec_path).read_text().splitlines()
    head = lines[0].split(",")
    return {row.split(",")[0]: dict(zip(head, row.split(","))) for row in lines[1:] if row.strip()}


def diag_groups(design, cli_diag, cli_arms, base_spec):
    """[(arms, [(VAR, [words])])] from the design and the command line."""
    raw = design.get("diagnostic_outputs") or []
    raw = [raw] if isinstance(raw, dict) else list(raw)
    groups = []
    for g in raw:
        outs = []
        for var in g.get("monthly_by_layer", []):
            words = ["monthly"] + (["layer"] if base_spec[var].get("Layers", "invalid") not in ("invalid", "forced") else [])
            outs.append((var, words))
        for var in g.get("monthly_by_pft", []):
            words = ["monthly"] + (["pft"] if base_spec[var].get("PFT", "invalid") != "invalid" else [])
            outs.append((var, words))
        groups.append((list(g["arms"]), outs))
    if cli_diag:
        groups.append((list(cli_arms), parse_outputs(cli_diag)))
    return groups


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--base-case", required=True)
    ap.add_argument("--design", required=True, type=Path)
    ap.add_argument("--run-root", required=True, type=Path)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--extra", action="append", default=[], help="VAR:res1,res2 switched on in every arm")
    ap.add_argument("--diag", action="append", default=[], help="VAR:res1,res2 switched on in the --diag-arm arms only")
    ap.add_argument("--diag-arm", action="append", default=[], help="an arm that writes the --diag outputs")
    ap.add_argument("--diag-replaces-yearly", action="append", default=[],
                    help="ARM:VAR,VAR -- a diagnostic arm may give up these yearly outputs for monthly ones")
    ap.add_argument("--targets", type=Path, default=os.environ.get("A2MC_VALIDATION_TARGETS"))
    ap.add_argument("--base-root", type=Path, default=os.environ.get("A2MC_OUTPUT_DIR"))
    ap.add_argument("--outspec-tool", default=os.environ.get("A2MC_DVMDOSTEM_TOOLS_ENV", "") + "/bin/pyddt-outspec")
    ap.add_argument("--out", type=Path, default=None, help="staging record (default: staging_record.json beside this script)")
    a = ap.parse_args()

    cmt = int(os.environ["A2MC_DVMDOSTEM_CMT"])
    extras = parse_outputs(a.extra)
    design = json.loads(a.design.read_text())
    arms = {v: {"base_dir": a.base_root / a.base_case, "base_case": a.base_case, "edits": e}
            for v, e in design["variants"].items()}
    for v, x in design.get("extra_arms", {}).items():
        if v in arms:
            sys.exit(f"REFUSED: extra arm {v} has the name of a variant (nothing was made)")
        bd = Path(x["base_dir"])
        arms[v] = {"base_dir": bd, "base_case": bd.name, "edits": x.get("changes", {})}
    groups = diag_groups(design, a.diag, a.diag_arm, spec_columns(a.base_root / a.base_case / "config/output_spec.csv"))
    unknown = {arm for g, _ in groups for arm in g} - set(arms)
    if unknown:
        sys.exit(f"REFUSED: a diagnostic group names {sorted(unknown)}, which the design does not have (nothing was made)")
    diags_of = {v: [o for g, outs in groups if v in g for o in outs] for v in arms}
    replaces = {}
    for r in a.diag_replaces_yearly:
        arm, _, vs = r.partition(":")
        replaces[arm] = set(vs.split(",")) if vs else set()
    bad = set(replaces) - {v for v in arms if diags_of[v]}
    if bad:
        sys.exit(f"REFUSED: --diag-replaces-yearly names {sorted(bad)}, which writes no diagnostic output (nothing was made)")

    # a diagnostic variable read yearly by a target or an extra removes the yearly file: refused unless permitted
    tg = yaml.safe_load(open(a.targets))["targets"] if a.targets else {}
    target_vars = {t["variable"] for t in (tg.values() if isinstance(tg, dict) else tg)}
    yearly_vars = target_vars | {v for v, _ in extras}
    for v in arms:
        clash = sorted({var for var, _ in diags_of[v]} & yearly_vars)
        unpermitted = [c for c in clash if c not in replaces.get(v, set())]
        if unpermitted:
            sys.exit(f"REFUSED: arm {v}: diagnostic output(s) {unpermitted} are read yearly by a target or an --extra; a "
                     "second time step would remove the yearly file (src/ModelData.cpp:385-405). Name them in "
                     "--diag-replaces-yearly for a diagnostic arm that gives them up. Nothing was made")

    parsed_base = {}
    for v, arm in arms.items():
        key = str(arm["base_dir"])
        if key not in parsed_base:
            parsed_base[key] = DvmdostemParameterParser().parse(arm["base_dir"] / "parameters", cmt=cmt)
        for cid in arm["edits"]:
            read_value(parsed_base[key], cid)      # an id the base does not have stops here, before anything is made
    if (extras or groups) and not Path(a.outspec_tool).is_file():
        sys.exit(f"REFUSED: the output-selection tool {a.outspec_tool} does not exist; pass --outspec-tool "
                 "(nothing was made)")
    import importlib
    importlib.import_module("models.dvmdostem")
    from models import registry
    backend = registry.get_model("dvmdostem")
    config = dict(os.environ)
    config["A2MC_OUTPUT_DIR"] = str(a.run_root)
    a.run_root.mkdir(parents=True, exist_ok=True)
    (a.run_root / "logs").mkdir(exist_ok=True)

    record = {"command": " ".join(shlex.quote(x) for x in [sys.executable, *sys.argv]), "cwd": os.getcwd(),
              "outspec_tool": str(Path(a.outspec_tool).resolve()) if (extras or groups) else None, "prefix": a.prefix,
              "base_root": str(a.base_root), "base_case": str(a.base_root / a.base_case), "run_root": str(a.run_root),
              "community_type": cmt, "design": str(a.design), "extra_outputs": [f"{v}:{','.join(r)}" for v, r in extras],
              "diagnostic_outputs": {v: [f"{x}:{','.join(r)}" for x, r in d] for v, d in diags_of.items() if d},
              "yearly_outputs_given_up": {v: sorted(s) for v, s in replaces.items()}, "variants": {}}
    problems = []
    for vname, arm in arms.items():
        case = a.prefix + vname
        case_dir = a.run_root / case
        base_dir, base_pdir, edits = arm["base_dir"], arm["base_dir"] / "parameters", arm["edits"]
        base_parsed = parsed_base[str(base_dir)]
        if case_dir.exists():
            sys.exit(f"REFUSED: {case_dir} exists; a variant is staged once")
        staged = a.run_root / "_staged_parameters" / case
        backend.write_parameter_file(base_pdir, edits, staged)
        backend.create_case(case, staged, config)
        given_up = replaces.get(vname, set())
        outs = [o for o in extras if o[0] not in given_up] + diags_of[vname]
        with open(a.run_root / "logs" / f"outspec_{case}.log", "a") as tool_log:
            for var, res in outs:
                # the file comes first: `--on VAR [RES ...]` takes every word after it
                subprocess.run([a.outspec_tool, str(case_dir / "config" / "output_spec.csv"), "--on", var, *res],
                               check=True, stdout=tool_log, stderr=subprocess.STDOUT)

        # ---- read back from disk ----
        got = DvmdostemParameterParser().parse(case_dir / "parameters", cmt=cmt)
        expected = coupled_edits(base_parsed, edits)
        coupled = {k: v for k, v in expected.items() if k not in edits}
        for cid, want in expected.items():
            have = read_value(got, cid)
            if abs(have - want) > 1e-6 * max(abs(want), 1e-30):
                problems.append(f"{case}: {cid} is {have}, the {'design' if cid in edits else 'coupled edit'} says {want}")
        changed_lines = 0
        for f in parameter_files(base_pdir):
            b, c = read_blocks(f), read_blocks(case_dir / "parameters" / f.name)
            for k in b:
                for pb, pc in zip(b[k]["params"], c[k]["params"]):
                    if pb.tokens != pc.tokens:
                        changed_lines += 1
                        allowed = k == cmt and any(cid == pb.name or cid.rpartition("_")[0] == pb.name for cid in expected)
                        if not allowed:
                            problems.append(f"{case}: {f.name} community type {k} line {pb.name} changed and is not in the design")
                if len(b[k]["params"]) != len(c[k]["params"]):
                    problems.append(f"{case}: {f.name} community type {k} has a different number of lines")
        if not edits:
            same = all(filecmp.cmp(f, case_dir / "parameters" / f.name, shallow=False) for f in parameter_files(base_pdir))
            if not same:
                problems.append(f"{case}: the control's parameter files are not byte-identical to its base case's")
        for rel in ("config/config.js", "submit.sh"):
            mine = (case_dir / rel).read_text().replace(str(case_dir), "<CASE_DIR>").replace(case, "<CASE>")
            theirs = (base_dir / rel).read_text().replace(str(base_dir), "<CASE_DIR>").replace(arm["base_case"], "<CASE>")
            if mine != theirs:
                problems.append(f"{case}: {rel} differs from its base case's beyond the case directory and name")
        if not filecmp.cmp(base_dir / "run-mask.nc", case_dir / "run-mask.nc", shallow=False):
            problems.append(f"{case}: run-mask.nc differs from its base case's")
        # the spec comes from the workspace create_case copies, so it may differ from that one only in the rows
        # switched on here; from the arm's base case it may also differ where the base wrote a monthly
        # diagnostic this arm does not, and nowhere else
        c_spec = (case_dir / "config/output_spec.csv").read_text().splitlines()
        s_spec = (Path(config["A2MC_BASE_PARAM_FILE"]).parent / "config/output_spec.csv").read_text().splitlines()
        b_spec = (base_dir / "config/output_spec.csv").read_text().splitlines()
        switched = sorted(l.split(",")[0] for l, m in zip(c_spec, s_spec) if l != m)
        from_base = sorted(l.split(",")[0] for l, m in zip(c_spec, b_spec) if l != m)
        allowed_rows = {v for v, _ in outs}
        if len(s_spec) != len(c_spec) or not set(switched) <= allowed_rows:
            problems.append(f"{case}: output_spec.csv differs from the workspace it was made from in rows {switched}, "
                            f"allowed {sorted(allowed_rows)}")
        b_cols = spec_columns(base_dir / "config/output_spec.csv")
        unexplained = [r for r in from_base if r not in allowed_rows and b_cols.get(r, {}).get("Monthly") != "m"]
        if len(b_spec) != len(c_spec) or unexplained:
            problems.append(f"{case}: output_spec.csv differs from its base case's in rows {unexplained}, which this arm "
                            "neither switched on nor dropped as a monthly diagnostic of the base")
        record["variants"][case] = {"base_case": str(base_dir),
                                    "edits": {k: float(f"{v:.8g}") for k, v in edits.items()}, "parameter_lines_changed": changed_lines,
                                    "coupled_edits": {k: float(f"{v:.10g}") for k, v in coupled.items()},
                                    "base_values": {k: float(f"{read_value(base_parsed, k):.8g}") for k in edits},
                                    "output_spec_rows_switched": switched, "output_spec_rows_differing_from_base_case": from_base}
        print(f"{case}: from {arm['base_case']}, {len(edits)} value(s) written, {changed_lines} parameter line(s) "
              f"differ from its base case, output rows differing from it {from_base}")

    record["problems"] = problems
    out = a.out or (HERE / "staging_record.json")
    out.write_text(json.dumps(record, indent=1) + "\n")
    (a.run_root / f"worklist_{a.prefix.rstrip('_')}.txt").write_text("".join(f"{a.prefix}{v}\n" for v in arms))
    if problems:
        print("\n".join("PROBLEM " + p for p in problems), file=sys.stderr)
        return 1
    print(f"staged and verified {len(arms)} arm(s) under {a.run_root}; nothing submitted")
    return 0


if __name__ == "__main__":
    sys.exit(main())
