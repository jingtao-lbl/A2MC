"""The knowledge-base guards an adapter build runs on itself, and the seed checks at commit.

visibility: public

WHAT IS UNDER TEST (checker-wiring WAVE 4, memory/dev_logs_adapterkit/20261028b_*):

  check_rag_coverage    reads the collection the profile's MILESTONE names (a FATES default opened on
                        an adapter index failed before checking anything), checks chunk-type floors,
                        reports a legacy profile without failing, and under --require a skip fails
  check_model_rag_queries   --queries makes a failing control possible; --require turns a skip into
                        a failure
  find_checkout         the clone is the one that HOLDS the profile's commit, whatever
                        $A2MC_MODEL_PATH names
  the EcoSIM seed checker    resolves a citation in ANY string field; "could not run" exits 2, not 1
  the PFLOTRAN seed checker  reads source through git at the commit, finds the case bundle itself, and
                        no longer crashes on a relative --yaml
  kb_build_guards       maps each checker's exit codes to stop-or-continue, and both builds call it
                        before the index is written and before the expected counts are rewritten
  staged builds         a build writes into tmp/kb_staging/<profile>/, every guard (the loss check
                        included) runs against the stage, and rag/ is replaced only on a pass: a
                        failed guard leaves the committed files byte-identical
  pre-commit checks 40 and 41, cut from the hook and run in a scratch repository

Every rule has a case that must FAIL beside the one that passes (feedback_a_check_that_cannot_fail).
Cases that need a model clone or the PFLOTRAN case bundle skip only when this machine has none.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_kb_build_guards.py -p no:cacheprovider --basetemp=tmp/pytest_kb_guards
"""
from __future__ import annotations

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
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

from tools.kb_profile import config_checkouts, find_checkout, registry  # noqa: E402
import kb_build_guards as G  # noqa: E402
import check_ecosim_seed_citations as E  # noqa: E402
import check_pflotran_seed_citations as P  # noqa: E402

PY = sys.executable
ECOSIM_LIVE = [k for k, v in registry().items() if v.get("adapter") == "ecosim" and not v.get("legacy")][0]
PFLOTRAN_LIVE = [k for k, v in registry().items() if v.get("adapter") == "pflotran" and not v.get("legacy")][0]
ECOSIM_CLONE = find_checkout(registry()[ECOSIM_LIVE])[0]
PFLOTRAN_CLONE = find_checkout(registry()[PFLOTRAN_LIVE])[0]
PFLOTRAN_CASE = P.find_case_dir(PFLOTRAN_LIVE)[0]
needs_ecosim = pytest.mark.skipif(not ECOSIM_CLONE, reason="no clone on this machine holds the EcoSIM commit")
needs_pflotran = pytest.mark.skipif(not (PFLOTRAN_CLONE and PFLOTRAN_CASE),
                                    reason="no PFLOTRAN clone or case bundle on this machine")


def run(args, cwd=REPO, env=None):
    e = dict(os.environ, **(env or {}))
    e.pop("A2MC_MODEL_PATH", None)
    return subprocess.run([PY, *args], cwd=cwd, env=e, capture_output=True, text=True)


# ------------------------------------------------------------------------------ check_rag_coverage

def _index(rag_dir: Path, profile: str, collection: str, chunks):
    import chromadb
    persist = rag_dir / "chroma_db" / profile
    persist.mkdir(parents=True)
    col = chromadb.PersistentClient(path=str(persist)).create_collection(collection)
    col.add(ids=[str(i) for i in range(len(chunks))], embeddings=[[0.0, 1.0]] * len(chunks),
            documents=["x"] * len(chunks),
            metadatas=[{"kb_source": k, "type": t, "source": s} for k, t, s in chunks])


WHOLE = [("pflotran", "codebase-wiki", "geochemistry/mineral_kinetics.md"),
         ("pflotran", "codebase-wiki", "index.md"),
         ("", "curated-mechanism", "curated:mechanism:M")]
