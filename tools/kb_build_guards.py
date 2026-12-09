#!/usr/bin/env python
"""The guards an adapter knowledge-base build runs on itself, and the stage it builds in.

visibility: public
Author: Jing Tao with Claude on Perlmutter

A knowledge-base build writes an index, a graph and a metadata file that every later query trusts,
and until checker-wiring WAVE 4 nothing checked them at the moment they were written: each guard
below existed and was run only when someone remembered. `scripts/build_ecosim_rag.py` and
`scripts/build_pflotran_rag.py` call these functions; the FATES build is not wired here (it is
shared FATES code this branch does not rewrite).

  before_build(seed_checker, profile)
      the model's seed-citation checker on the curated seed the build is about to embed. A broken
      citation stops the build before anything is written. When the checker cannot run (no clone
      holds the profile's commit, or the PFLOTRAN case bundle is absent), it says NOT CHECKED and the
      build goes on, because a missing input is not a broken seed.
  stage(profile)
      a fresh `tmp/kb_staging/<profile>/`, laid out like `rag/` (`chroma_db/<profile>/`,
      `graphs/<profile>.json`, `metadata/<profile>.json`) and holding a copy of the committed ones.
      The build writes ONLY here, so whatever it does, the committed knowledge base is untouched
      until every guard has passed.
  after_build(profile, index_checkers, stage_dir)
      every index checker against the STAGE: `tools/check_rag_coverage.py --require` (every
      knowledge source, chunk type and canary page is present), `tools/check_model_rag_queries.py
      --require` (the golden queries and the count regression; model-generic despite its name), and
      `tools/check_kb_preserved.py` (nothing the committed knowledge base holds is lost, unless
      retired). A coverage or query failure stops the build with exit 4, a loss with exit 6 (a seed
      failure before the build exits 5). The stage is left in place for inspection. Call it BEFORE
      the build rewrites its expected counts in rag/milestones.json, so the count check compares
      this build with the previous one and not with itself.
  record_history(profile, stage_dir, reason)
      appends to the staged as-built record (`metadata/<profile>.json`) one `build_history` entry:
      when, at which knowledge-base commit, how the index was updated, the build's one-line reason,
      and what it ADDED, changed and retired against the committed knowledge base, read from HEAD as
      `tools/check_kb_preserved.py` reads it. The committed record's history is carried forward, so
      the file keeps every build's additions. Called after `after_build`, before `promote`.
  promote(profile, stage_dir, parts)
      replace the committed parts this build PRODUCED (`chroma_db`, `graphs`, `metadata`) with the
      staged ones, then remove the stage. A part the build did not produce is left as committed,
      byte for byte: a guard that only reads the staged index still rewrites its database file
      (ChromaDB rewrites `chroma.sqlite3` on a read), so promoting it would change the bytes of an
      index nobody rebuilt. Called only after `after_build` returns.

Each guard runs as its own command with this interpreter, exactly as a person would run it, so the
build's verdict is the tool's verdict.

THE BUILD SCRIPT NAMES ITS CHECKERS, and this module only knows how to call each one. That keeps the
wiring readable where `tools/check_skill_registry.py` (class GATES) reads it: a `build` gate is a
`scripts/build_*` script that names the tool's file, so a skill can declare the gate and the
consistency check can confirm it.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
STAGING = REPO / "tmp" / "kb_staging"

# The seed-citation checker per model, and what its exit codes mean. The two checkers predate this
# module and keep their documented codes, which differ: EcoSIM exits 1 on a broken citation and 2
# when it cannot run; PFLOTRAN exits 2 on an unresolved citation and 1 on a usage or path problem.
SEED_CHECKERS = {
    "tools/check_ecosim_seed_citations.py": {"args": ["--skip-warnings"], "fail": {1}, "not_run": {2}},
    "tools/check_pflotran_seed_citations.py": {"args": ["--require-citations"], "fail": {2},
                                               "not_run": {1}},
    "tools/check_ats_seed_citations.py": {"args": [], "fail": {1}, "not_run": {2}},
    "tools/check_dvmdostem_seed_citations.py": {"args": [], "fail": {1}, "not_run": {2}},
    "tools/check_ecosys_seed_citations.py": {"args": [], "fail": {1}, "not_run": {2}},
}
# What each index checker is told, and the exit a failure maps to. `{stage}` is the stage directory;
# every checker also runs with $A2MC_RAG_DIR set to it, which is how the coverage checker finds it.
INDEX_CHECKERS = {
    "tools/check_rag_coverage.py": {"args": ["--require"], "exit": 4},
    "tools/check_model_rag_queries.py": {"args": ["--require", "--rag-dir", "{stage}"], "exit": 4},
    "tools/check_kb_preserved.py": {"args": ["--candidate", "{stage}"], "exit": 6},
}

EXIT_SEED = 5
EXIT_INDEX = 4
EXIT_LOST = 6


def _run(cmd: list[str], env: dict | None = None) -> int:
    print(f"\n  guard: {' '.join(cmd)}", flush=True)
    return subprocess.run([sys.executable, *cmd], cwd=REPO, env=env).returncode


PARTS = ("chroma_db", "graphs", "metadata")


def _parts(rag: Path, profile: str) -> dict[str, Path]:
    """The three files or directories that make up one profile under a `rag/`-shaped directory."""
    return {"chroma_db": rag / "chroma_db" / profile, "graphs": rag / "graphs" / f"{profile}.json",
            "metadata": rag / "metadata" / f"{profile}.json"}


def _safe_profile(profile: str) -> str:
    # the name becomes a directory this module deletes, so it must be one plain path component
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", profile or ""):
        raise ValueError(f"not a profile name: {profile!r}")
    return profile


def stage(profile: str, rag: Path = REPO / "rag", staging: Path = STAGING) -> Path:
    d = staging / _safe_profile(profile)
    if d.exists():
        shutil.rmtree(d)
    for sub in ("chroma_db", "graphs", "metadata"):
        (d / sub).mkdir(parents=True)
    for src, dst in zip(_parts(rag, profile).values(), _parts(d, profile).values()):
        if src.is_dir():
            shutil.copytree(src, dst)
        elif src.is_file():
            shutil.copy2(src, dst)
    print(f"  staging the build in {d} (the committed knowledge base is not written until it passes)")
    return d


HISTORY_ITEMS = 50          # items listed per kind in one history entry; the counts are always whole


def record_history(profile: str, stage_dir: Path, reason: str | None = None, root: Path = REPO) -> dict:
    import json
    sys.path.insert(0, str(REPO / "tools"))
    import check_kb_preserved as K
    meta_path = _parts(stage_dir, _safe_profile(profile))["metadata"]
    meta = json.loads(meta_path.read_text())
    head = K.snapshot_from_git(root, profile, "HEAD")
    shown = K._git(root, "show", f"HEAD:rag/metadata/{profile}.json")
    history = list((json.loads(shown).get("build_history") or []) if shown else [])
    entry = {"built_at": meta.get("built_at"), "kb_commit": meta.get("kb_commit"),
             "index": (meta.get("index_update") or {}).get("mode"), "reason": reason}
    patch = [p for p in (K.milestones(root).get(profile, {}).get("patches") or [])
             if p.get("commit") == meta.get("kb_commit")]
    if patch:
        entry["patch_summary"] = patch[0].get("summary")
    if head[0] is None and head[2] is None:
        entry["initial_build"] = True
    else:
        rep, _ = K.check(root, profile, head, K.snapshot_from_dir(stage_dir, profile))
        for state in ("added", "changed", "retired"):
            entry[state] = {k: len(v) for k, v in rep[state].items()}
        entry["added_items"] = {k: v[:HISTORY_ITEMS] for k, v in rep["added"].items() if v}
    history.append(entry)
    meta["build_history"] = history
    meta_path.write_text(json.dumps(meta, indent=2) + "\n")
    print(f"  build history: entry {len(history)} recorded in {meta_path.name}"
          + (f" (added {entry['added']})" if "added" in entry else " (initial build)"))
    return entry


def release_vector_store() -> None:
    """Drop chromadb's cached clients, so the staged database is closed before a guard opens it and
    before it is copied into rag/. The caller deletes its own reference to the store first."""
    try:
        import gc
        from chromadb.api.shared_system_client import SharedSystemClient
        SharedSystemClient.clear_system_cache()
        gc.collect()
    except Exception as e:                       # an older chromadb: nothing cached to drop
        print(f"  note: could not release the vector store's client ({e})")


def promote(profile: str, stage_dir: Path, parts, rag: Path = REPO / "rag") -> None:
    unknown = set(parts) - set(PARTS)
    if unknown:
        raise ValueError(f"not a part of a profile: {sorted(unknown)}")
    staged, committed = _parts(stage_dir, _safe_profile(profile)), _parts(rag, profile)
    for part in parts:
        src, dst = staged[part], committed[part]
        if not src.exists():
            continue                  # named but not written: the committed one stays
        dst.parent.mkdir(parents=True, exist_ok=True)
        new = dst.with_name(dst.name + ".promoting")
        if src.is_dir():
            old = dst.with_name(dst.name + ".replaced")
            for x in (new, old):
                if x.exists():
                    shutil.rmtree(x)
            shutil.copytree(src, new)
            if dst.exists():
                dst.rename(old)
            new.rename(dst)
            if old.exists():
                shutil.rmtree(old)
        else:
            shutil.copy2(src, new)
            os.replace(new, dst)
    shutil.rmtree(stage_dir)
    print(f"  promoted the staged build into {rag}")


def before_build(seed_checker: str, profile: str) -> None:
    spec = SEED_CHECKERS[seed_checker]          # a checker this module cannot call is a coding error
    rc = _run([seed_checker, *spec["args"], "--profile", profile])
    if rc in spec["fail"]:
        print(f"ERROR: the seed has citations that do not resolve (above, {seed_checker}). Nothing "
              f"was built; fix the seed, then rebuild.", file=sys.stderr)
        sys.exit(EXIT_SEED)
    if rc in spec["not_run"]:
        print(f"  guard: the seed was NOT CHECKED (above); building without that check")
    elif rc != 0:
        print(f"ERROR: {seed_checker} exited {rc}; nothing was built.", file=sys.stderr)
        sys.exit(EXIT_SEED)


def after_build(profile: str, index_checkers, stage_dir: Path) -> None:
    env = dict(os.environ, A2MC_RAG_DIR=str(stage_dir))
    for tool in index_checkers:
        spec = INDEX_CHECKERS[tool]
        args = [a.replace("{stage}", str(stage_dir)) for a in spec["args"]]
        rc = _run([tool, *args, "--profile", profile], env=env)
        if rc != 0:
            print(f"ERROR: {tool} failed for {profile} (above). Nothing in rag/ was changed: the "
                  f"build is left in {stage_dir} for inspection, and the expected counts were NOT "
                  f"updated. Fix the inputs and rebuild.", file=sys.stderr)
            sys.exit(spec["exit"])
