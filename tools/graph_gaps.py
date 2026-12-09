#!/usr/bin/env python
"""Check and promote KNOWLEDGE-GRAPH GAP CANDIDATES: nodes and edges the model's graph lacks.

visibility: public
Author: Jing Tao with Claude on Perlmutter

A calibration cycle reasons from the model's knowledge graph (`tools/kb_network.py`) and confirms
each route in model source. Where the source shows a link the graph does not hold, the link is a
GAP. `write-report` requires each cycle report to draw the tested parameters' FULL mechanism
network (`tools/plot_kb_network.py`), stored edges and gaps distinguished, and to stage every gap in
the report's own folder:

    use_cases/<Model>_<Case>/reports/<cycle report>/graph_gap_candidates.yaml   staged by the agent
            |  the agent reviews each entry at the end of the cycle (review: accepted | rejected),
            |  citations re-verified at the round's commit; the PI may revisit any entry later
            v
    models/<model>/graph_gap_candidates.yaml        accepted gaps, awaiting the build side
            |  the curated seed gains the fact (inject-knowledge; wire-knowledge-graph when the builder
            |  cannot read the seed field), then the model's builder runs with no flags: a staged,
            |  proportional update whose guards confirm nothing committed was lost and record what the
            |  build added, promoted only when they pass
            v
    the knowledge graph        `verify` confirms which entries the committed graph now holds;
                               `verify --mark` stamps each one `in_graph: <date>`

A candidate is justified by SOURCE, never by a measurement: the model graph represents source-code
relationships and a measured response is a property of one run (`phase6-refinement` Step 3). So every entry carries a `file:line`, and the measurement that prompted the source read
goes in `prompted_by`, as the reason it was looked for rather than the reason it is true.
Design and reasons: `memory/dev_logs_adapterkit/20261017d_A_Cycle_Report_Draws_The_Tested_Mechanism_Network_And_Stages_Its_Gaps.md`.

THE FILE (both locations share the schema):

    schema: 1
    model: ecosim
    profile: ecosim-cb243228          # the registered profile whose graph lacks the link
    source_commit: 0340d71b           # the model commit the citations were read at
    new_nodes:                        # endpoints the graph does not have, with what they are
      mechanism:Phosphorus_Growth_Limit: "RFP1, the P limit on growth ..."
    candidates:
      - id: G1
        from: parameter:CPLF
        relation: controls            # the four shapes the graph holds, below
        to: mechanism:Phosphorus_Growth_Limit
        source: f90src/Plant_bgc/PlantBranchMod.F90:3241     # or a list: the chain, one line per step
        claim: "CPLF sets the P cost per gram of new leaf in RFP1's denominator"
        prompted_by: "EcoSIM_Lusignan R2 c01 E2: CPLF 0.020 cut GPP 30% at base 3678 (stem 20261017j)"
        found: 2026-10-17
        review: pending               # pending | accepted | rejected, set at cycle end (PI, 2026-10-20: by the agent)
        review_note: ""

ONLY THE FOUR EDGE SHAPES THE GRAPH HOLDS: parameter -controls-> mechanism, mechanism -affects->
output, parameter -affects-> output (an indirect driver), parameter -depends_on-> parameter. The graph
has no mechanism-to-mechanism edge, so a route that runs through two mechanisms (leaf mass, then light
interception, then GPP) is entered in the nearest shape the builder can hold, with the whole chain in
`source` as a list of citations, one per step, and named in `claim`.

WHAT MAKES `check` FAIL (exit 1), named first (`feedback_a_check_that_cannot_fail`):
  * a missing or malformed field; a node id whose type is not parameter/mechanism/output/category,
    or whose name is empty or padded with whitespace;
    an edge shape outside the four above; a duplicate id; a review state outside the three;
  * a `source` citation that is not `path/File.ext:N` or `:N-M`: an edge with no source line is a
    claim no one can check, and the measurement alone never justifies it;
  * an endpoint absent from BOTH the profile's graph and `new_nodes`;
  * an edge the graph ALREADY holds (either direction, any of the three relations): not a gap. Unless
    the entry is marked `in_graph`, or it is a staged candidate whose PROMOTED COPY vouches for it: the
    model file, for the same profile, holds an entry whose `promoted_from` names this file and this id
    (`promoted_key`), with the same edge, marked `in_graph`. That candidate was a gap and is now built;
    `check` lists it as such. A copy with no mark is still refused, naming `verify --mark`.
THE SOURCE GATE (with --model-path or $A2MC_MODEL_PATH; `promote` REQUIRES it). Every citation is read
in the model's git checkout at the entry's own `source_commit` (else the file's), through the
commit-addressed reader of `tools/ecosim_param_source_map.py`:
  * the cited file exists at that commit (a bare basename must be unique) and the lines are in range;
  * a citation written `File.F90:N (Routine)` names the routine that ENCLOSES those lines;
  * at least one Fortran citation per candidate names its routine (`annotate` adds them from source);
  * WARN (EcoSIM): an edge from a parameter none of whose cited lines (+-2) mention that parameter's
    Fortran variables, aliases or one-hop derived names (the curated-seed checker's W1).
A gap is therefore checked against the same standard as the curated seed it is headed for
(`tools/check_ecosim_seed_citations.py` E1-E3, W1), before promotion rather than after.

`promote` refuses a file that fails `check` (source gate included), moves only `review: accepted`
entries, skips one whose (from, relation, to) is already in the model file, and stamps
`promoted_from` and `promoted_at`. `annotate` appends the enclosing routine, read from source at the
entry's commit, to every Fortran citation that names none.

`verify` reads the model file against the profile's graph COMMITTED at HEAD (or `--graph <file>`, such
as a staged build's) and sorts every accepted entry by whether the graph holds its exact edge (from,
relation, to):
  in the graph, marked `in_graph`      built
  in the graph, not marked             built but unrecorded; `--mark` stamps it
  not in the graph, not marked         awaiting the build side
  not in the graph, marked `in_graph`  LOST: exit 1, since the graph once held it
`promoted_at` records the move from a cycle report into the model file, NOT into the graph, which is
why the graph's own marker is `in_graph`. An entry marked `in_graph` is exempt from `check`'s "already
joined: not a gap" rule: it was a gap, and `verify` now holds it to the graph instead. The mark is
written on the model file's copy only, never on the cycle report's staging file, so the staging file
is judged through its copy (the exception above), and `check` on it prints which candidates are built.

Usage:
    python tools/graph_gaps.py check use_cases/<Model>_<Case>/reports/<cycle report>/graph_gap_candidates.yaml
    python tools/graph_gaps.py check models/ecosim/graph_gap_candidates.yaml
    python tools/graph_gaps.py promote use_cases/<Model>_<Case>/reports/<cycle report>/graph_gap_candidates.yaml [--dry-run]
    python tools/graph_gaps.py annotate <file>                 # each takes --model-path, default $A2MC_MODEL_PATH
    python tools/graph_gaps.py verify models/ecosim/graph_gap_candidates.yaml [--graph <file>] [--mark]
"""
from __future__ import annotations