CANARY = {"profiles": {
    PFLOTRAN_LIVE: {"min_total": 3, "kb_sources": {"pflotran": 2},
                    "chunk_types": {"codebase-wiki": 2, "curated-mechanism": 1},
                    "must_contain_sources": ["geochemistry/mineral_kinetics.md"]},
    "api-31-0": {"min_total": 1, "kb_sources": {"fates": 1}}}}


def coverage(tmp_path, *extra, canary=CANARY):
    c = tmp_path / "canary.yaml"
    c.write_text(yaml.safe_dump(canary))
    return run(["tools/check_rag_coverage.py", "--canary", str(c), *extra],
               env={"A2MC_RAG_DIR": str(tmp_path / "rag")})


def test_coverage_reads_the_collection_the_milestone_names(tmp_path):
    """The index holds only `pflotran_knowledge`; a FATES default would fail to open it."""
    _index(tmp_path / "rag", PFLOTRAN_LIVE, "pflotran_knowledge", WHOLE)
    r = coverage(tmp_path, "--profile", PFLOTRAN_LIVE)
    assert r.returncode == 0, r.stdout


def test_coverage_fails_when_a_whole_layer_is_missing(tmp_path):
    _index(tmp_path / "rag", PFLOTRAN_LIVE, "pflotran_knowledge", WHOLE[:2] + [WHOLE[0]])
    r = coverage(tmp_path, "--profile", PFLOTRAN_LIVE)
    assert r.returncode == 1 and "chunk type 'curated-mechanism'" in r.stdout, r.stdout


def test_coverage_fails_when_a_canary_page_is_dropped(tmp_path):
    _index(tmp_path / "rag", PFLOTRAN_LIVE, "pflotran_knowledge",
           [("pflotran", "codebase-wiki", "index.md")] * 2 + WHOLE[2:])
    r = coverage(tmp_path, "--profile", PFLOTRAN_LIVE)
    assert r.returncode == 1 and "mineral_kinetics.md" in r.stdout, r.stdout


def test_coverage_reports_a_legacy_profile_without_failing(tmp_path):
    _index(tmp_path / "rag", "api-31-0", "fates_knowledge", [("", "codebase-wiki", "a.md")])
    r = coverage(tmp_path, "--profile", "api-31-0")
    assert r.returncode == 0 and "[legacy]" in r.stdout and "kb_source 'fates'" in r.stdout, r.stdout


def test_coverage_require_fails_a_profile_with_no_canary(tmp_path):
    _index(tmp_path / "rag", PFLOTRAN_LIVE, "pflotran_knowledge", WHOLE)
    empty = {"profiles": {}}
    assert coverage(tmp_path, "--profile", PFLOTRAN_LIVE, canary=empty).returncode == 0
    assert coverage(tmp_path, "--profile", PFLOTRAN_LIVE, "--require", canary=empty).returncode == 1


def test_coverage_require_fails_a_missing_index(tmp_path):
    (tmp_path / "rag").mkdir()
    assert coverage(tmp_path, "--profile", PFLOTRAN_LIVE).returncode == 0
    assert coverage(tmp_path, "--profile", PFLOTRAN_LIVE, "--require").returncode == 1


def test_every_live_adapter_profile_has_canaries():
    canary = yaml.safe_load((REPO / "rag/canary_queries.yaml").read_text())["profiles"]
    for name, ms in registry().items():
        if ms.get("adapter") and not ms.get("legacy"):
            assert name in canary and canary[name].get("chunk_types"), name


# ------------------------------------------------------------------------------ golden queries

GOLDEN_INDEX = REPO / "rag/chroma_db" / PFLOTRAN_LIVE


