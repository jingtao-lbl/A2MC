#!/usr/bin/env python
"""Model RAG guard: golden-query content check + count-regression check.

Model-generic (collection/profile-aware): the non-FATES analog of
tools/check_rag_queries.py (which is FATES/HybridRetriever shaped). Reads the
per-profile `collection` from rag/golden_queries.yaml and queries that vector
store directly + reads the graph JSON, so it needs none of the FATES retriever
plumbing and works for ANY registered adapter profile: the EcoSIM, PFLOTRAN and
ATS builders each run it on the index they have just written. Pass `--profile
<name>` or `--model <m>`; with neither, the model is `$A2MC_MODEL` when a site
config is sourced, else ecosim.

Two guards (both proven on the api-31->api-43 migration, dev_logs 20260710s/v):
  1. count-regression — built index vs rag/milestones.json expected_counts
     (a >2% drop in docs/nodes/edges fails; the silent-shrink class).
  2. golden-query content — realistic queries with must_contain / must_not_contain
     assertions; the must_not_contain traps catch another model's priors leaking into
     this model's knowledge base (the reason each model needs its own knowledge layer).

Exit 0 = pass (or graceful skip if the embedding model is unavailable);
exit 1 = a content/count assertion failed. A BUILD passes `--require`, under which a skip (no
golden-query entry, no index, no embedding model) is a failure too: a build has just written the
index, so it must be checkable.

`--queries` reads the golden queries from another file, which is how a test proves the checker
fails: a fixture with a wrong expected answer must exit 1.

`--rag-dir` reads the index, graph and metadata from another directory laid out like `rag/`, which is
how a build checks its staged copy before it replaces the committed one (`tools/kb_build_guards.py`).
The expected counts are always read from `rag/milestones.json`.

EVERY PATCH CARRIES A GOLDEN QUERY. A patch (a model commit the profile was updated to in place,
listed under the milestone's `patches`) adds knowledge the profile's original queries never asked
about, so nothing would notice if a later build lost it. Each patch therefore needs at least one
query tagged `patch: <commit>` (a full hash or a prefix of 7 characters or more) whose required text
is that patch's knowledge. A patch with none is an assertion failure in every run. `--coverage-only`
checks only that rule, without loading an index: for one `--profile`, or with none for every live
adapter profile; `--staged` reads `rag/milestones.json` and `rag/golden_queries.yaml` from the git
index of the repository it runs in (pre-commit check 43). A tag naming no patch of the milestone is
reported, not failed.

Usage: a2mc_env/bin/python tools/check_model_rag_queries.py [--profile <name> | --model <m>]
       [--queries <yaml>] [--rag-dir <dir>] [--require] [--coverage-only [--staged]]   (default profile: the one tools/kb_profile.py resolves for
       --model from the commit in use)

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

def _default_model() -> str:
    """`$A2MC_MODEL` when a sourced site config names an adapter model, else ecosim. FATES, the
    built-in path, has its own checker (tools/check_rag_queries.py), so `fates` is not taken."""
    import os
    model = (os.environ.get("A2MC_MODEL") or "").strip().lower()
    return model if model and model != "fates" else "ecosim"


def _resolved_profile(model: str) -> str:
    """The profile covering the commit in use (tools/kb_profile.py); with no checkout at all, the
    model's single non-legacy milestone. Never a name written here."""
    from tools.kb_profile import NoMatch, resolve_or_default
    try:
        return resolve_or_default(model).profile
    except NoMatch as e:
        raise SystemExit(f"ERROR: {e}\nPass --profile to check a registered profile explicitly.")


def _hash_match(a, b) -> bool:
    a, b = str(a).lower(), str(b).lower()
    return len(a) >= 7 and len(b) >= 7 and (a.startswith(b) or b.startswith(a))


def patch_coverage(milestone: dict, spec: dict | None) -> tuple[list, list]:
    """(patch commits no golden query is tagged with, tags that name no patch of the milestone)."""
    patches = [p["commit"] for p in (milestone.get("patches") or []) if p.get("commit")]
    tags = [(q.get("name", "?"), str(q["patch"])) for q in ((spec or {}).get("queries") or [])
            if q.get("patch")]
    missing = [c for c in patches if not any(_hash_match(c, t) for _, t in tags)]
    stale = [f"{n} -> {t}" for n, t in tags if not any(_hash_match(c, t) for c in patches)]
    return missing, stale


