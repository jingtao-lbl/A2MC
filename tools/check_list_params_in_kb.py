#!/usr/bin/env python3
"""Check that every parameter a list samples is covered by the model's knowledge base: seed, graph and wiki.

visibility: public

For any adapter model whose knowledge graph has Parameter, Mechanism and Output nodes joined by
`controls` and `affects` edges, which is the shape every model's graph builder writes. A case
samples parameters; diagnosis then asks the knowledge base how each one reaches the scored
outputs. A parameter with no node is skipped by retrieval, and one with a node and no route to a
scored output answers with nothing, and neither says so. This asks before the ensemble runs.

It reads the profile's graph (`rag/graphs/<profile>.json`), the curated seed the profile names,
and the tracked pages of the profile's wiki. A list row's `name` is turned into the knowledge
base's name for it by the model's backend (`ModelBackend.knowledge_base_name`), so a deck address
is checked as the parameter it is an instance of.

WHAT MAKES IT FAIL, for each distinct parameter the list samples:
  K1  no `parameters` entry in the curated seed, or one with no `calibration_notes`   -> ERROR
  G1  no Parameter node in the profile's graph                                         -> ERROR
  G2  no `controls` edge to a Mechanism                                                -> ERROR
  G3  no scored output is reachable from it within three directed hops, never passing
      through a Category node. With no targets file, any Output node counts            -> ERROR
  W1  no tracked wiki page names it                                                    -> ERROR
and for the targets file, when one is given:
  T0  a target's `variable` is not an Output node of the graph                         -> ERROR
  T1  a scored output that no sampled parameter reaches                                -> WARN
  L0  the list has no rows, or no profile of the model can be resolved                 -> exit 2

Each model has its own tool for a case's parameter list, with the same options and exit codes:
`tools/check_ecosim_tested_params_in_kb.py`, `tools/check_pflotran_tested_params_in_kb.py` and
`tools/check_ats_tested_params_in_kb.py`. The last two are built on this module's
`model_coverage` and `model_main`, and add that the seed's citations resolve at the profile's
commit. Run the model's own tool for a case; this file is their shared part, and its own command
line is the one that reports a scored output no sampled parameter reaches (T1).

Usage:
    source use_cases/<Model>_<Case>/config/<case>_config.sh
    python tools/check_list_params_in_kb.py                 # the list and targets the config names
    python tools/check_list_params_in_kb.py --model <model> --param-list <list.csv> \\
        [--targets <targets.yaml>] [--profile <name>] [--max-hops 3]

Exit 0 clean / 1 warnings only / 2 any error, or it could not run.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import re
import subprocess
import sys
from collections import deque
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))


def graph_index(path: Path):
    """(nodes by id, outgoing edges by source id) of a profile graph."""
    g = json.loads(Path(path).read_text())
    nodes = {n["id"]: n for n in g["nodes"]}
    out: dict = {}
    for e in g["links"]:
        out.setdefault(e["source"], []).append((e["relation_type"], e["target"]))
    return nodes, out


def reachable_outputs(nodes, out, start: str, max_hops: int = 3) -> set:
    """Ids of the Output nodes reachable from `start` in at most `max_hops` directed hops,
    never passing through a Category node."""
    found, seen, q = set(), {start}, deque([(start, 0)])
    while q:
        n, d = q.popleft()
        if d and nodes.get(n, {}).get("node_type") == "Output":
            found.add(n)
        if d == max_hops:
            continue
        for _rel, t in out.get(n, []):
            if t in seen or nodes.get(t, {}).get("node_type") == "Category":
                continue
            seen.add(t)
            q.append((t, d + 1))
    return found


def target_variables(targets_path: Path) -> dict:
    """{target name: [output variable, ...]} from a targets file; the denominator of a ratio
    target is a variable too."""
    import yaml
    doc = yaml.safe_load(Path(targets_path).read_text()) or {}
    targets = doc.get("targets", doc)
    items = targets.items() if isinstance(targets, dict) else (
        (t.get("name", str(i)), t) for i, t in enumerate(targets))
    result = {}
    for name, spec in items:
        if not isinstance(spec, dict) or "variable" not in spec:
            continue
        var = spec["variable"]
        result[name] = list(var) if isinstance(var, (list, tuple)) else [var]
    return result


def wiki_text(wiki_dir: Path, repo: Path = REPO) -> dict:
    """{tracked page: its text} for the profile's wiki; tracked files only, listed by git."""
    try:
        rel = str(Path(wiki_dir).resolve().relative_to(Path(repo).resolve()))
    except ValueError:
        return {}
    listed = subprocess.run(["git", "ls-files", rel], cwd=str(repo), stdout=subprocess.PIPE,
                            universal_newlines=True).stdout.split("\n")
    return {p: (Path(repo) / p).read_text(errors="replace") for p in listed if p.endswith(".md")}


