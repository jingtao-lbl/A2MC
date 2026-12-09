"""What each knowledge-base patch added is recorded by the build and held by a golden query.

visibility: public

WHAT IS UNDER TEST (plan memory/dev_logs_adapterkit/20261028e_*, phase P4, decision K5):

  patch_coverage    a milestone patch with no golden query tagged `patch: <commit>` (a full hash or
                    a prefix of 7 characters or more) is missing; a tag naming no patch is stale
  --coverage-only   checks only that rule; --staged reads both registries from the git index of the
                    repository it runs in (pre-commit check 43)
  a full run        reports a missing patch query as a failure, and a failure found before an
                    unreadable index is no longer discarded as a skip
  record_history    the build appends what it added, changed and retired against HEAD to the staged
                    as-built record, carrying the committed history forward; an initial build says so
  the builders      record the history after the guards pass and before promotion
  the registry      every patch the committed milestones carry has a tagged query
  pre-commit check 43, cut from the hook and run in a scratch repository

Every rule has a case that must FAIL beside the one that passes (feedback_a_check_that_cannot_fail).

Run:  ~/a2mc_env/bin/python -m pytest tests/test_kb_patch_history.py -p no:cacheprovider --basetemp=tmp/pytest_kb_patch_history
"""
from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
HOOK = REPO / ".githooks" / "pre-commit"
TOOL = REPO / "tools" / "check_model_rag_queries.py"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

import check_model_rag_queries as Q  # noqa: E402
import kb_build_guards as G  # noqa: E402

PY = sys.executable
PROFILE = "toy-0000000"
P1, P2 = "1111111aaaaaaaa", "2222222bbbbbbbb"


def milestones(patches=(P1, P2)):
    return {"milestones": {
        PROFILE: {"adapter": "toy", "knowledge_base_dir": "docs/toy-knowledge-base",
                  "collection_name": "toy_knowledge",
                  "patches": [{"commit": c, "summary": f"patch {c[:7]}"} for c in patches]},
        "api-43-1": {"collection_name": "fates_knowledge"}}}


def queries(*tags):
    return {"profiles": {PROFILE: {"collection": "toy_knowledge", "queries": [
        {"name": f"q{i}", "query": "x", "must_contain": ["y"], **({"patch": t} if t else {})}
        for i, t in enumerate(tags)]}}}


# ------------------------------------------------------------------------------ patch_coverage

def test_a_patch_with_no_tagged_query_is_missing():
    missing, stale = Q.patch_coverage(milestones()["milestones"][PROFILE], queries(P1[:8])["profiles"][PROFILE])
    assert missing == [P2] and stale == []


def test_a_full_hash_or_a_prefix_of_seven_covers_a_patch():
    spec = queries(P1, P2[:7])["profiles"][PROFILE]
    assert Q.patch_coverage(milestones()["milestones"][PROFILE], spec) == ([], [])


def test_a_prefix_shorter_than_seven_covers_nothing():
    spec = queries(P1[:8], P2[:6])["profiles"][PROFILE]
    assert Q.patch_coverage(milestones()["milestones"][PROFILE], spec)[0] == [P2]


def test_a_tag_naming_no_patch_is_stale_not_missing():
    spec = queries(P1[:8], P2[:8], "9999999")["profiles"][PROFILE]
    missing, stale = Q.patch_coverage(milestones()["milestones"][PROFILE], spec)
    assert missing == [] and stale == ["q2 -> 9999999"]


def test_a_profile_with_no_patches_needs_no_query():
    assert Q.patch_coverage(milestones(())["milestones"][PROFILE], None) == ([], [])