def _coverage_main(args) -> int:
    import subprocess
    if args.staged:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        if top.returncode != 0:
            print("NOT CHECKED: not inside a git repository")
            return 2

        def read(rel):
            r = subprocess.run(["git", "-C", top.stdout.strip(), "show", f":{rel}"],
                               capture_output=True, text=True)
            return r.stdout if r.returncode == 0 else None
        mtext, qtext = read("rag/milestones.json"), read("rag/golden_queries.yaml")
    else:
        mtext = (REPO / "rag/milestones.json").read_text()
        qtext = args.queries.read_text() if args.queries.is_file() else None
    if mtext is None or qtext is None:
        print("NOT CHECKED: rag/milestones.json or rag/golden_queries.yaml is not readable")
        return 2
    milestones = json.loads(mtext)["milestones"]
    queries = (yaml.safe_load(qtext) or {}).get("profiles") or {}
    profiles = [args.profile] if args.profile else sorted(
        k for k, v in milestones.items() if v.get("adapter") and not v.get("legacy"))
    rc = 0
    for prof in profiles:
        if prof not in milestones:
            print(f"NOT CHECKED: profile {prof!r} is not in rag/milestones.json")
            return 2
        missing, stale = patch_coverage(milestones[prof], queries.get(prof))
        n = len(milestones[prof].get("patches") or [])
        print(f"  patch coverage, {prof}: {n - len(missing)} of {n} patch(es) carry a golden query")
        for c in missing:
            print(f"  MISSING: patch {c[:8]} has no golden query tagged `patch: {c[:8]}` in "
                  f"rag/golden_queries.yaml (profile {prof})")
            rc = 1
        for t in stale:
            print(f"  note: query {t} names no patch of {prof}")
    return rc


def _failed(profile: str, errors: list[str]) -> int:
    print(f"\n✘ RAG guard FAILED for profile {profile!r}:", file=sys.stderr)
    for e in errors:
        print(f"    - {e}", file=sys.stderr)
    return 1