import argparse
import datetime as _dt
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
SCHEMA = 1
TYPES = ("parameter", "mechanism", "output", "category")
RELATIONS = ("controls", "affects", "depends_on")
SHAPES = {("parameter", "controls", "mechanism"), ("mechanism", "affects", "output"),
          ("parameter", "affects", "output"), ("parameter", "depends_on", "parameter")}
REVIEWS = ("pending", "accepted", "rejected")
SOURCE = re.compile(r"^(?P<path>[\w./-]+\.(?:F90|f90|F|f|c|cc|cpp|h|hh|hpp|py|in|xml)):(?P<a>\d+)(?:-(?P<b>\d+))?"
                    r"(?:\s*\(\s*(?P<routine>[A-Za-z_]\w*)\s*\))?$")
FORTRAN = (".f90", ".f")
#: <type>:<name>, the name as the model's graph spells it: any characters but a line break, neither
#: starting nor ending with whitespace. Graphs name nodes with spaces, parentheses, brackets, slashes and
#: colons (`parameter:nfall(0)`, `output:Time [h]`, `parameter:fates_x:pft10`); whether a name exists is
#: decided by the graph and `new_nodes`, not by this pattern.
NODE = re.compile(r"^(%s):(?=\S)[^\n]*(?<=\S)$" % "|".join(TYPES))
REQUIRED = ("id", "from", "relation", "to", "source", "claim", "prompted_by", "found", "review")


def _load_graph(profile: str):
    spec = importlib.util.spec_from_file_location("_kb_network", REPO / "tools" / "kb_network.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_kb_network"] = mod
    spec.loader.exec_module(mod)
    path = REPO / "rag" / "graphs" / f"{profile}.json"
    if not path.is_file():
        raise FileNotFoundError(f"rag/graphs/{profile}.json absent: profile {profile!r} has no graph")
    return mod.Graph(path)