def named_on(name: str, pages: dict) -> list:
    """The pages that name a parameter as a whole word; a name of one or two characters must be
    in backticks, since a bare `M` is in every page. An array element written `NAME(k)` is also
    named by its array, `NAME`, since a wiki describes a Fortran array once for all its elements."""
    names = [name]
    m = re.fullmatch(r"(.+)\(\d+\)", name)
    if m:
        names.append(m.group(1))
    found = []
    for n in names:
        if len(n) < 3:
            pat = re.compile(r"`" + re.escape(n) + r"`")
        else:
            pat = re.compile(r"(?<![A-Za-z0-9_])" + re.escape(n) + r"(?![A-Za-z0-9_])")
        found += [p for p, t in pages.items() if pat.search(t) and p not in found]
    return found


def check(kb_names, seed_params: dict, nodes: dict, out: dict, pages: dict,
          targets: dict = None, max_hops: int = 3):
    """(errors, warnings) for the distinct knowledge-base names a list samples."""
    errors, warnings = [], []
    scored = {}
    for tname, variables in (targets or {}).items():
        for v in variables:
            oid = f"output:{v}"
            if oid not in nodes or nodes[oid].get("node_type") != "Output":
                errors.append(f"T0 target `{tname}`: its variable `{v}` is not an Output node of "
                              f"the graph")
            else:
                scored[oid] = tname
    reached_any = set()
    for name in kb_names:
        pid = f"parameter:{name}"
        entry = seed_params.get(name)
        if not entry:
            errors.append(f"K1 `{name}`: no `parameters` entry in the curated seed")
        elif not str(entry.get("calibration_notes") or "").strip():
            errors.append(f"K1 `{name}`: its seed entry has no `calibration_notes`")
        if pid not in nodes:
            errors.append(f"G1 `{name}`: no Parameter node in the graph")
        else:
            if not any(r == "controls" and nodes.get(t, {}).get("node_type") == "Mechanism"
                       for r, t in out.get(pid, [])):
                errors.append(f"G2 `{name}`: no `controls` edge to a Mechanism")
            reached = reachable_outputs(nodes, out, pid, max_hops)
            if targets:
                hit = reached & set(scored)
                reached_any |= hit
                if not hit:
                    errors.append(f"G3 `{name}`: reaches none of the {len(scored)} scored "
                                  f"output(s) within {max_hops} hops")
            elif not reached:
                errors.append(f"G3 `{name}`: no Output reachable within {max_hops} hops")
        if not named_on(name, pages):
            errors.append(f"W1 `{name}`: named on none of the {len(pages)} tracked wiki pages")
    for oid, tname in scored.items():
        if oid not in reached_any:
            warnings.append(f"T1 target `{tname}`: no sampled parameter reaches "
                            f"`{oid.split(':', 1)[1]}`")
    return errors, warnings


#: The per-parameter and per-seed checks of a model's own coverage tool, in report order.
MODEL_CHECKS = ("S1", "G1", "G2", "G3", "K1", "K2", "W1")


def model_coverage(names, seed_params: dict, nodes: dict, out: dict, pages: dict,
                   only=MODEL_CHECKS, targets: dict = None, max_hops: int = 3) -> dict:
    """{parameter: ["<code> <message>", ...]} for a deck-driven model's own coverage tool.

    The checks, each named by the code the EcoSIM tool uses for its counterpart:
      S1  the knowledge base's example deck sets it: its graph node carries a deck address
      G1  it is a Parameter node of the profile's graph
      G2  it has a `controls` edge to a Mechanism
      G3  an Output is reachable from it within `max_hops` directed hops, never through a
          Category node; with `targets`, a scored output
      K1  it has a curated-seed entry that carries a source citation (`[src: ...]`)
      W1  a tracked wiki page names it
    K2, the seed's citations resolving at the profile's commit, is a property of the whole seed
    and is run by the caller.
    """
    scored = set()
    for variables in (targets or {}).values():
        scored |= {f"output:{v}" for v in variables}
    fails: dict = {}

    def fail(name, code, msg):
        fails.setdefault(name, []).append(f"{code} {msg}")

    for name in names:
        pid = f"parameter:{name}"
        node = nodes.get(pid)
        if "G1" in only and node is None:
            fail(name, "G1", "no Parameter node in the graph")
        if "S1" in only and node is not None and not (node.get("addresses") or []):
            fail(name, "S1", "its graph node carries no deck address: the knowledge base's "
                             "example deck sets no entry of it")
        if node is not None:
            if "G2" in only and not any(r == "controls" and nodes.get(t, {}).get("node_type") == "Mechanism"
                                        for r, t in out.get(pid, [])):
                fail(name, "G2", "no `controls` edge to a Mechanism")
            if "G3" in only:
                reached = reachable_outputs(nodes, out, pid, max_hops)
                if targets and not (reached & scored):
                    fail(name, "G3", f"reaches none of the {len(scored)} scored output(s) within "
                                     f"{max_hops} directed hops (Category nodes excluded)")
                elif not targets and not reached:
                    fail(name, "G3", f"no Output reachable within {max_hops} directed hops "
                                     f"(Category nodes excluded)")
        if "K1" in only:
            entry = seed_params.get(name)
            if not entry:
                fail(name, "K1", "no `parameters` entry in the curated seed")
            elif "[src:" not in " ".join(str(entry.get(k) or "") for k in ("calibration_notes", "code_location")):
                fail(name, "K1", "its seed entry carries no `[src: file:line]` citation")
        if "W1" in only and not named_on(name, pages):
            fail(name, "W1", f"named on none of the {len(pages)} tracked wiki pages")
    return fails