def _skip(msg: str, require: bool = False) -> int:
    if require:
        print(f"✘ RAG guard could not check: {msg} (--require: a build must be checkable)",
              file=sys.stderr)
        return 1
    print(f"  [skip] {msg}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Model RAG golden-query + count guard (profile-aware).")
    ap.add_argument("--profile", default=None,
                    help="RAG profile to check (default: the profile tools/kb_profile.py resolves for "
                         "--model); must have a golden_queries.yaml entry with a `collection`")
    ap.add_argument("--model", default=_default_model(),
                    help="model whose profile to resolve when --profile is not given (default: "
                         "$A2MC_MODEL when it names an adapter model, else ecosim)")
    ap.add_argument("--queries", type=Path, default=REPO / "rag/golden_queries.yaml",
                    help="golden-query file (default rag/golden_queries.yaml)")
    ap.add_argument("--rag-dir", type=Path, default=REPO / "rag",
                    help="the directory holding chroma_db/, graphs/ and metadata/ (default rag/)")
    ap.add_argument("--require", action="store_true",
                    help="a skip is a failure (a build passes this: it has just written the index)")
    ap.add_argument("--coverage-only", action="store_true",
                    help="check only that every milestone patch carries a tagged golden query")
    ap.add_argument("--staged", action="store_true",
                    help="with --coverage-only: read the two registries from the git index")
    _args = ap.parse_args()
    if _args.coverage_only:
        return _coverage_main(_args)
    rag_dir = _args.rag_dir if _args.rag_dir.is_absolute() else Path.cwd() / _args.rag_dir
    PROFILE = _args.profile or _resolved_profile(_args.model)

    cfg = yaml.safe_load(_args.queries.read_text()) or {}
    spec = (cfg.get("profiles") or {}).get(PROFILE)
    if not spec:
        if _args.require:
            return _skip(f"profile '{PROFILE}' not in {_args.queries.name}", True)
        print(f"  [warn] profile '{PROFILE}' not in {_args.queries.name} — nothing to test")
        return 0
    collection = spec.get("collection", "ecosim_knowledge")

    errors: list[str] = []
    n_checks = 0

    # --- 1. count-regression guard ---
    ms = json.loads((REPO / "rag/milestones.json").read_text())["milestones"][PROFILE]
    missing, stale = patch_coverage(ms, spec)
    n_checks += len(ms.get("patches") or [])
    for c in missing:
        errors.append(f"patch {c[:8]} has no golden query tagged `patch: {c[:8]}`: what it added "
                      f"to the knowledge base is not held by any check")
    expected = ms.get("expected_counts") or {}
    meta_path = rag_dir / "metadata" / f"{PROFILE}.json"
    if expected and meta_path.exists() and any(v is not None for v in expected.values()):
        stats = json.loads(meta_path.read_text()).get("stats", {})
        built = {                       # a vector-only build records null graph counts: read as 0
            "documents": stats.get("chunk_count") or 0,
            "nodes": stats.get("graph_nodes") or 0,
            "edges": stats.get("graph_edges") or 0,
        }
        for k in ("documents", "nodes", "edges"):
            n_checks += 1
            if expected.get(k) and built[k] < expected[k] * 0.98:
                drop = 100.0 * (expected[k] - built[k]) / expected[k]
                errors.append(f"count-regression: {k} built {built[k]} < expected "
                              f"{expected[k]} ({drop:.1f}% drop)")
        print(f"  count check: built {built} vs expected {expected}")

    # --- 2. golden-query content check ---
    persist = rag_dir / "chroma_db" / PROFILE
    # A failure already found stands when the index cannot be read: a skip must not discard it.
    if not persist.exists():
        if errors:
            print(f"  [skip] no built index at {persist}; the failures found before it stand")
            return _failed(PROFILE, errors)
        return _skip(f"no built index at {persist} — run the model's builder "
                     f"(scripts/build_<model>_rag.py) first",
                     _args.require)
    try:
        from rag.vector_store import FATESVectorStore
        vs = FATESVectorStore(persist_dir=str(persist), collection_name=collection)
    except Exception as e:
        if errors:
            print(f"  [skip] could not load the vector store ({e}); the failures found before it stand")
            return _failed(PROFILE, errors)
        return _skip(f"could not load vector store / embedding model ({e})", _args.require)

    for q in spec.get("queries") or []:
        name = q.get("name", q.get("query", "?"))
        try:
            results = vs.query(q["query"], n_results=6)
            ctx = " ".join(r["content"] for r in results).lower()
            # must_not_contain polices SOURCE-GROUNDED wiki content only. Curated
            # chunks intentionally contrast EcoSIM with FATES/CLM ("NOT Farquhar"),
            # so a forbidden term there is correct commentary, not a leak.
            ctx_wiki = " ".join(r["content"] for r in results
                                if r.get("type") == "codebase-wiki").lower()
        except Exception as e:
            errors.append(f"query '{name}': retrieval failed ({e})")
            continue
        for sub in q.get("must_contain") or []:
            n_checks += 1
            if sub.lower() not in ctx:
                errors.append(f"query '{name}': MISSING required text {sub!r}")
        for sub in q.get("must_not_contain") or []:
            n_checks += 1
            if sub.lower() in ctx_wiki:
                errors.append(f"query '{name}': found FORBIDDEN text {sub!r} in "
                              f"source wiki (another model's prior leaked into this knowledge base)")
        any_list = q.get("must_contain_any") or []
        if any_list:
            n_checks += 1
            if not any(s.lower() in ctx for s in any_list):
                errors.append(f"query '{name}': none of {any_list} present in context")

    # --- 3. graph presence (plant axis exists) ---
    gpath = rag_dir / "graphs" / f"{PROFILE}.json"
    if gpath.exists():
        g = json.loads(gpath.read_text())
        n_param = sum(1 for n in g.get("nodes", []) if n.get("node_type") == "Parameter")
        n_out = sum(1 for n in g.get("nodes", []) if n.get("node_type") == "Output")
        n_checks += 1
        # Sparsity floors are PROFILE-DECLARED, not hardcoded. The former literals (20 params,
        # 50 outputs) were EcoSIM-scaled -- its output CDL carries 516 variables -- and a model
        # indexed from a smaller surface fails a floor it was never measured against.
        #
        # NOTE (corrected 2026-08-01): an earlier version of this comment justified the ATS floor
        # by claiming 9 observations "IS its complete target surface". That was WRONG. 9 is what
        # one deck REQUESTS in its `observations` block; the same deck defines ~39 State fields
        # (37 evaluators + 2 PK primaries), and across four decks the count is 0/0/7/9. The floor
        # value stands only because the ATS RAG is currently BUILT from the requested surface --
        # if that is widened to the available surface, re-derive it. See dev log 20260801j.
        # Defaults preserve EcoSIM behaviour.
        min_param = int(spec.get("min_param_nodes", 20))
        min_out = int(spec.get("min_output_nodes", 50))
        if n_param < min_param or n_out < min_out:
            errors.append(f"graph too sparse: {n_param} params (min {min_param}), "
                          f"{n_out} outputs (min {min_out})")
        print(f"  graph: {n_param} parameter nodes, {n_out} output nodes "
              f"(floors {min_param}/{min_out})")

    print(f"\n  profile '{PROFILE}': ran {n_checks} assertions, {len(errors)} failed")
    if errors:
        return _failed(PROFILE, errors)
    print(f"✔ RAG guard [{PROFILE}]: content + counts correct")
    return 0


if __name__ == "__main__":
    sys.exit(main())