def has_edge(g, a: str, b: str) -> bool:
    """True if the graph joins a and b along any flow or coupling relation, either direction."""
    return any(t == b and at["relation_type"] in RELATIONS for t, at in g.out.get(a, [])) or \
        any(t == a and at["relation_type"] in RELATIONS for t, at in g.out.get(b, []))


def promoted_key(path, cid) -> str:
    """The `promoted_from` value `promote` writes for candidate `cid` of the staging file `path`: the
    file relative to the repository when it lies inside it, else as given, then `#<id>`."""
    try:
        rel = Path(path).resolve().relative_to(REPO)
    except ValueError:
        rel = path
    return f"{rel}#{cid}"


def promoted_copies(path, doc: dict, models_root: Path | None = None) -> dict:
    """-> {candidate id: its promoted copy} for the candidates of the staging file `path` whose copy in
    `models/<model>/graph_gap_candidates.yaml` names this file and id in `promoted_from` and holds the
    same edge, in a model file for the same profile. Empty when there is no such file or it is `path`."""
    dst = (models_root or REPO / "models") / str(doc.get("model")) / "graph_gap_candidates.yaml"
    if not dst.is_file() or dst.resolve() == Path(path).resolve():
        return {}
    try:
        model_doc = yaml.safe_load(dst.read_text()) or {}
    except (OSError, yaml.YAMLError):
        return {}
    if model_doc.get("profile") != doc.get("profile"):
        return {}
    by_key = {str(e.get("promoted_from")): e for e in model_doc.get("candidates") or [] if isinstance(e, dict)}
    out = {}
    for c in doc.get("candidates") or []:
        if not isinstance(c, dict):
            continue
        e = by_key.get(promoted_key(path, c.get("id")))
        if e and all(str(e.get(k)) == str(c.get(k)) for k in ("from", "relation", "to")):
            out[c["id"]] = e
    return out


def _psm():
    """tools/ecosim_param_source_map.py: its commit-addressed `Source` and `resolve_citation` are generic
    for any git checkout of Fortran source; only its parameter resolver is EcoSIM-specific."""
    sys.path.insert(0, str(REPO))
    from tools import ecosim_param_source_map as psm
    return psm


def source_gate(doc: dict, model_path: str) -> tuple[list[str], list[str]]:
    """Resolve every candidate's citations IN THE MODEL SOURCE at the file's `source_commit`.

    Errors: a cited file absent at that commit (or an ambiguous bare basename), lines out of range, a
    named routine that does not enclose the cited lines, or a candidate none of whose citations names
    its routine (`File.F90:N (Routine)`). Warnings: an EcoSIM edge starting at a parameter whose cited
    lines (+-2) mention none of that parameter's Fortran variables, aliases or one-hop derived names.
    """
    psm = _psm()
    errs: list[str] = []
    warns: list[str] = []
    sources, reads_by, expect_cache = {}, {}, {}
    for i, c in enumerate(doc.get("candidates") or []):
        where = f"candidate {c.get('id', f'#{i + 1}')}"
        commit = str(c.get("source_commit") or doc["source_commit"])   # a promoted entry keeps its own
        if commit not in sources:
            try:
                sources[commit] = psm.Source(model_path, commit)
            except SystemExit as exc:
                errs.append(f"{where}: source gate: {exc}")
                continue
        src = sources[commit]
        cites = c["source"] if isinstance(c.get("source"), list) else [c.get("source")]
        expect = None
        frm = str(c.get("from", ""))
        if doc.get("model") == "ecosim" and frm.startswith("parameter:"):
            name = frm.split(":", 1)[1]
            if (commit, name) not in expect_cache:
                if commit not in reads_by:
                    reads_by[commit] = psm.file_reads(src)
                e = psm.resolve_param(src, name, reads_by[commit])
                names = set(e["vars"]) | set(e.get("derived", [])) | {name}
                names |= {x["var"] for x in e["sites"] if x.get("alias_of")}
                expect_cache[(commit, name)] = names
            expect = expect_cache[(commit, name)]
        named, unmentioned, first_at = 0, 0, None
        for x in cites:
            m = SOURCE.match(str(x))
            if not m:
                continue                                    # check() already reports the format
            cit = dict(path=m["path"], a=m["a"], b=m["b"], routine=m["routine"])
            if not m["path"].lower().endswith(FORTRAN):
                if not src.exists(m["path"]):
                    errs.append(f"{where}: {m['path']}: no such file at {commit}")
                continue
            r = psm.resolve_citation(src, cit, expect)
            errs += [f"{where}: {e}" for e in r["errors"]]
            if r["ok"]:
                first_at = first_at or r["routine_at"]
                named += bool(m["routine"])
                unmentioned += bool(r["warnings"])
        fortran = [x for x in cites if SOURCE.match(str(x)) and SOURCE.match(str(x))["path"].lower().endswith(FORTRAN)]
        if fortran and not named:
            errs.append(f"{where}: no citation names its routine; write `File.F90:N (Routine)`"
                        + (f" (the first citation's line is in `{first_at}`; `graph_gaps.py annotate` adds them)"
                           if first_at else ""))
        if expect and fortran and unmentioned == len(fortran):
            warns.append(f"{where}: no cited line mentions {frm}'s Fortran names ({', '.join(sorted(expect)[:5])})")
    return errs, warns


