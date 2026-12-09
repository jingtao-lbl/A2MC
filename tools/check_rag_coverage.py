#!/usr/bin/env python3
"""RAG coverage self-test (docs/33 §3c, meta-validation Phase 1). Catches the "a kb_source or a
key wiki file was silently dropped from the index" bug class — the 2026-07-05/06 bug where the ELM
wiki was entirely absent from the index (the retriever returned FATES-only answers with no error).

visibility: public

Metadata-only: reads the profile's Chroma collection and checks, against
`rag/canary_queries.yaml`, that each expected `kb_source` and chunk `type` is present above a floor
and that a few canary wiki-source files appear. No embedding model needed.

THE COLLECTION comes from the profile's own milestone (`collection_name` in `rag/milestones.json`),
never from a default: a FATES default opened on an adapter index fails before it checks anything.

A LEGACY profile (the milestone's `legacy: true`, frozen and never rebuilt) reports its problems as
`[legacy]` lines and exits 0; a live profile's problems exit 1.

Degrades gracefully (exit 0 with a note) if chromadb / pyyaml / the index / a canary entry are
unavailable, so it never blocks an environment that cannot run it. A BUILD passes `--require`, under
which each of those is a failure: a build has just written the index, so a missing piece is a defect.

Reading the index rewrites the tracked `chroma.sqlite3` (churn) — that file is `--skip-worktree` per
clone, so this is safe.

Usage:
    python3 tools/check_rag_coverage.py [--profile api-43-1] [--canary rag/canary_queries.yaml] [--require]
"""
import json
import os
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def _skip(msg, require=False):
    if require:
        print(f"✘ check_rag_coverage: {msg} (--require: a build must be checkable)")
        return 1
    print(f"  [skip] check_rag_coverage: {msg}")
    return 0


def _milestones():
    try:
        return json.loads((REPO / "rag" / "milestones.json").read_text())["milestones"]
    except (OSError, ValueError, KeyError):
        return {}


def resolve_profile(arg, cfg):
    if arg:
        return arg
    env = os.environ.get("A2MC_RAG_ACTIVE", "")
    if env:
        return env
    # default: first configured profile that has a chroma dir on disk
    rag_dir = Path(os.environ.get("A2MC_RAG_DIR", REPO / "rag"))
    for name in cfg.get("profiles", {}):
        if (rag_dir / "chroma_db" / name).is_dir():
            return name
    return None


def main(argv):
    profile_arg = None
    canary_path = REPO / "rag" / "canary_queries.yaml"
    require = False
    it = iter(argv)
    for a in it:
        if a == "--profile":
            profile_arg = next(it, None)
        elif a == "--canary":
            canary_path = Path(next(it, canary_path))
        elif a == "--require":
            require = True
    try:
        import yaml
    except ImportError:
        return _skip("pyyaml not available", require)
    try:
        import chromadb
    except ImportError:
        return _skip("chromadb not available", require)
    if not canary_path.is_file():
        return _skip(f"no canary config at {canary_path}", require)

    cfg = yaml.safe_load(canary_path.read_text()) or {}
    profile = resolve_profile(profile_arg, cfg)
    if not profile:
        return _skip("no active profile (set A2MC_RAG_ACTIVE or pass --profile) and no index on disk",
                     require)
    rag_dir = Path(os.environ.get("A2MC_RAG_DIR", REPO / "rag"))
    persist = rag_dir / "chroma_db" / profile
    if not persist.is_dir():
        return _skip(f"no chroma index for profile '{profile}' at {persist}", require)

    ms = _milestones().get(profile)
    if ms is None:
        print(f"✘ check_rag_coverage: profile '{profile}' is not registered in rag/milestones.json")
        return 1
    collection = ms.get("collection_name")
    if not collection:
        print(f"✘ check_rag_coverage: milestone '{profile}' names no collection_name")
        return 1
    legacy = bool(ms.get("legacy"))

    try:
        client = chromadb.PersistentClient(path=str(persist))
        col = client.get_collection(collection)
        total = col.count()
        metas = col.get(include=["metadatas"], limit=total)["metadatas"] if total else []
    except Exception as e:  # noqa: BLE001 — a load failure IS a coverage failure signal
        print(f"✘ check_rag_coverage: could not open collection '{collection}' for '{profile}': {e}")
        return 1

    ks = Counter(m.get("kb_source", "?") for m in metas)
    types = Counter(m.get("type", "?") for m in metas)
    sources = {str(m.get("source", "")) for m in metas}

    spec = cfg.get("profiles", {}).get(profile)
    errors = []
    if spec is None:
        if require:
            print(f"✘ check_rag_coverage: profile '{profile}' has no entry in {canary_path.name} "
                  f"(--require: a build must be checked against its canaries)")
            return 1
        print(f"  [warn] profile '{profile}' not in canary config — basic check only")
        if total <= 0:
            errors.append(f"index '{profile}' is EMPTY")
        elif len([k for k in ks if k != "?"]) < 1:
            errors.append(f"index '{profile}' has no kb_source-tagged chunks")
    else:
        if total < spec.get("min_total", 0):
            errors.append(f"total chunks {total} < floor {spec['min_total']} — index looks truncated")
        for kb, floor in (spec.get("kb_sources") or {}).items():
            if ks.get(kb, 0) < floor:
                errors.append(
                    f"kb_source '{kb}' has {ks.get(kb, 0)} chunks (floor {floor}) — a whole "
                    f"knowledge base may be missing from the index (the ELM-wiki-absent bug class)")
        for ty, floor in (spec.get("chunk_types") or {}).items():
            if types.get(ty, 0) < floor:
                errors.append(
                    f"chunk type '{ty}' has {types.get(ty, 0)} chunks (floor {floor}) — a whole "
                    f"layer of the index (wiki, definitions or curated) may be missing")
        for want in spec.get("must_contain_sources") or []:
            if not any(want in s for s in sources):
                errors.append(f"canary source '{want}' not found in the index — it was dropped")

    print(f"  profile '{profile}' ({collection}{', legacy' if legacy else ''}): total={total}, "
          f"kb_sources={dict(ks)}, types={dict(types)}")
    if errors:
        if legacy:
            print(f"\n  [legacy] {len(errors)} coverage problem(s) in a frozen profile, reported only:")
            for e in errors:
                print(f"  [legacy] - {e}")
            return 0
        print(f"\n✘ {len(errors)} coverage problem(s):")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"✔ RAG coverage: profile '{profile}' — kb_sources, chunk types + canary sources present")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
