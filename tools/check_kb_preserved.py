#!/usr/bin/env python
"""Nothing a committed knowledge base holds may be lost by a later build.

visibility: public
Author: Jing Tao with Claude on Perlmutter

WHY. An adapter knowledge base evolves with the model: it is built at the commit a case starts from,
then patched in place as calibration fixes the model, and the gaps found along the way are added to
its curated seed. A builder never adds to what it built before: it regenerates the graph, and with a
full re-embed the index, from its inputs alone. So whatever the inputs no longer carry vanishes
silently, and the other checks cannot see it: they test that a knowledge base looks roughly complete
(a count tolerance, coverage floors, golden queries) rather than that it still holds what it held.
The committed knowledge base is the record of what was learned, so it is the reference. The loss
that showed this, and the design: memory/dev_logs_adapterkit/20261028h_Nothing_A_Committed_Knowledge_Base_Holds_May_Be_Lost.md

WHAT IT COMPARES, a candidate against the committed knowledge base of one profile:

  graph nodes    by node ID                       missing = ERROR, attributes changed = reported
  graph edges    by source, relation and target   missing = ERROR, attributes changed = reported
  index chunks   grouped by (source, type), each  missing group = ERROR, text changed = reported
                 group a multiset of text hashes

Chunks are grouped by source, not compared by chunk ID, because a wiki chunk's ID is its position on
its page (`rag/loader.py`: `<page>::chunk_<i>`), so one inserted paragraph renumbers the later chunks
of that page. A graph holds one edge per source and target, so an edge whose relation changed is the
old edge lost and a new one added: the claim it made is gone. Additions are always allowed and reported. A REMOVAL is allowed only when the model's
knowledge-base directory lists it in `retired.yaml`, with a reason, a date and who approved it:

  schema: 1
  retired:
    - profile: ecosim-cb243228
      node: parameter:XYZ                     # or  edge: {source: ..., target: ..., relation: ...}
      reason: removed from the model source at 0123abcd; no longer read
      date: YYYY-MM-DD                        # or  chunk_source: {source: ..., type: ...}
      approved_by: PI

An entry without all three of reason, date and approved_by is an error, since it would excuse a loss
without recording why. An edge entry without `relation` retires that source and target whatever the
relation.

THE REFERENCE IS GIT, NOT THE DISK. The committed knowledge base is read from HEAD (`git show`), and
in `--staged` mode the candidate is read from the git index, so a build that wrote over the files on
disk cannot hide its own loss. Chunk text and metadata are read directly from the index database,
read-only; nothing here opens a vector store for writing. Blobs extracted from git go under the
repository's `tmp/` and are removed afterwards.

MODES
  --profile P --candidate DIR   DIR laid out like `rag/` (`graphs/P.json`, `chroma_db/P/`), which is
                                how a staged build writes it; compared with HEAD
  --staged                      every live adapter profile whose graph or index database is staged,
                                the git index compared with HEAD (pre-commit check 42); a profile new
                                at this commit has nothing to lose. FATES and the frozen legacy
                                profiles are outside this check's scope and are skipped
  --json                        print the report as JSON (what a builder records as a build's
                                additions)

Exit 0 nothing lost; 1 something lost, or a malformed retirement; 2 could not run.

Run:  python tools/check_kb_preserved.py --profile ecosim-cb243228 --candidate tmp/kb_staging/ecosim-cb243228
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
from collections import Counter
from pathlib import Path

import yaml


class CannotRun(Exception):
    """An input is missing or unreadable: the comparison could not be made."""


def _git(root: Path, *args: str, binary: bool = False):
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    if r.returncode != 0:
        return None
    return r.stdout if binary else r.stdout.decode("utf-8", errors="replace")


def repo_root() -> Path:
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if top.returncode != 0 or not top.stdout.strip():
        raise CannotRun("not inside a git repository")
    return Path(top.stdout.strip())


def milestones(root: Path) -> dict:
    p = root / "rag" / "milestones.json"
    try:
        return json.loads(p.read_text())["milestones"]
    except (OSError, ValueError, KeyError) as e:
        raise CannotRun(f"cannot read {p}: {e}")


def graph_from_text(text: str):
    """(nodes, edges) from a node-link graph file: {id: attrs}, {(source, relation, target): attrs}."""
    g = json.loads(text)
    nodes = {n["id"]: {k: v for k, v in n.items() if k != "id"} for n in g.get("nodes", [])}
    links = g.get("links", g.get("edges", []))
    edges = {(e["source"], e.get("relation_type", ""), e["target"]):
             {k: v for k, v in e.items() if k not in ("source", "target", "relation_type")} for e in links}
    return nodes, edges


def chunks_from_sqlite(path: Path) -> dict:
    """{(source, type): Counter of text hashes} read from a Chroma database, read-only."""
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        rows = con.execute(
            "SELECT e.id, m.key, m.string_value FROM embeddings e JOIN embedding_metadata m "
            "ON m.id = e.id WHERE m.key IN ('chroma:document', 'source', 'type')").fetchall()
        con.close()
    except sqlite3.Error as e:
        raise CannotRun(f"cannot read the index database {path}: {e}")
    per: dict = {}
    for rid, key, val in rows:
        per.setdefault(rid, {})[key] = val or ""
    groups: dict = {}
    for d in per.values():
        k = (d.get("source", ""), d.get("type", ""))
        h = hashlib.sha256(d.get("chroma:document", "").encode()).hexdigest()
        groups.setdefault(k, Counter())[h] += 1
    return groups


def _blob(root: Path, spec: str) -> bytes | None:
    """`git show <spec>` as bytes; spec is `HEAD:path` or `:path` (the index)."""
    return _git(root, "show", spec, binary=True)


def snapshot_from_git(root: Path, profile: str, rev: str, want_chunks: bool = True):
    """(nodes, edges, chunks) of a profile at `rev` ("HEAD", or "" for the git index); None parts
    where the profile has no such file at that revision."""
    prefix = f"{rev}:" if rev else ":"
    gtext = _blob(root, f"{prefix}rag/graphs/{profile}.json")
    nodes = edges = None
    if gtext is not None:
        nodes, edges = graph_from_text(gtext.decode("utf-8", errors="replace"))
    chunks = None
    if want_chunks:
        db = _blob(root, f"{prefix}rag/chroma_db/{profile}/chroma.sqlite3")
        if db is not None:
            scratch = root / "tmp" / "kb_preserved"
            scratch.mkdir(parents=True, exist_ok=True)
            f = scratch / f"{profile}.{rev or 'index'}.{os.getpid()}.sqlite3"
            try:
                f.write_bytes(db)
                chunks = chunks_from_sqlite(f)
            finally:
                f.unlink(missing_ok=True)
    return nodes, edges, chunks


def snapshot_from_dir(cand: Path, profile: str):
    """(nodes, edges, chunks) of a candidate laid out like `rag/`; None for a part it lacks."""
    nodes = edges = chunks = None
    g = cand / "graphs" / f"{profile}.json"
    if g.is_file():
        nodes, edges = graph_from_text(g.read_text())
    db = cand / "chroma_db" / profile / "chroma.sqlite3"
    if db.is_file():
        chunks = chunks_from_sqlite(db)
    if nodes is None and chunks is None:
        raise CannotRun(f"{cand} holds neither graphs/{profile}.json nor chroma_db/{profile}/chroma.sqlite3")
    return nodes, edges, chunks


def retirements(root: Path, ms: dict, profile: str):
    """(nodes, edges, chunk groups, errors) retired for this profile."""
    kb = ms.get("knowledge_base_dir")
    rn, re_, rc, errors = set(), set(), set(), []
    if not kb:
        return rn, re_, rc, errors
    p = root / kb / "retired.yaml"
    if not p.is_file():
        return rn, re_, rc, errors
    try:
        doc = yaml.safe_load(p.read_text()) or {}
    except yaml.YAMLError as e:
        return rn, re_, rc, [f"{p}: not valid YAML ({e})"]
    for i, ent in enumerate(doc.get("retired") or []):
        if not isinstance(ent, dict) or ent.get("profile") != profile:
            continue
        missing = [k for k in ("reason", "date", "approved_by") if not str(ent.get(k) or "").strip()]
        if missing:
            errors.append(f"{p} entry {i}: no {', '.join(missing)}; a retirement must say why, when and who approved it")
            continue
        if ent.get("node"):
            rn.add(ent["node"])
        elif isinstance(ent.get("edge"), dict):
            e = ent["edge"]
            re_.add((e.get("source"), e.get("relation"), e.get("target")))
        elif isinstance(ent.get("chunk_source"), dict):
            rc.add((ent["chunk_source"].get("source"), ent["chunk_source"].get("type", "")))
        else:
            errors.append(f"{p} entry {i}: names no node, edge or chunk_source")
    return rn, re_, rc, errors


def compare(committed, candidate, retired) -> dict:
    """The report: what was lost (and whether retired), changed and added."""
    (cn, ce, cc), (nn, ne, nc) = committed, candidate
    rn, re_, rc = retired
    rep = {"lost": {"nodes": [], "edges": [], "chunk_sources": []},
           "retired": {"nodes": [], "edges": [], "chunk_sources": []},
           "changed": {"nodes": [], "edges": [], "chunk_sources": []},
           "added": {"nodes": [], "edges": [], "chunk_sources": []},
           "compared": {"graph": cn is not None and nn is not None,
                        "chunks": cc is not None and nc is not None}}
    if rep["compared"]["graph"]:
        for nid in sorted(set(cn) - set(nn)):
            rep["retired" if nid in rn else "lost"]["nodes"].append(nid)
        rep["changed"]["nodes"] = sorted(n for n in set(cn) & set(nn) if cn[n] != nn[n])
        rep["added"]["nodes"] = sorted(set(nn) - set(cn))
        for e in sorted(set(ce) - set(ne)):
            gone = e in re_ or (e[0], None, e[2]) in re_
            rep["retired" if gone else "lost"]["edges"].append(list(e))
        rep["changed"]["edges"] = [list(e) for e in sorted(set(ce) & set(ne)) if ce[e] != ne[e]]
        rep["added"]["edges"] = [list(e) for e in sorted(set(ne) - set(ce))]
    if rep["compared"]["chunks"]:
        for g in sorted(set(cc) - set(nc)):
            rep["retired" if g in rc else "lost"]["chunk_sources"].append(list(g))
        rep["changed"]["chunk_sources"] = [list(g) for g in sorted(set(cc) & set(nc)) if cc[g] != nc[g]]
        rep["added"]["chunk_sources"] = [list(g) for g in sorted(set(nc) - set(cc))]
    rep["n_lost"] = sum(len(v) for v in rep["lost"].values())
    return rep


def check(root: Path, profile: str, committed, candidate) -> tuple[dict, list]:
    reg = milestones(root)
    if profile not in reg:
        raise CannotRun(f"profile {profile!r} is not in rag/milestones.json")
    rn, re_, rc, errors = retirements(root, reg[profile], profile)
    return compare(committed, candidate, (rn, re_, rc)), errors


def _print(profile: str, rep: dict, errors: list, verbose: bool) -> None:
    c = rep["compared"]
    parts = [p for p in ("graph", "chunks") if c[p]]
    count = lambda k: ", ".join(f"{len(rep[k][x])} {x.replace('_', ' ')}" for x in ("nodes", "edges", "chunk_sources"))
    print(f"knowledge base preserved? profile {profile} (compared: {', '.join(parts) or 'nothing'})")
    skipped = [p for p in ("graph", "chunks") if not c[p]]
    if skipped:
        print(f"  NOT compared: {', '.join(skipped)} (absent from the candidate, or not part of this commit)")
    print(f"  lost: {count('lost')}   retired: {count('retired')}")
    print(f"  changed: {count('changed')}   added: {count('added')}")
    for kind in ("nodes", "edges", "chunk_sources"):
        items = rep["lost"][kind]
        for it in items[:50]:
            print(f"  LOST {kind[:-1].replace('_', ' ')}: {it}")
        if len(items) > 50:
            print(f"  ... and {len(items) - 50} more lost {kind.replace('_', ' ')}")
    for e in errors:
        print(f"  ERROR {e}")
    if verbose:
        for state in ("retired", "changed", "added"):
            for kind in ("nodes", "edges", "chunk_sources"):
                for it in rep[state][kind]:
                    print(f"  {state} {kind[:-1].replace('_', ' ')}: {it}")


def _staged_profiles(root: Path) -> list[str]:
    out = _git(root, "diff", "--cached", "--name-only", "--diff-filter=ACMRD") or ""
    profs = set()
    for p in out.splitlines():
        parts = p.split("/")
        if p.startswith("rag/graphs/") and p.endswith(".json") and len(parts) == 3:
            profs.add(parts[2][:-5])
        elif p.startswith("rag/chroma_db/") and p.endswith("/chroma.sqlite3") and len(parts) == 4:
            profs.add(parts[2])
    return sorted(profs)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", help="the profile to check (with --candidate)")
    ap.add_argument("--candidate", type=Path, help="a candidate laid out like rag/ (a staged build)")
    ap.add_argument("--staged", action="store_true", help="check what the git index stages against HEAD")
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    ap.add_argument("-v", "--verbose", action="store_true", help="also list retired, changed and added items")
    a = ap.parse_args(argv)
    try:
        root = repo_root()
        results = []
        if a.staged:
            staged = set((_git(root, "diff", "--cached", "--name-only") or "").splitlines())
            reg = milestones(root)
            for prof in _staged_profiles(root):
                ms = reg.get(prof, {})
                if prof in reg and (not ms.get("adapter") or ms.get("legacy")):
                    print(f"knowledge base preserved? profile {prof}: a FATES or frozen legacy profile, outside this check's scope")
                    continue
                head = snapshot_from_git(root, prof, "HEAD")
                if head[0] is None and head[2] is None:
                    print(f"knowledge base preserved? profile {prof}: new at this commit, nothing to lose")
                    continue
                idx = snapshot_from_git(root, prof, "")
                # compare only what this commit carries: an unstaged part is not being changed.
                # A staged part the index no longer holds was deleted, so it holds nothing.
                cand = [None, None, None]
                if f"rag/graphs/{prof}.json" in staged:
                    cand[0], cand[1] = (idx[0], idx[1]) if idx[0] is not None else ({}, {})
                if f"rag/chroma_db/{prof}/chroma.sqlite3" in staged:
                    cand[2] = idx[2] if idx[2] is not None else {}
                results.append((prof, *check(root, prof, head, tuple(cand))))
        else:
            if not (a.profile and a.candidate):
                raise CannotRun("pass --profile and --candidate, or --staged")
            head = snapshot_from_git(root, a.profile, "HEAD")
            if head[0] is None and head[2] is None:
                print(f"knowledge base preserved? profile {a.profile}: nothing committed yet, nothing to lose")
                return 0
            results.append((a.profile, *check(root, a.profile, head, snapshot_from_dir(a.candidate, a.profile))))
    except CannotRun as e:
        print(f"NOT CHECKED: {e}")
        return 2
    if a.json:
        print(json.dumps({p: {**rep, "errors": err} for p, rep, err in results}, indent=1))
    else:
        for prof, rep, err in results:
            _print(prof, rep, err, a.verbose)
    return 1 if any(rep["n_lost"] or err for _, rep, err in results) else 0


if __name__ == "__main__":
    sys.exit(main())