def annotate(path: Path, model_path: str) -> int:
    """Append the enclosing routine, read at the file's `source_commit`, to every Fortran citation that
    names none. A text edit, so the file's comments survive; the routine comes from the source, never
    from the author, so `check` then verifies it against later commits."""
    psm = _psm()
    doc = yaml.safe_load(path.read_text()) or {}
    text, n, sources = path.read_text(), 0, {}
    for c in doc.get("candidates") or []:
        commit = str(c.get("source_commit") or doc["source_commit"])
        src = sources.setdefault(commit, psm.Source(model_path, commit))
        for x in (c["source"] if isinstance(c["source"], list) else [c["source"]]):
            m = SOURCE.match(str(x))
            if not m or m["routine"] or not m["path"].lower().endswith(FORTRAN):
                continue
            r = psm.resolve_citation(src, dict(path=m["path"], a=m["a"], b=m["b"], routine=None))
            if not r["ok"] or r["routine_at"].startswith("<"):
                continue
            new, k = re.subn(rf"(?m)(?<=\s){re.escape(str(x))}(?=[ \t]*$)", f"{x} ({r['routine_at']})", text)
            text, n = new, n + k
    path.write_text(text)
    print(f"{path}: {n} citation(s) given their routine")
    return 0


def check(path: Path, g=None, model_path: str | None = None, warnings: list | None = None,
          models_root: Path | None = None, built: list | None = None) -> tuple[list[str], dict]:
    """-> (errors, parsed document). `g` is the profile's graph, loaded when not given. `built`, when
    given, receives (candidate id, copy id, in_graph date) for each staged candidate the graph holds
    because its promoted copy was built (`promoted_copies`, read from `models_root`, default `models/`)."""
    errs: list[str] = []
    try:
        doc = yaml.safe_load(path.read_text()) or {}
    except (OSError, yaml.YAMLError) as exc:
        return [f"cannot read: {exc}"], {}
    for k in ("schema", "model", "profile", "source_commit", "candidates"):
        if k not in doc:
            errs.append(f"top-level `{k}` missing")
    if errs:
        return errs, doc
    if doc["schema"] != SCHEMA:
        errs.append(f"schema {doc['schema']!r}, expected {SCHEMA}")
    if not isinstance(doc["candidates"], list):
        return errs + ["`candidates` must be a list (an empty list says no gap was found)"], doc
    new_nodes = doc.get("new_nodes") or {}
    for nid in new_nodes:
        if not NODE.match(str(nid)):
            errs.append(f"new_nodes: `{nid}` is not <{'|'.join(TYPES)}>:<name>")
    if g is None:
        try:
            g = _load_graph(doc["profile"])
        except FileNotFoundError as exc:
            return errs + [str(exc)], doc
    seen = set()
    copies = promoted_copies(path, doc, models_root)
    for i, c in enumerate(doc["candidates"]):
        where = f"candidate {c.get('id', f'#{i + 1}')}"
        miss = [k for k in REQUIRED if c.get(k) in (None, "")]
        if miss:
            errs.append(f"{where}: missing {', '.join(miss)}")
            continue
        if c["id"] in seen:
            errs.append(f"{where}: duplicate id")
        seen.add(c["id"])
        for end in ("from", "to"):
            nid = str(c[end])
            if not NODE.match(nid):
                errs.append(f"{where}: {end} `{nid}` is not <{'|'.join(TYPES)}>:<name>")
            elif nid not in g.nodes and nid not in new_nodes:
                errs.append(f"{where}: {end} `{nid}` is neither a node of {doc['profile']} nor in new_nodes")
        shape = (str(c["from"]).split(":", 1)[0], c["relation"], str(c["to"]).split(":", 1)[0])
        if shape not in SHAPES:
            errs.append(f"{where}: shape {shape[0]} -{shape[1]}-> {shape[2]} is not one the graph holds "
                        f"({', '.join(f'{a}-{r}->{b}' for a, r, b in sorted(SHAPES))})")
        cites = c["source"] if isinstance(c["source"], list) else [c["source"]]
        bad = [x for x in cites if not SOURCE.match(str(x))]
        if bad or not cites:
            errs.append(f"{where}: source {bad or cites} is not path/File.ext:N[-M]; an edge needs a source line")
        if c["review"] not in REVIEWS:
            errs.append(f"{where}: review `{c['review']}` not in {REVIEWS}")
        if not c.get("in_graph") and str(c["from"]) in g.nodes and str(c["to"]) in g.nodes \
                and has_edge(g, str(c["from"]), str(c["to"])):
            copy = copies.get(c["id"])
            if copy and copy.get("in_graph"):
                if built is not None:
                    built.append((c["id"], copy.get("id"), str(copy["in_graph"])))
            elif copy:
                errs.append(f"{where}: {c['from']} and {c['to']} are already joined in {doc['profile']}, and its "
                            f"promoted copy {copy.get('id')} is not marked in_graph; if the build added it, run "
                            f"`graph_gaps.py verify models/{doc['model']}/graph_gap_candidates.yaml --mark`")
            else:
                errs.append(f"{where}: {c['from']} and {c['to']} are already joined in {doc['profile']}: not a gap")
    if model_path and not errs:
        e, w = source_gate(doc, model_path)
        errs += e
        if warnings is not None:
            warnings += w
    return errs, doc