def model_main(model: str, display: str, citation_tool: str, citation_args, argv=None) -> int:
    """The command line shared by a deck-driven model's own tested-parameters tool.

    `citation_tool` is that model's seed-citation checker and `citation_args(profile, model_path)`
    the arguments it takes; its run is check K2. Exit 0 clean, 1 on any failure, 2 when it could
    not run (no list, no profile, or K2 could not read the model source at the profile's commit).
    """
    ap = argparse.ArgumentParser(
        description=f"Check that every parameter a case TESTS is covered by the {display} knowledge base.")
    ap.add_argument("--param-list", action="append", default=[], required=True)
    ap.add_argument("--targets", default=None,
                    help="the case's targets file; with it G3 asks for a route to a SCORED output")
    ap.add_argument("--profile")
    ap.add_argument("--model-path", help="a checkout to read the model source from, for K2")
    ap.add_argument("--only", help="comma-separated subset of " + ",".join(MODEL_CHECKS))
    ap.add_argument("--max-hops", type=int, default=3)
    a = ap.parse_args(argv)
    only = tuple((a.only or ",".join(MODEL_CHECKS)).split(","))
    unknown = [c for c in only if c not in MODEL_CHECKS]
    if unknown:
        print(f"NOT CHECKED: unknown check(s) {unknown}; the checks are {', '.join(MODEL_CHECKS)}")
        return 2
    missing = [x for x in a.param_list if not Path(x).is_file()]
    if missing:
        print(f"NOT CHECKED: no parameter list at {', '.join(missing)}")
        return 2
    try:
        importlib.import_module(f"models.{model}")
        from models import registry
        backend = registry.get_model(model)
        from tools import kb_profile
        profile = a.profile or kb_profile.resolve_or_default(model, model_path=a.model_path).profile
        entry = kb_profile.registry(REPO)[profile]
    except Exception as e:
        print(f"NOT CHECKED: no {display} knowledge-base profile could be resolved: {e}")
        return 2
    graph_path = REPO / "rag" / "graphs" / f"{profile}.json"
    seed_path = REPO / entry["curated_yaml_path"]
    for what, p in (("graph", graph_path), ("curated seed", seed_path)):
        if not p.is_file():
            print(f"NOT CHECKED: the profile's {what} is missing: {p}")
            return 2
    import yaml
    from tools.check_bound_source import read_rows
    names = []
    for pl in a.param_list:
        rows, _cols, _ = read_rows(Path(pl))
        names += [backend.knowledge_base_name((r.get("name") or "").strip())
                  for r in rows if (r.get("name") or "").strip()]
    names = list(dict.fromkeys(names))
    if not names:
        print(f"NOT CHECKED: no rows in {', '.join(a.param_list)}")
        return 2
    targets = None
    if a.targets:
        if not Path(a.targets).is_file():
            print(f"NOT CHECKED: no targets file at {a.targets}")
            return 2
        targets = target_variables(Path(a.targets))
    seed_params = (yaml.safe_load(seed_path.read_text()) or {}).get("parameters") or {}
    nodes, out = graph_index(graph_path)
    wiki_dir = REPO / (entry.get("knowledge_base_dir") or "") / (entry.get("model_wiki_subdir") or "")
    fails = model_coverage(names, seed_params, nodes, out, wiki_text(wiki_dir), only, targets, a.max_hops)

    if "K2" in only:
        r = subprocess.run([sys.executable, str(REPO / citation_tool), *citation_args(profile, a.model_path)],
                           cwd=str(REPO), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           universal_newlines=True)
        not_checked = next((ln.strip() for ln in r.stdout.splitlines() if "NOT CHECKED" in ln), "")
        if not_checked:
            print(f"NOT CHECKED: {citation_tool} could not check the seed's citations: {not_checked}")
            return 2
        if r.returncode != 0:
            fails.setdefault("(seed)", []).append(
                f"K2 {citation_tool} --profile {profile} exits {r.returncode}: a citation in the "
                f"curated seed does not resolve; run it for the list")

    n_fail = sum(len(v) for v in fails.values())
    print(f"{display} KB coverage of {len(names)} tested parameters, profile {profile}, "
          f"checks {','.join(c for c in MODEL_CHECKS if c in only)}: "
          f"{len(names) - len([k for k in fails if k in names])} clean, {n_fail} failure(s)")
    for name, msgs in fails.items():
        for m in msgs:
            print(f"  {name:8s} {m}")
    return 1 if fails else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default=os.environ.get("A2MC_MODEL"))
    ap.add_argument("--param-list", default=os.environ.get("A2MC_PARAM_LIST_FILE"))
    ap.add_argument("--targets", default=os.environ.get("A2MC_VALIDATION_TARGETS"),
                    help="the case's targets file (default: $A2MC_VALIDATION_TARGETS); without "
                         "one, G3 accepts any Output node")
    ap.add_argument("--profile", help="the knowledge-base profile (default: the one the "
                                      "checkout, or the model's single live milestone, resolves to)")
    ap.add_argument("--max-hops", type=int, default=3)
    args = ap.parse_args(argv)
    if not args.model or not args.param_list:
        print("NOT CHECKED: need --model and --param-list, or a sourced site config",
              file=sys.stderr)
        return 2
    if not Path(args.param_list).is_file():
        print(f"NOT CHECKED: no parameter list at {args.param_list}", file=sys.stderr)
        return 2
    try:
        importlib.import_module(f"models.{args.model}")
        from models import registry
        backend = registry.get_model(args.model)
    except Exception as e:
        print(f"NOT CHECKED: model '{args.model}' is not onboarded: {e}", file=sys.stderr)
        return 2
    from tools import kb_profile
    try:
        profile = args.profile or kb_profile.resolve_or_default(args.model).profile
        entry = kb_profile.registry(REPO)[profile]
    except Exception as e:
        print(f"NOT CHECKED: no knowledge-base profile for {args.model}: {e}", file=sys.stderr)
        return 2
    graph_path = REPO / "rag" / "graphs" / f"{profile}.json"
    seed_path = REPO / entry["curated_yaml_path"]
    for what, p in (("graph", graph_path), ("curated seed", seed_path)):
        if not p.is_file():
            print(f"NOT CHECKED: the profile's {what} is missing: {p}", file=sys.stderr)
            return 2

    import yaml
    from tools.check_bound_source import read_rows
    rows, _cols, _ = read_rows(Path(args.param_list))
    names = list(dict.fromkeys(backend.knowledge_base_name((r.get("name") or "").strip())
                               for r in rows if (r.get("name") or "").strip()))
    if not names:
        print(f"NOT CHECKED: {args.param_list} has no rows", file=sys.stderr)
        return 2
    seed_params = (yaml.safe_load(seed_path.read_text()) or {}).get("parameters") or {}
    nodes, out = graph_index(graph_path)
    wiki_dir = REPO / (entry.get("knowledge_base_dir") or "") / (entry.get("model_wiki_subdir") or "")
    pages = wiki_text(wiki_dir)
    targets = None
    if args.targets:
        if not Path(args.targets).is_file():
            print(f"NOT CHECKED: no targets file at {args.targets}", file=sys.stderr)
            return 2
        targets = target_variables(Path(args.targets))

    errors, warnings = check(names, seed_params, nodes, out, pages, targets, args.max_hops)
    for w in warnings:
        print(f"  WARN  {w}")
    for e in errors:
        print(f"  ERROR {e}")
    bad = {m.group(1) for m in (re.match(r"\w+ `([^`]+)`", e) for e in errors) if m} & set(names)
    scope = (f"{len(targets)} target(s) of {Path(args.targets).name}" if targets is not None
             else "no targets file, any output counts")
    print(f"{args.model} knowledge-base coverage of {len(names)} sampled parameter(s) "
          f"({len(rows)} list rows), profile {profile}, {len(pages)} wiki pages, {scope}: "
          f"{len(names) - len(bad)} covered, {len(errors)} error(s), {len(warnings)} warning(s)")
    return 2 if errors else (1 if warnings else 0)


if __name__ == "__main__":
    raise SystemExit(main())