@pytest.mark.skipif(not GOLDEN_INDEX.is_dir(), reason="no built PFLOTRAN index")
def test_golden_queries_fail_a_wrong_answer_and_require_fails_a_missing_profile(tmp_path):
    wrong = tmp_path / "wrong.yaml"
    wrong.write_text(yaml.safe_dump({"profiles": {PFLOTRAN_LIVE: {
        "collection": "pflotran_knowledge",
        "queries": [{"name": "wrong", "query": "mineral kinetics rate law",
                     "must_contain": ["no pflotran wiki page says zqxv"]}]}}}))
    r = run(["tools/check_model_rag_queries.py", "--profile", PFLOTRAN_LIVE, "--queries", str(wrong)])
    assert r.returncode == 1 and "MISSING required text" in r.stderr, r.stderr
    other = ECOSIM_LIVE                                     # absent from the fixture
    assert run(["tools/check_model_rag_queries.py", "--profile", other,
                "--queries", str(wrong)]).returncode == 0
    r = run(["tools/check_model_rag_queries.py", "--profile", other, "--queries", str(wrong), "--require"])
    assert r.returncode == 1 and "--require" in r.stderr, r.stderr


# ------------------------------------------------------------------------------ find_checkout

def test_a_commit_no_clone_holds_finds_nothing():
    co, tried = find_checkout({"model_commit_built": "0" * 40, "patches": []})
    assert co is None and tried


def test_a_path_that_is_not_a_clone_is_passed_over(tmp_path):
    co, tried = find_checkout({"model_commit_built": "0" * 40}, model_path=str(tmp_path))
    assert co is None and tried[0] == str(tmp_path)


def test_config_checkouts_are_literal_absolute_paths():
    for p in config_checkouts():
        assert p.startswith("/") and "$" not in p and "<" not in p, p


@needs_ecosim
def test_the_clone_found_holds_the_commit_even_when_another_is_named_first():
    ms = registry()[ECOSIM_LIVE]
    co, _ = find_checkout(ms, model_path=str(REPO))       # this repository holds no EcoSIM commit
    assert co == ECOSIM_CLONE


# ------------------------------------------------------------------------------ EcoSIM seed checker

def test_other_strings_reaches_the_fields_e3_does_not_name():
    seed = {"parameters": {"P": {"code_location": "a.F90:1 (R)", "calibration_notes": "n",
                                 "guard": {"selects": {"3": "s"}}}},
            "mechanisms": {"M": {"code_reference": "b.F90:2 (R)", "notes": "x"}},
            "outputs": {"O": {"code_location": "c.F90:3 (R)", "diagnostic_value": "d"}}}
    labels = {w for w, _ in E.other_strings(seed)}
    assert {"parameters.P.calibration_notes", "parameters.P.guard.selects.3", "mechanisms.M.notes",
            "outputs.O.diagnostic_value"} <= labels
    assert not labels & {"parameters.P.code_location", "mechanisms.M.code_reference",
                         "outputs.O.code_location"}


def _ecosim_seed(tmp_path, notes):
    seed = {"parameters": {"ALBS": {"code_location": "f90src/IOutils/readimod.F90:440 (readTopoNC)"}},
            "mechanisms": {"Ground_Radiation_Balance": {
                "code_reference": "f90src/HydroTherm/SurfPhys/SurfPhysMod.F90:525-529 (SoilSRFEnerbyBalanceM)",
                "notes": notes}}}
    p = tmp_path / "seed.yaml"
    p.write_text(yaml.safe_dump(seed))
    return p


@needs_ecosim
def test_a_broken_citation_in_a_notes_field_fails(tmp_path):
    good = _ecosim_seed(tmp_path, "see f90src/IOutils/readimod.F90:440")
    assert run(["tools/check_ecosim_seed_citations.py", "--seed", str(good), "--skip-warnings"]).returncode == 0
    bad = _ecosim_seed(tmp_path, "see f90src/IOutils/HistDataType.F90:999999")
    r = run(["tools/check_ecosim_seed_citations.py", "--seed", str(bad), "--skip-warnings"])
    assert r.returncode == 1 and "mechanisms.Ground_Radiation_Balance.notes" in r.stdout, r.stdout


def test_ecosim_could_not_run_exits_2_not_1(monkeypatch, capsys):
    monkeypatch.setattr(E, "find_checkout", lambda *a, **k: (None, ["/nowhere"]))
    monkeypatch.setattr(sys, "argv", ["check_ecosim_seed_citations.py", "--skip-warnings"])
    assert E.main() == 2
    assert "NOT CHECKED" in capsys.readouterr().out


# ------------------------------------------------------------------------------ PFLOTRAN seed checker