def test_every_patch_the_committed_milestones_carry_has_a_tagged_query():
    r = subprocess.run([PY, str(TOOL), "--coverage-only"], cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 0 and "MISSING" not in r.stdout, r.stdout


# ------------------------------------------------------------------------------ the command line

@pytest.fixture
def scratch(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    for args in (["init", "-q"], ["config", "user.email", "t@example.org"], ["config", "user.name", "t"]):
        subprocess.run(["git", *args], cwd=r, check=True)
    return r


def _stage(repo, rel, text):
    p = repo / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    subprocess.run(["git", "add", rel], cwd=repo, check=True)


def test_coverage_only_staged_reads_the_index_not_the_disk(scratch):
    _stage(scratch, "rag/milestones.json", json.dumps(milestones()))
    _stage(scratch, "rag/golden_queries.yaml", yaml.safe_dump(queries(P1[:8])))
    r = subprocess.run([PY, str(TOOL), "--coverage-only", "--staged"], cwd=scratch, capture_output=True, text=True)
    assert r.returncode == 1 and f"patch {P2[:8]} has no golden query" in r.stdout, r.stdout
    # the disk now covers both patches, but nothing is staged: the verdict must not change
    (scratch / "rag" / "golden_queries.yaml").write_text(yaml.safe_dump(queries(P1[:8], P2[:8])))
    r = subprocess.run([PY, str(TOOL), "--coverage-only", "--staged"], cwd=scratch, capture_output=True, text=True)
    assert r.returncode == 1, r.stdout
    subprocess.run(["git", "add", "rag/golden_queries.yaml"], cwd=scratch, check=True)
    r = subprocess.run([PY, str(TOOL), "--coverage-only", "--staged"], cwd=scratch, capture_output=True, text=True)
    assert r.returncode == 0 and "2 of 2 patch(es)" in r.stdout, r.stdout


def test_coverage_only_staged_without_the_registries_could_not_run(scratch):
    r = subprocess.run([PY, str(TOOL), "--coverage-only", "--staged"], cwd=scratch, capture_output=True, text=True)
    assert r.returncode == 2 and r.stdout.startswith("NOT CHECKED"), r.stdout


def test_a_full_run_fails_a_missing_patch_query_even_with_no_index(tmp_path):
    """A failure found before the index is opened stands; it used to be discarded as a skip."""
    import json as _json
    ms = _json.loads((REPO / "rag/milestones.json").read_text())["milestones"]
    prof = next((k for k, v in ms.items() if v.get("adapter") and not v.get("legacy") and v.get("patches")), None)
    if not prof:
        pytest.skip("no live adapter profile carries patches")
    spec = {"profiles": {prof: {"collection": ms[prof]["collection_name"], "queries": [
        {"name": "untagged", "query": "x", "must_contain": ["y"]}]}}}
    qf = tmp_path / "q.yaml"
    qf.write_text(yaml.safe_dump(spec))
    r = subprocess.run([PY, str(TOOL), "--profile", prof, "--queries", str(qf), "--rag-dir", str(tmp_path / "empty")],
                       cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 1 and "has no golden query tagged" in r.stderr, r.stdout + r.stderr
    tagged = {"profiles": {prof: {"collection": ms[prof]["collection_name"], "queries": [
        {"name": f"t{i}", "query": "x", "must_contain": ["y"], "patch": p["commit"][:8]}
        for i, p in enumerate(ms[prof]["patches"])]}}}
    qf.write_text(yaml.safe_dump(tagged))
    r = subprocess.run([PY, str(TOOL), "--profile", prof, "--queries", str(qf), "--rag-dir", str(tmp_path / "empty")],
                       cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 0 and "[skip]" in r.stdout, r.stdout + r.stderr


# ------------------------------------------------------------------------------ record_history

def graph(nodes):
    return {"directed": True, "multigraph": False, "graph": {},
            "nodes": [{"id": n} for n in nodes], "links": []}


def _committed(scratch, history):
    _stage(scratch, "rag/milestones.json", json.dumps(milestones()))
    _stage(scratch, f"rag/graphs/{PROFILE}.json", json.dumps(graph(["parameter:A"])))
    _stage(scratch, f"rag/metadata/{PROFILE}.json", json.dumps({"build_history": history}))
    subprocess.run(["git", "commit", "-qm", "base"], cwd=scratch, check=True)


def _staged_build(tmp_path, nodes, kb_commit):
    d = tmp_path / "stage"
    (d / "graphs").mkdir(parents=True)
    (d / "metadata").mkdir()
    (d / "graphs" / f"{PROFILE}.json").write_text(json.dumps(graph(nodes)))
    (d / "metadata" / f"{PROFILE}.json").write_text(json.dumps(
        {"built_at": "2026-10-28T00:00:00", "kb_commit": kb_commit, "index_update": {"mode": "proportional"}}))
    return d


def test_the_history_records_what_the_build_added_and_keeps_the_committed_entries(scratch, tmp_path):
    _committed(scratch, [{"built_at": "earlier", "initial_build": True}])
    d = _staged_build(tmp_path, ["parameter:A", "parameter:B"], P2)
    entry = G.record_history(PROFILE, d, "seed edit: parameter B", root=scratch)
    meta = json.loads((d / "metadata" / f"{PROFILE}.json").read_text())
    assert [e.get("built_at") for e in meta["build_history"]] == ["earlier", "2026-10-28T00:00:00"]
    assert entry["added"] == {"nodes": 1, "edges": 0, "chunk_sources": 0}
    assert entry["added_items"] == {"nodes": ["parameter:B"]}
    assert entry["reason"] == "seed edit: parameter B" and entry["index"] == "proportional"
    assert entry["patch_summary"] == f"patch {P2[:7]}"


def test_a_build_that_adds_nothing_records_zero(scratch, tmp_path):
    _committed(scratch, [])
    entry = G.record_history(PROFILE, _staged_build(tmp_path, ["parameter:A"], "0" * 40), root=scratch)
    assert entry["added"] == {"nodes": 0, "edges": 0, "chunk_sources": 0} and "patch_summary" not in entry


def test_an_initial_build_says_so(scratch, tmp_path):
    _stage(scratch, "rag/milestones.json", json.dumps(milestones()))
    subprocess.run(["git", "commit", "-qm", "registry"], cwd=scratch, check=True)
    entry = G.record_history(PROFILE, _staged_build(tmp_path, ["parameter:A"], P1), root=scratch)
    assert entry.get("initial_build") is True and "added" not in entry


@pytest.mark.parametrize("script", ["scripts/build_ecosim_rag.py", "scripts/build_pflotran_rag.py"])
def test_each_build_records_its_history_after_the_guards_and_before_promotion(script):
    body = (REPO / script).read_text()
    body = body[body.index("def main("):]
    assert body.index("after_build(") < body.index("record_history(PROFILE, stage_dir, args.reason)") \
        < body.index("promote(")


# ------------------------------------------------------------------------------ pre-commit check 43

def _block(number):
    lines = HOOK.read_text().splitlines()
    heads = [(i, int(m.group(1))) for i, l in enumerate(lines) for m in [re.match(r"^# \((\d+)\)", l)]
             if m and not (i and lines[i - 1].startswith("#") and lines[i - 1].strip() != "#")]
    start = [i for i, n in heads if n == number]
    assert len(start) == 1, f"the hook has {len(start)} headers for check ({number})"
    nxt = [i for i, _ in heads if i > start[0]]
    end = nxt[0] if nxt else next(i for i in range(start[0], len(lines)) if lines[i] == "exit 0")
    return "\n".join(lines[start[0]:end])


def _run_block(number, cwd):
    prelude = "\n".join([
        "set -euo pipefail",
        f"ROOT={shlex.quote(str(REPO))}",
        f"pick_py() {{ echo {shlex.quote(PY)}; }}",
        'run_tool() { local py="$1" tool="$2"; shift 2; "$py" "$tool" "$@"; }',
    ])
    return subprocess.run(["bash", "-c", prelude + "\n" + _block(number) + "\necho __END__"],
                          cwd=cwd, env=dict(os.environ), capture_output=True, text=True)


def test_check_43_refuses_a_patch_with_no_query_and_passes_when_tagged(scratch):
    _stage(scratch, "rag/milestones.json", json.dumps(milestones()))
    _stage(scratch, "rag/golden_queries.yaml", yaml.safe_dump(queries(P1[:8])))
    r = _run_block(43, scratch)
    assert r.returncode == 1 and "__END__" not in r.stdout and P2[:8] in r.stderr, r.stderr
    _stage(scratch, "rag/golden_queries.yaml", yaml.safe_dump(queries(P1[:8], P2[:8])))
    r = _run_block(43, scratch)
    assert "__END__" in r.stdout and r.stderr == "", r.stderr


def test_check_43_is_silent_when_neither_registry_is_staged(scratch):
    _stage(scratch, "README.md", "x")
    r = _run_block(43, scratch)
    assert "__END__" in r.stdout and r.stderr == "", r.stderr
