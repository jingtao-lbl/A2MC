"""Nothing a committed adapter knowledge base holds may be lost by a later build.

visibility: public

WHAT IS UNDER TEST (plan memory/dev_logs_adapterkit/20261028e_*, phase P1):

  compare           a node, an edge (source, relation, target) or a chunk source present at HEAD
                    and absent from the candidate is LOST; a retired one is not; an addition and a
                    changed attribute or text are reported, never errors
  retirements       an entry without a reason, a date and an approver is an error, not an excuse
  chunks            read read-only from a real Chroma database, grouped by source and type, so a
                    changed text is "changed" and a missing source is "lost"
  --candidate       a staged-build directory laid out like rag/, against HEAD
  --staged          the git index against HEAD in a scratch repository, deletions included; FATES
                    and legacy profiles are skipped
  pre-commit check 42, cut from the hook and run in a scratch repository

Every rule has a case that must FAIL beside the one that passes (feedback_a_check_that_cannot_fail).

Run:  ~/a2mc_env/bin/python -m pytest tests/test_kb_preserved.py -p no:cacheprovider --basetemp=tmp/pytest_kb_preserved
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
TOOL = REPO / "tools" / "check_kb_preserved.py"
sys.path.insert(0, str(REPO / "tools"))

import check_kb_preserved as K  # noqa: E402

PY = sys.executable
PROFILE = "toy-0000000"
KB_DIR = "docs/toy-knowledge-base"
MILESTONES = {"milestones": {
    PROFILE: {"adapter": "toy", "knowledge_base_dir": KB_DIR, "collection_name": "toy_knowledge"},
    "api-43-1": {"collection_name": "fates_knowledge"},
}}


def graph(nodes, edges):
    return {"directed": True, "multigraph": False, "graph": {},
            "nodes": [{"id": n, "node_type": n.split(":")[0]} for n in nodes],
            "links": [{"source": s, "target": t, "relation_type": r, "weight": 1.0} for s, r, t in edges]}


BASE = graph(["parameter:A", "parameter:B", "output:Y"],
             [("parameter:A", "affects", "output:Y"), ("parameter:B", "affects", "output:Y")])


def snap(g, chunks=None):
    nodes, edges = K.graph_from_text(json.dumps(g))
    return nodes, edges, chunks


def drop(g, node):
    return graph([n["id"] for n in g["nodes"] if n["id"] != node],
                 [(e["source"], e["relation_type"], e["target"]) for e in g["links"]
                  if node not in (e["source"], e["target"])])


def retired(*entries):
    return {"schema": 1, "retired": [dict(profile=PROFILE, reason="removed from the source", date="2026-10-28",
                                          approved_by="PI", **e) for e in entries]}


# ------------------------------------------------------------------------------ compare

def test_a_dropped_node_and_its_edges_are_lost():
    rep = K.compare(snap(BASE), snap(drop(BASE, "parameter:B")), (set(), set(), set()))
    assert rep["lost"]["nodes"] == ["parameter:B"]
    assert rep["lost"]["edges"] == [["parameter:B", "affects", "output:Y"]]
    assert rep["n_lost"] == 2


def test_the_same_node_and_edge_retired_are_not_lost():
    rep = K.compare(snap(BASE), snap(drop(BASE, "parameter:B")),
                    ({"parameter:B"}, {("parameter:B", "affects", "output:Y")}, set()))
    assert rep["n_lost"] == 0
    assert rep["retired"]["nodes"] == ["parameter:B"]


def test_an_edge_retired_without_a_relation_covers_any_relation():
    rep = K.compare(snap(BASE), snap(drop(BASE, "parameter:B")),
                    ({"parameter:B"}, {("parameter:B", None, "output:Y")}, set()))
    assert rep["n_lost"] == 0


def test_an_addition_is_reported_and_passes():
    g = graph(["parameter:A", "parameter:B", "output:Y", "parameter:C"],
              [("parameter:A", "affects", "output:Y"), ("parameter:B", "affects", "output:Y"),
               ("parameter:C", "affects", "output:Y")])
    rep = K.compare(snap(BASE), snap(g), (set(), set(), set()))
    assert rep["n_lost"] == 0
    assert rep["added"]["nodes"] == ["parameter:C"]
    assert rep["added"]["edges"] == [["parameter:C", "affects", "output:Y"]]


def test_a_changed_relation_is_the_old_edge_lost():
    g = json.loads(json.dumps(BASE))
    g["links"][0]["relation_type"] = "controls"
    rep = K.compare(snap(BASE), snap(g), (set(), set(), set()))
    assert rep["lost"]["edges"] == [["parameter:A", "affects", "output:Y"]]
    assert rep["added"]["edges"] == [["parameter:A", "controls", "output:Y"]]


def test_a_changed_attribute_is_reported_not_lost():
    g = json.loads(json.dumps(BASE))
    g["nodes"][0]["description"] = "new text"
    g["links"][0]["weight"] = 0.5
    rep = K.compare(snap(BASE), snap(g), (set(), set(), set()))
    assert rep["n_lost"] == 0
    assert rep["changed"]["nodes"] == ["parameter:A"]
    assert rep["changed"]["edges"] == [["parameter:A", "affects", "output:Y"]]


def test_a_part_absent_from_either_side_is_not_compared():
    rep = K.compare(snap(BASE, {("p.md", "wiki"): {"h": 1}}), snap(BASE), (set(), set(), set()))
    assert rep["compared"] == {"graph": True, "chunks": False} and rep["n_lost"] == 0


# ------------------------------------------------------------------------------ retirements

def _kb_repo(tmp_path, retire=None):
    root = tmp_path / "kb"
    (root / "rag").mkdir(parents=True)
    (root / "rag" / "milestones.json").write_text(json.dumps(MILESTONES))
    if retire is not None:
        (root / KB_DIR).mkdir(parents=True)
        (root / KB_DIR / "retired.yaml").write_text(yaml.safe_dump(retire))
    return root


def test_a_complete_retirement_is_read(tmp_path):
    root = _kb_repo(tmp_path, retired({"node": "parameter:B"}, {"edge": {"source": "parameter:B", "target": "output:Y"}},
                                      {"chunk_source": {"source": "param:B", "type": "parameter-definition"}}))
    rn, re_, rc, errors = K.retirements(root, MILESTONES["milestones"][PROFILE], PROFILE)
    assert (rn, re_, rc, errors) == ({"parameter:B"}, {("parameter:B", None, "output:Y")},
                                     {("param:B", "parameter-definition")}, [])


@pytest.mark.parametrize("field", ["reason", "date", "approved_by"])
def test_a_retirement_missing_its_why_when_or_who_is_an_error(tmp_path, field):
    doc = retired({"node": "parameter:B"})
    del doc["retired"][0][field]
    root = _kb_repo(tmp_path, doc)
    rn, _, _, errors = K.retirements(root, MILESTONES["milestones"][PROFILE], PROFILE)
    assert rn == set() and len(errors) == 1 and field in errors[0]


def test_another_profiles_retirement_does_not_apply(tmp_path):
    doc = retired({"node": "parameter:B"})
    doc["retired"][0]["profile"] = "toy-1111111"
    root = _kb_repo(tmp_path, doc)
    assert K.retirements(root, MILESTONES["milestones"][PROFILE], PROFILE) == (set(), set(), set(), [])


# ------------------------------------------------------------------------------ chunks from a real index

def _index(persist: Path, chunks):
    import chromadb
    persist.mkdir(parents=True)
    col = chromadb.PersistentClient(path=str(persist)).create_collection("toy_knowledge")
    col.add(ids=[f"c{i}" for i in range(len(chunks))], embeddings=[[0.0, 1.0]] * len(chunks),
            documents=[t for _, _, t in chunks], metadatas=[{"source": s, "type": ty} for s, ty, _ in chunks])


CHUNKS = [("page.md", "codebase-wiki", "first"), ("page.md", "codebase-wiki", "second"),
          ("param:B", "parameter-definition", "B is a parameter")]


def test_chunks_group_by_source_so_a_changed_text_is_changed_and_a_missing_source_is_lost(tmp_path):
    _index(tmp_path / "a", CHUNKS)
    _index(tmp_path / "b", [CHUNKS[0], ("page.md", "codebase-wiki", "second, re-anchored")])
    old, new = (K.chunks_from_sqlite(tmp_path / x / "chroma.sqlite3") for x in "ab")
    assert sorted(old) == [("page.md", "codebase-wiki"), ("param:B", "parameter-definition")]
    rep = K.compare((None, None, old), (None, None, new), (set(), set(), set()))
    assert rep["changed"]["chunk_sources"] == [["page.md", "codebase-wiki"]]
    assert rep["lost"]["chunk_sources"] == [["param:B", "parameter-definition"]]
    rep = K.compare((None, None, old), (None, None, new), (set(), set(), {("param:B", "parameter-definition")}))
    assert rep["n_lost"] == 0


# ------------------------------------------------------------------------------ the command line, in a scratch repository

@pytest.fixture
def scratch(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    for args in (["init", "-q"], ["config", "user.email", "t@example.org"], ["config", "user.name", "t"]):
        subprocess.run(["git", *args], cwd=r, check=True)
    _write(r, "rag/milestones.json", json.dumps(MILESTONES))
    _write(r, f"rag/graphs/{PROFILE}.json", json.dumps(BASE))
    _write(r, "rag/graphs/api-43-1.json", json.dumps(BASE))
    subprocess.run(["git", "add", "-A"], cwd=r, check=True)
    subprocess.run(["git", "commit", "-qm", "base"], cwd=r, check=True)
    return r


def _write(repo, rel, text):
    p = repo / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def _stage(repo, rel, text):
    _write(repo, rel, text)
    subprocess.run(["git", "add", rel], cwd=repo, check=True)


def cli(args, cwd):
    return subprocess.run([PY, str(TOOL), *args], cwd=cwd, capture_output=True, text=True)


def test_staged_a_lost_node_fails_and_its_retirement_passes(scratch):
    _stage(scratch, f"rag/graphs/{PROFILE}.json", json.dumps(drop(BASE, "parameter:B")))
    r = cli(["--staged"], scratch)
    assert r.returncode == 1 and "LOST node: parameter:B" in r.stdout, r.stdout
    _stage(scratch, f"{KB_DIR}/retired.yaml", yaml.safe_dump(retired({"node": "parameter:B"},
                                                                     {"edge": {"source": "parameter:B", "target": "output:Y"}})))
    r = cli(["--staged"], scratch)
    assert r.returncode == 0 and "retired: 1 nodes, 1 edges" in r.stdout, r.stdout


def test_staged_an_addition_passes(scratch):
    g = json.loads(json.dumps(BASE))
    g["nodes"].append({"id": "parameter:C", "node_type": "parameter"})
    _stage(scratch, f"rag/graphs/{PROFILE}.json", json.dumps(g))
    r = cli(["--staged"], scratch)
    assert r.returncode == 0 and "added: 1 nodes" in r.stdout, r.stdout


def test_staged_a_deleted_graph_loses_everything(scratch):
    subprocess.run(["git", "rm", "-q", f"rag/graphs/{PROFILE}.json"], cwd=scratch, check=True)
    r = cli(["--staged"], scratch)
    assert r.returncode == 1 and "lost: 3 nodes, 2 edges" in r.stdout, r.stdout


def test_staged_a_fates_profile_is_outside_the_scope(scratch):
    _stage(scratch, "rag/graphs/api-43-1.json", json.dumps(drop(BASE, "parameter:B")))
    r = cli(["--staged"], scratch)
    assert r.returncode == 0 and "outside this check's scope" in r.stdout, r.stdout


def test_staged_the_reference_is_head_not_the_disk(scratch):
    # the working copy is overwritten by a lossy build and staged: HEAD still holds the reference
    _stage(scratch, f"rag/graphs/{PROFILE}.json", json.dumps(drop(BASE, "parameter:A")))
    r = cli(["--staged"], scratch)
    assert r.returncode == 1 and "LOST node: parameter:A" in r.stdout, r.stdout


def test_candidate_directory_against_head_and_no_scratch_left(scratch, tmp_path):
    _index(scratch / "rag" / "chroma_db" / PROFILE, CHUNKS)
    subprocess.run(["git", "add", "-A"], cwd=scratch, check=True)
    subprocess.run(["git", "commit", "-qm", "index"], cwd=scratch, check=True)
    cand = tmp_path / "stage"
    _write(cand, f"graphs/{PROFILE}.json", json.dumps(BASE))
    _index(cand / "chroma_db" / PROFILE, CHUNKS[:2])
    r = cli(["--profile", PROFILE, "--candidate", str(cand)], scratch)
    assert r.returncode == 1 and "LOST chunk source: ['param:B', 'parameter-definition']" in r.stdout, r.stdout
    assert list((scratch / "tmp" / "kb_preserved").iterdir()) == []
    _index(cand / "chroma_db2" / PROFILE, CHUNKS)
    (cand / "chroma_db").rename(cand / "old")
    (cand / "chroma_db2").rename(cand / "chroma_db")
    r = cli(["--profile", PROFILE, "--candidate", str(cand), "--json"], scratch)
    assert r.returncode == 0 and json.loads(r.stdout)[PROFILE]["n_lost"] == 0, r.stdout


def test_could_not_run_exits_2(scratch, tmp_path):
    r = cli(["--profile", PROFILE, "--candidate", str(tmp_path / "empty")], scratch)
    assert r.returncode == 2 and r.stdout.startswith("NOT CHECKED"), r.stdout
    r = cli(["--profile", PROFILE], scratch)
    assert r.returncode == 2


# ------------------------------------------------------------------------------ pre-commit check 42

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


def test_check_42_refuses_a_loss_and_passes_an_addition(scratch):
    _stage(scratch, f"rag/graphs/{PROFILE}.json", json.dumps(drop(BASE, "parameter:B")))
    r = _run_block(42, scratch)
    assert r.returncode == 1 and "__END__" not in r.stdout and "LOST node: parameter:B" in r.stderr, r.stderr
    g = json.loads(json.dumps(BASE))
    g["nodes"].append({"id": "parameter:C", "node_type": "parameter"})
    _stage(scratch, f"rag/graphs/{PROFILE}.json", json.dumps(g))
    r = _run_block(42, scratch)
    assert "__END__" in r.stdout and r.stderr == "", r.stderr


def test_check_42_fires_on_a_staged_deletion(scratch):
    subprocess.run(["git", "rm", "-q", f"rag/graphs/{PROFILE}.json"], cwd=scratch, check=True)
    r = _run_block(42, scratch)
    assert r.returncode == 1 and "__END__" not in r.stdout, r.stderr


def test_check_42_is_silent_when_no_knowledge_base_file_is_staged(scratch):
    _stage(scratch, "README.md", "x")
    r = _run_block(42, scratch)
    assert "__END__" in r.stdout and r.stderr == "", r.stderr