def _pflotran_seed(tmp_path, line):
    p = tmp_path / "pseed.yaml"
    p.write_text(yaml.safe_dump({"mechanisms": {"M": {"calibration_notes": f"rate [src: reaction_mineral.F90:{line}]"}}}))
    return p


@needs_pflotran
def test_pflotran_reads_source_through_git_and_fails_a_bad_line(tmp_path):
    good = run(["tools/check_pflotran_seed_citations.py", "--yaml", str(_pflotran_seed(tmp_path, 1)),
                "--require-citations"])
    assert good.returncode == 0 and "Source: git" in good.stdout, good.stdout + good.stderr
    bad = run(["tools/check_pflotran_seed_citations.py", "--yaml", str(_pflotran_seed(tmp_path, 999999))])
    assert bad.returncode == 2 and "line out of range" in bad.stdout, bad.stdout


@needs_pflotran
def test_pflotran_relative_yaml_does_not_crash():
    r = run(["tools/check_pflotran_seed_citations.py", "--yaml", "models/pflotran/curated_seed.yaml"])
    assert "Traceback" not in r.stderr and r.returncode == 0, r.stderr


@needs_pflotran
def test_git_tree_refuses_an_ambiguous_basename():
    t = P.GitTree(PFLOTRAN_CLONE, registry()[PFLOTRAN_LIVE]["model_commit_built"])
    assert t.resolve("reaction_mineral.F90", ).endswith("reaction_mineral.F90")
    dup = next((n for n, ps in t.by_name.items() if len(ps) > 1), None)
    if dup is None:
        pytest.skip("no duplicated basename in this tree")
    assert t.resolve(dup) is None


def test_pflotran_could_not_run_exits_1(monkeypatch, capsys):
    monkeypatch.setattr(P, "find_checkout", lambda *a, **k: (None, ["/nowhere"]))
    monkeypatch.setattr(sys, "argv", ["check_pflotran_seed_citations.py"])
    assert P.main() == 1
    assert "NOT CHECKED" in capsys.readouterr().out


@needs_pflotran
def test_pflotran_with_no_case_bundle_exits_1(monkeypatch, capsys):
    monkeypatch.setattr(P, "find_case_dir", lambda *a, **k: (None, ["/nowhere"]))
    monkeypatch.setattr(sys, "argv", ["check_pflotran_seed_citations.py"])
    assert P.main() == 1
    assert "no case directory" in capsys.readouterr().out


# ------------------------------------------------------------------------------ kb_build_guards

ESEED, PSEED = "tools/check_ecosim_seed_citations.py", "tools/check_pflotran_seed_citations.py"
INDEX = ("tools/check_rag_coverage.py", "tools/check_model_rag_queries.py", "tools/check_kb_preserved.py")


@pytest.mark.parametrize("tool, rc, stops", [
    (ESEED, 0, False), (ESEED, 1, True), (ESEED, 2, False),
    (PSEED, 0, False), (PSEED, 2, True), (PSEED, 1, False),
])
def test_before_build_maps_each_checkers_codes(monkeypatch, tool, rc, stops):
    monkeypatch.setattr(G, "_run", lambda cmd: rc)
    if stops:
        with pytest.raises(SystemExit) as e:
            G.before_build(tool, "p")
        assert e.value.code == G.EXIT_SEED
    else:
        G.before_build(tool, "p")


@pytest.mark.parametrize("failing, code", [("coverage", G.EXIT_INDEX), ("queries", G.EXIT_INDEX),
                                            ("preserved", G.EXIT_LOST)])
def test_after_build_stops_on_any_guard_and_points_each_at_the_stage(monkeypatch, tmp_path, failing, code):
    seen = []

    def run(cmd, env=None):
        seen.append((cmd, env["A2MC_RAG_DIR"]))
        return 1 if failing in cmd[0] else 0
    monkeypatch.setattr(G, "_run", run)
    with pytest.raises(SystemExit) as e:
        G.after_build("p", INDEX, tmp_path)
    assert e.value.code == code
    assert [c[0] for c, _ in seen] == [t for t in INDEX][:len(seen)]
    assert all(rag == str(tmp_path) for _, rag in seen)
    monkeypatch.setattr(G, "_run", lambda cmd, env=None: 0)
    G.after_build("p", INDEX, tmp_path)