def promote(src: Path, dry_run: bool = False, g=None, models_root: Path | None = None,
            model_path: str | None = None) -> int:
    if not model_path:
        print(f"REFUSED: promoting {src} needs the source gate, so the model checkout: pass --model-path "
              f"or set A2MC_MODEL_PATH", file=sys.stderr)
        return 1
    warns: list[str] = []
    errs, doc = check(src, g, model_path=model_path, warnings=warns, models_root=models_root)
    for w in warns:
        print(f"  warn {w}")
    if errs:
        print(f"REFUSED: {src} fails check:\n  " + "\n  ".join(errs), file=sys.stderr)
        return 1
    dst = (models_root or REPO / "models") / doc["model"] / "graph_gap_candidates.yaml"
    if dst.is_file():
        model_doc = yaml.safe_load(dst.read_text()) or {}
        if model_doc.get("profile") != doc["profile"]:
            print(f"REFUSED: {dst} is for profile {model_doc.get('profile')!r}, "
                  f"this file for {doc['profile']!r}", file=sys.stderr)
            return 1
    else:
        model_doc = dict(schema=SCHEMA, model=doc["model"], profile=doc["profile"],
                         source_commit=doc["source_commit"], new_nodes={}, candidates=[])
    have = {(c["from"], c["relation"], c["to"]) for c in model_doc["candidates"]}
    used = {str(c[e]) for c in doc["candidates"] for e in ("from", "to")}
    moved, pending = [], []
    for c in doc["candidates"]:
        if c["review"] == "pending":
            pending.append(c["id"])
        if c["review"] != "accepted":
            continue
        key = (c["from"], c["relation"], c["to"])
        if key in have:
            print(f"  skip {c['id']}: {key[0]} --{key[1]}--> {key[2]} is already in the model file")
            continue
        entry = dict(c, id=f"{doc['model']}-{len(model_doc['candidates']) + 1:03d}",
                     source_commit=doc["source_commit"], promoted_from=promoted_key(src, c["id"]),
                     promoted_at=_dt.date.today().isoformat())
        model_doc["candidates"].append(entry)
        have.add(key)
        moved.append(c["id"])
    for nid, desc in (doc.get("new_nodes") or {}).items():
        if nid in used:
            model_doc.setdefault("new_nodes", {}).setdefault(nid, desc)
    print(f"{len(moved)} accepted candidate(s) to {dst}: {', '.join(moved) or 'none'}")
    if pending:
        print(f"  NOT promoted, still pending review: {', '.join(pending)}")
    if moved and not dry_run:
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(yaml.safe_dump(model_doc, sort_keys=False, allow_unicode=True, width=110))
    return 0


def graph_edges(profile: str, root: Path = REPO, graph: Path | None = None) -> set:
    """{(source, relation, target)} of the profile's graph committed at HEAD, or of the file given."""
    if graph is not None:
        text = Path(graph).read_text()
    else:
        r = subprocess.run(["git", "-C", str(root), "show", f"HEAD:rag/graphs/{profile}.json"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            raise FileNotFoundError(f"rag/graphs/{profile}.json is not committed at HEAD")
        text = r.stdout
    g = json.loads(text)
    return {(e["source"], e.get("relation_type"), e["target"]) for e in g.get("links", g.get("edges", []))}


def verify(path: Path, graph: Path | None = None, root: Path = REPO, mark: bool = False,
           today: str | None = None) -> int:
    try:
        doc = yaml.safe_load(Path(path).read_text()) or {}
        edges = graph_edges(doc["profile"], root, graph)
    except (OSError, KeyError, ValueError, yaml.YAMLError, FileNotFoundError) as exc:
        print(f"NOT CHECKED: {exc}", file=sys.stderr)
        return 2
    state = {"built": [], "unmarked": [], "awaiting": [], "lost": []}
    for c in doc.get("candidates") or []:
        if c.get("review") != "accepted":
            continue
        held = (str(c["from"]), c["relation"], str(c["to"])) in edges
        kind = ("built" if held else "lost") if c.get("in_graph") else ("unmarked" if held else "awaiting")
        state[kind].append(c)
    where = graph or f"the graph of {doc['profile']} committed at HEAD"
    print(f"{path}: against {where}: {len(state['built'])} built, {len(state['unmarked'])} built but "
          f"unmarked, {len(state['awaiting'])} awaiting the build side, {len(state['lost'])} LOST")
    for c in state["lost"]:
        print(f"  LOST {c['id']}: {c['from']} --{c['relation']}--> {c['to']} is marked in_graph "
              f"({c['in_graph']}) but the graph does not hold it")
    for c in state["unmarked"]:
        print(f"  built, not marked: {c['id']}: {c['from']} --{c['relation']}--> {c['to']}")
    if mark and state["unmarked"]:
        for c in state["unmarked"]:
            c["in_graph"] = today or _dt.date.today().isoformat()
        Path(path).write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=110))
        print(f"  marked {len(state['unmarked'])} entr{'y' if len(state['unmarked']) == 1 else 'ies'} in_graph")
    return 1 if state["lost"] else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    mp = dict(default=os.environ.get("A2MC_MODEL_PATH"),
              help="the model's git checkout, for the source gate (default $A2MC_MODEL_PATH)")
    c = sub.add_parser("check")
    c.add_argument("files", nargs="+", type=Path)
    c.add_argument("--model-path", **mp)
    p = sub.add_parser("promote")
    p.add_argument("file", type=Path)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--model-path", **mp)
    n = sub.add_parser("annotate")
    n.add_argument("file", type=Path)
    n.add_argument("--model-path", **mp)
    v = sub.add_parser("verify")
    v.add_argument("file", type=Path)
    v.add_argument("--graph", type=Path, help="a graph file to verify against (default: the committed one)")
    v.add_argument("--mark", action="store_true", help="stamp in_graph on every entry the graph holds")
    a = ap.parse_args(argv)
    if a.cmd == "verify":
        return verify(a.file, a.graph, mark=a.mark)
    if a.cmd == "promote":
        return promote(a.file, a.dry_run, model_path=a.model_path)
    if a.cmd == "annotate":
        if not a.model_path:
            print("annotate needs --model-path or A2MC_MODEL_PATH", file=sys.stderr)
            return 1
        return annotate(a.file, a.model_path)
    rc = 0
    if not a.model_path:
        print("  [note] source gate NOT run: no --model-path and A2MC_MODEL_PATH unset (promote requires it)")
    for f in a.files:
        warns: list[str] = []
        built: list = []
        errs, doc = check(f, model_path=a.model_path, warnings=warns, built=built)
        for w in warns:
            print(f"  warn {f}: {w}")
        n = len(doc.get("candidates") or []) if isinstance(doc, dict) else 0
        if errs:
            rc = 1
            print(f"✘ {f}: {len(errs)} error(s)")
            for e in errs:
                print(f"    {e}")
        else:
            print(f"✔ {f}: {n} candidate(s), schema clean")
        for cid, copy_id, when in built:
            print(f"    {cid}: promoted as {copy_id} and in the graph since {when} "
                  f"(models/{doc['model']}/graph_gap_candidates.yaml)")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