def test_the_query_and_loss_checkers_are_told_the_stage(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(G, "_run", lambda cmd, env=None: seen.setdefault(cmd[0], cmd) and 0)
    G.after_build("p", INDEX, tmp_path)
    assert seen["tools/check_model_rag_queries.py"][-4:] == ["--rag-dir", str(tmp_path), "--profile", "p"]
    assert seen["tools/check_kb_preserved.py"][-4:] == ["--candidate", str(tmp_path), "--profile", "p"]


def test_every_guard_names_a_tool_that_exists():
    for tool in list(G.SEED_CHECKERS) + list(G.INDEX_CHECKERS):
        assert (REPO / tool).is_file(), tool


def test_the_registry_sees_each_build_running_its_guards():
    """A `build` gate is a scripts/build_* file naming the tool's file; the builds name them so a
    skill can declare the gates and tools/check_skill_registry.py can confirm them."""
    import check_skill_registry as R
    wired = R.wired_gates(REPO)
    for tool in (ESEED, PSEED) + INDEX:
        assert (tool, "build") in wired, tool


@pytest.mark.parametrize("script, first_write, count_write", [
    ("scripts/build_ecosim_rag.py", "FATESVectorStore(persist_dir", 'mjson["milestones"][PROFILE]["expected_counts"] = counts'),
    ("scripts/build_pflotran_rag.py", "FATESVectorStore(persist_dir", 'counts["documents"] = chunk_count'),
])
def test_each_build_guards_before_writing_and_before_rewriting_counts(script, first_write, count_write):
    text = (REPO / script).read_text()
    body = text[text.index("def main("):]
    assert body.index("before_build(") < body.index(first_write), "the seed is checked before the index is written"
    assert body.index("stage(PROFILE)") < body.index(first_write), "the index is written into the stage"
    assert body.index("meta_out.write_text") < body.index("after_build(") < body.index("promote(") \
        < body.index(count_write), "the guards pass before rag/ is replaced and before the counts move"
    for part in ('"rag/chroma_db"', '"rag/graphs"', '"rag/metadata"'):
        assert part not in body, f"{script} writes {part} directly instead of through the stage"



@pytest.mark.parametrize("script", ["scripts/build_ecosim_rag.py", "scripts/build_pflotran_rag.py"])
def test_each_build_runs_every_index_guard_itself(script):
    """The registry test above passes when ANY build names a tool; this one asks each build."""
    body = (REPO / script).read_text()
    body = body[body.index("def main("):]
    call = body[body.index("after_build("):body.index("promote(")]
    for tool in INDEX:
        assert f'"{tool}"' in call, f"{script} does not run {tool} on its stage"

# ------------------------------------------------------------------------------ staged builds

def _tree(root):
    import hashlib
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


def _rag(tmp_path, profile="toy-0000000"):
    rag = tmp_path / "rag"
    (rag / "chroma_db" / profile / "seg").mkdir(parents=True)
    (rag / "chroma_db" / profile / "chroma.sqlite3").write_bytes(b"committed index")
    (rag / "chroma_db" / profile / "seg" / "data.bin").write_bytes(b"vectors")
    (rag / "graphs").mkdir()
    (rag / "graphs" / f"{profile}.json").write_text('{"nodes": []}')
    (rag / "metadata").mkdir()
    (rag / "metadata" / f"{profile}.json").write_text('{"stats": {}}')
    (rag / "graphs" / "other.json").write_text("another profile's graph")
    return rag


def test_stage_is_a_fresh_copy_of_the_committed_profile(tmp_path):
    rag = _rag(tmp_path)
    d = G.stage("toy-0000000", rag=rag, staging=tmp_path / "staging")
    assert d == tmp_path / "staging" / "toy-0000000"
    assert _tree(d) == {k: v for k, v in _tree(rag).items() if "other" not in k}
    (d / "stale.txt").write_text("left by a failed build")
    d = G.stage("toy-0000000", rag=rag, staging=tmp_path / "staging")
    assert not (d / "stale.txt").exists()


def test_stage_of_a_profile_with_nothing_committed_is_empty(tmp_path):
    d = G.stage("new-1111111", rag=_rag(tmp_path), staging=tmp_path / "staging")
    assert _tree(d) == {} and (d / "chroma_db").is_dir() and (d / "graphs").is_dir()


@pytest.mark.parametrize("bad", ["", "..", "../x", "a/b", ".hidden"])
def test_stage_refuses_a_name_that_is_not_one_plain_directory(tmp_path, bad):
    with pytest.raises(ValueError):
        G.stage(bad, rag=_rag(tmp_path), staging=tmp_path / "staging")


def test_promote_replaces_each_part_and_removes_the_stage(tmp_path):
    rag = _rag(tmp_path)
    d = G.stage("toy-0000000", rag=rag, staging=tmp_path / "staging")
    (d / "chroma_db" / "toy-0000000" / "chroma.sqlite3").write_bytes(b"new index")
    (d / "chroma_db" / "toy-0000000" / "seg" / "data.bin").unlink()
    (d / "chroma_db" / "toy-0000000" / "seg2").mkdir()
    (d / "chroma_db" / "toy-0000000" / "seg2" / "data.bin").write_bytes(b"new vectors")
    (d / "graphs" / "toy-0000000.json").write_text('{"nodes": [1]}')
    expected = {k: v for k, v in _tree(d).items()}
    G.promote("toy-0000000", d, G.PARTS, rag=rag)
    got = {k: v for k, v in _tree(rag).items() if "other" not in k}
    assert got == expected
    assert (rag / "graphs" / "other.json").read_text() == "another profile's graph"
    assert not d.exists()
    assert not [p for p in rag.rglob("*") if p.name.endswith((".promoting", ".replaced"))]


def test_promote_leaves_a_part_the_build_did_not_produce_byte_identical(tmp_path):
    rag = _rag(tmp_path)
    before = _tree(rag)
    d = G.stage("toy-0000000", rag=rag, staging=tmp_path / "staging")
    (d / "chroma_db" / "toy-0000000" / "chroma.sqlite3").write_bytes(b"rewritten by a read")
    (d / "graphs" / "toy-0000000.json").write_text('{"nodes": [1]}')
    G.promote("toy-0000000", d, ("graphs", "metadata"), rag=rag)
    after = _tree(rag)
    assert after["chroma_db/toy-0000000/chroma.sqlite3"] == before["chroma_db/toy-0000000/chroma.sqlite3"]
    assert after["graphs/toy-0000000.json"] != before["graphs/toy-0000000.json"]
    with pytest.raises(ValueError):
        G.promote("toy-0000000", tmp_path, ("graph",), rag=rag)


def test_a_graph_only_build_promotes_no_index():
    """A guard that READS the staged index rewrites its database file, so a graph-only EcoSIM build
    and a vector-only PFLOTRAN build must not promote the part they did not build."""
    eco = (REPO / "scripts/build_ecosim_rag.py").read_text()
    assert 'promote(PROFILE, stage_dir, ("graphs", "metadata") if args.graph_only else PARTS)' in eco
    pfl = (REPO / "scripts/build_pflotran_rag.py").read_text()
    assert 'promote(PROFILE, stage_dir, PARTS if graph_built else ("chroma_db", "metadata"))' in pfl


def test_a_failed_guard_leaves_the_committed_files_byte_identical(monkeypatch, tmp_path):
    rag = _rag(tmp_path)
    before = _tree(rag)
    d = G.stage("toy-0000000", rag=rag, staging=tmp_path / "staging")
    (d / "graphs" / "toy-0000000.json").write_text('{"nodes": ["a lossy build"]}')
    monkeypatch.setattr(G, "_run", lambda cmd, env=None: 1 if "preserved" in cmd[0] else 0)
    with pytest.raises(SystemExit) as e:
        G.after_build("toy-0000000", INDEX, d)
        G.promote("toy-0000000", d, G.PARTS, rag=rag)          # never reached
    assert e.value.code == G.EXIT_LOST
    assert _tree(rag) == before and d.exists()


def test_the_real_loss_check_refuses_a_stage_that_drops_a_committed_node(tmp_path):
    """The real tools/check_kb_preserved.py, against this clone's committed EcoSIM graph read from
    HEAD: the graph alone is staged, so the comparison does not depend on the working tree."""
    head = subprocess.run(["git", "show", f"HEAD:rag/graphs/{ECOSIM_LIVE}.json"], cwd=REPO,
                          capture_output=True, text=True, check=True).stdout
    d = tmp_path / "stage"
    (d / "graphs").mkdir(parents=True)
    (d / "graphs" / f"{ECOSIM_LIVE}.json").write_text(head)
    G.after_build(ECOSIM_LIVE, ("tools/check_kb_preserved.py",), d)
    import json as _json
    g = _json.loads(head)
    g["nodes"] = [n for n in g["nodes"] if n["id"] != "parameter:RSRA"]
    g["links"] = [e for e in g["links"] if "parameter:RSRA" not in (e["source"], e["target"])]
    (d / "graphs" / f"{ECOSIM_LIVE}.json").write_text(_json.dumps(g))
    with pytest.raises(SystemExit) as e:
        G.after_build(ECOSIM_LIVE, ("tools/check_kb_preserved.py",), d)
    assert e.value.code == G.EXIT_LOST


def test_the_query_checker_reads_the_rag_dir_it_is_given(tmp_path):
    d = tmp_path / "stage"
    (d / "metadata").mkdir(parents=True)
    (d / "metadata" / f"{ECOSIM_LIVE}.json").write_text(
        '{"stats": {"chunk_count": 7, "graph_nodes": 8, "graph_edges": 9}}')
    r = run(["tools/check_model_rag_queries.py", "--profile", ECOSIM_LIVE, "--rag-dir", str(d), "--require"])
    assert r.returncode == 1, r.stdout + r.stderr
    assert "'documents': 7, 'nodes': 8, 'edges': 9" in r.stdout, r.stdout
    # the staged metadata's drop is a failure, and it stands although the stage holds no index
    assert "count-regression: documents built 7" in r.stderr, r.stderr
    assert str(d / "chroma_db" / ECOSIM_LIVE) in r.stdout, r.stdout


# ------------------------------------------------------------------------------ pre-commit 40 and 41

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
    env = dict(os.environ)
    env.pop("A2MC_MODEL_PATH", None)
    return subprocess.run(["bash", "-c", prelude + "\n" + _block(number) + "\necho __END__"],
                          cwd=cwd, env=env, capture_output=True, text=True)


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


@needs_ecosim
def test_check_40_refuses_a_broken_citation_and_passes_a_good_one(scratch, tmp_path):
    rel = registry()[ECOSIM_LIVE]["curated_yaml_path"]
    _stage(scratch, rel, _ecosim_seed(tmp_path, "see f90src/IOutils/HistDataType.F90:999999").read_text())
    r = _run_block(40, scratch)
    assert r.returncode == 1 and "__END__" not in r.stdout and "does not resolve" in r.stderr, r.stderr
    _stage(scratch, rel, _ecosim_seed(tmp_path, "see f90src/IOutils/readimod.F90:440").read_text())
    r = _run_block(40, scratch)
    assert "__END__" in r.stdout and r.stderr == "", r.stderr


@needs_pflotran
def test_check_41_refuses_an_unresolved_citation_and_passes_a_good_one(scratch, tmp_path):
    rel = registry()[PFLOTRAN_LIVE]["curated_yaml_path"]
    _stage(scratch, rel, _pflotran_seed(tmp_path, 999999).read_text())
    r = _run_block(41, scratch)
    assert r.returncode == 1 and "__END__" not in r.stdout and "does not resolve" in r.stderr, r.stderr
    _stage(scratch, rel, _pflotran_seed(tmp_path, 1).read_text())
    r = _run_block(41, scratch)
    assert "__END__" in r.stdout and r.stderr == "", r.stderr
