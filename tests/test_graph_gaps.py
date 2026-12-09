"""`tools/graph_gaps.py` must refuse a gap candidate nobody can check, and promote only what a human accepted.

visibility: public

A knowledge-graph gap candidate is staged in a cycle report's folder and promoted to
`models/<model>/` only after a human reviews it (`memory/dev_logs_adapterkit/20261017d_*`). The graph holds source-code
relationships, so a candidate without a source line, of a shape the graph cannot hold, or already in
the graph is not a gap; and promotion must never move an entry still pending review.

**Every test here is a way the tool must FAIL or refuse** (`feedback_a_check_that_cannot_fail`),
plus one positive control that a well-formed file passes.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


def _mod(name, rel):
    sp = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


GG = _mod("gg_under_test", "tools/graph_gaps.py")
KN = _mod("kn_under_test", "tools/kb_network.py")


@pytest.fixture
def graph(tmp_path):
    """A four-node graph: parameter:A -controls-> mechanism:M -affects-> output:O, and parameter:B."""
    nodes = [dict(id=i, node_type=i.split(":")[0].title(), name=i.split(":")[1])
             for i in ("parameter:A", "parameter:B", "mechanism:M", "output:O")]
    links = [dict(source="parameter:A", target="mechanism:M", relation_type="controls", weight=1.0),
             dict(source="mechanism:M", target="output:O", relation_type="affects", weight=1.0)]
    p = tmp_path / "g.json"
    p.write_text(json.dumps(dict(directed=True, multigraph=False, graph={}, nodes=nodes, links=links)))
    return KN.Graph(p)


def cand(**over):
    c = dict(id="G1", **{"from": "parameter:B"}, relation="controls", to="mechanism:M",
             source="f90src/Plant_bgc/X.F90:10", claim="B sets M's rate", prompted_by="a run",
             found="2026-10-17", review="pending")
    c.update(over)
    return c


def write(tmp_path, candidates, new_nodes=None, name="graph_gap_candidates.yaml", commit="abc1234"):
    p = tmp_path / name
    p.write_text(yaml.safe_dump(dict(schema=1, model="toy", profile="toy-1", source_commit=commit,
                                     new_nodes=new_nodes or {}, candidates=candidates), sort_keys=False))
    return p


FORTRAN = """module XMod
  implicit none
contains
  subroutine SetRate(a, rate)
    real, intent(in) :: a
    real, intent(out) :: rate
    real :: k
    k = 2.0
    ! the rate the gap cites
    rate = a*k
  end subroutine SetRate

  subroutine Other(b)
    real, intent(inout) :: b
    b = b + 1.0
  end subroutine Other
end module XMod
"""


@pytest.fixture
def model(tmp_path):
    """A one-file Fortran checkout under git: line 10 (`rate = a*k`) is inside SetRate. -> (path, commit)."""
    root = tmp_path / "model"
    (root / "f90src" / "Plant_bgc").mkdir(parents=True)
    (root / "f90src" / "Plant_bgc" / "X.F90").write_text(FORTRAN)
    run = lambda *a: subprocess.run(["git", "-C", str(root), *a], check=True, capture_output=True, text=True)
    run("init", "-q")
    run("-c", "user.email=t@t", "-c", "user.name=t", "add", ".")
    run("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "x")
    return str(root), run("rev-parse", "HEAD").stdout.strip()


GOOD = "f90src/Plant_bgc/X.F90:10 (SetRate)"


def test_a_well_formed_file_passes(tmp_path, graph):
    errs, _ = GG.check(write(tmp_path, [cand()]), graph)
    assert errs == []


def test_an_empty_candidate_list_passes(tmp_path, graph):
    errs, _ = GG.check(write(tmp_path, []), graph)
    assert errs == []


@pytest.mark.parametrize("source", ["", "f90src/X.F90", "see the code", "X.F90:abc"])
def test_a_candidate_without_a_source_line_fails(tmp_path, graph, source):
    errs, _ = GG.check(write(tmp_path, [cand(source=source)]), graph)
    assert errs, f"source {source!r} was accepted"


def test_a_chain_of_citations_is_accepted_and_each_is_checked(tmp_path, graph):
    ok, _ = GG.check(write(tmp_path, [cand(source=["a/X.F90:1", "a/Y.F90:2-9"])]), graph)
    bad, _ = GG.check(write(tmp_path, [cand(source=["a/X.F90:1", "not a cite"])]), graph)
    assert ok == [] and bad


def test_a_shape_the_graph_cannot_hold_fails(tmp_path, graph):
    errs, _ = GG.check(write(tmp_path, [cand(**{"from": "mechanism:M"}, relation="affects", to="mechanism:N")],
                             new_nodes={"mechanism:N": "a second mechanism"}), graph)
    assert any("shape" in e for e in errs)


def test_an_edge_already_in_the_graph_is_not_a_gap(tmp_path, graph):
    errs, _ = GG.check(write(tmp_path, [cand(**{"from": "parameter:A"})]), graph)
    assert any("not a gap" in e for e in errs)


def test_an_unknown_endpoint_must_be_declared_as_a_new_node(tmp_path, graph):
    bad, _ = GG.check(write(tmp_path, [cand(to="mechanism:Unknown")]), graph)
    ok, _ = GG.check(write(tmp_path, [cand(to="mechanism:Unknown")], new_nodes={"mechanism:Unknown": "what it is"}), graph)
    assert bad and ok == []


def _committed_typed_node_ids():
    """Every <type>:<name> node id of every graph the repository commits."""
    files = subprocess.run(["git", "-C", str(ROOT), "ls-files", "rag/graphs/*.json"],
                           capture_output=True, text=True).stdout.split()
    ids = []
    for f in files:
        for n in json.loads((ROOT / f).read_text()).get("nodes", []):
            i = n.get("id")
            if isinstance(i, str) and i.split(":", 1)[0] in GG.TYPES and ":" in i:
                ids.append((f, i))
    return ids


def test_every_node_id_a_committed_graph_uses_is_accepted():
    """The pattern is bound to the graphs' own spelling: a name with spaces, parentheses, brackets, slashes
    or colons (DVM-DOS-TEM `parameter:nfall(0)`, PFLOTRAN `output:Time [h]`, FATES `...:pft10`) is a node
    a gap must be able to name."""
    ids = _committed_typed_node_ids()
    assert len(ids) > 1000, f"only {len(ids)} typed node ids found: the positive control did not run"
    bad = [x for x in ids if not GG.NODE.match(x[1])]
    assert bad == [], bad[:10]


def test_a_gap_from_a_parameter_named_with_parentheses_passes(tmp_path):
    nodes = [dict(id=i) for i in ("parameter:nfall(0)", "mechanism:Litterfall", "output:SHLWC")]
    links = [dict(source="parameter:nfall(0)", target="mechanism:Litterfall", relation_type="controls")]
    p = tmp_path / "g.json"
    p.write_text(json.dumps(dict(directed=True, multigraph=False, graph={}, nodes=nodes, links=links)))
    errs, _ = GG.check(write(tmp_path, [cand(**{"from": "parameter:nfall(0)"}, relation="affects", to="output:SHLWC",
                                             source="src/Soil_Bgc.cpp:1137 (getKdyrly)")]), KN.Graph(p))
    assert errs == [], errs


@pytest.mark.parametrize("nid", ["parameter:", "widget:A", "parameter: A", "parameter:A ", "parameter:A\nB", "A"])
def test_a_malformed_node_id_still_fails(tmp_path, graph, nid):
    errs, _ = GG.check(write(tmp_path, [cand(to=nid)], new_nodes={nid: "declared"}), graph)
    assert any("is not <" in e for e in errs), errs


def test_duplicate_ids_and_bad_review_states_fail(tmp_path, graph):
    dup, _ = GG.check(write(tmp_path, [cand(), cand(to="output:O", relation="affects")]), graph)
    rev, _ = GG.check(write(tmp_path, [cand(review="approved")]), graph)
    assert any("duplicate" in e for e in dup) and any("review" in e for e in rev)


def test_promote_moves_only_accepted_entries_and_never_twice(tmp_path, graph, model):
    root, sha = model
    src = write(tmp_path, [cand(id="G1", review="accepted", source=GOOD),
                           cand(id="G2", **{"from": "parameter:B"}, relation="affects", to="output:O", review="pending",
                                source=GOOD),
                           cand(id="G3", relation="depends_on", to="parameter:A", review="rejected", source=GOOD)],
                commit=sha)
    models = tmp_path / "models"
    assert GG.promote(src, g=graph, models_root=models, model_path=root) == 0
    dst = yaml.safe_load((models / "toy" / "graph_gap_candidates.yaml").read_text())
    assert [c["promoted_from"].split("#")[1] for c in dst["candidates"]] == ["G1"]
    assert GG.promote(src, g=graph, models_root=models, model_path=root) == 0
    again = yaml.safe_load((models / "toy" / "graph_gap_candidates.yaml").read_text())
    assert len(again["candidates"]) == 1


def test_promote_refuses_a_file_that_fails_check(tmp_path, graph, model):
    root, sha = model
    src = write(tmp_path, [cand(source="no line", review="accepted")], commit=sha)
    models = tmp_path / "models"
    assert GG.promote(src, g=graph, models_root=models, model_path=root) == 1
    assert not (models / "toy").exists()


# --- the SOURCE GATE: every citation resolves in the model source at its commit ----------------------

def test_source_gate_passes_a_citation_that_resolves_inside_its_named_routine(tmp_path, graph, model):
    root, sha = model
    errs, _ = GG.check(write(tmp_path, [cand(source=GOOD)], commit=sha), graph, model_path=root)
    assert errs == []


@pytest.mark.parametrize("source, needle", [
    ("f90src/Plant_bgc/Y.F90:10 (SetRate)", "no such file"),
    ("f90src/Plant_bgc/X.F90:999 (SetRate)", "out of range"),
    ("f90src/Plant_bgc/X.F90:10 (Other)", "but the line is in `SetRate`"),
    ("f90src/Plant_bgc/X.F90:10", "no citation names its routine"),
])
def test_source_gate_refuses_a_citation_the_source_does_not_bear_out(tmp_path, graph, model, source, needle):
    root, sha = model
    errs, _ = GG.check(write(tmp_path, [cand(source=source)], commit=sha), graph, model_path=root)
    assert any(needle in e for e in errs), errs


def test_a_chain_needs_only_one_routine_but_every_link_must_resolve(tmp_path, graph, model):
    root, sha = model
    ok, _ = GG.check(write(tmp_path, [cand(source=[GOOD, "f90src/Plant_bgc/X.F90:15"])], commit=sha), graph,
                     model_path=root)
    bad, _ = GG.check(write(tmp_path, [cand(source=[GOOD, "f90src/Plant_bgc/X.F90:400"])], commit=sha), graph,
                      model_path=root)
    assert ok == [] and any("out of range" in e for e in bad)


def test_a_promoted_entry_is_checked_at_its_own_commit(tmp_path, graph, model):
    root, sha = model
    entry = cand(source=GOOD, source_commit="0" * 40)
    errs, _ = GG.check(write(tmp_path, [entry], commit=sha), graph, model_path=root)
    assert any("source gate" in e for e in errs), errs


def test_promote_refuses_without_the_source_gate(tmp_path, graph):
    src = write(tmp_path, [cand(review="accepted", source=GOOD)])
    models = tmp_path / "models"
    assert GG.promote(src, g=graph, models_root=models, model_path=None) == 1
    assert not (models / "toy").exists()


def test_annotate_adds_the_enclosing_routine_from_the_source(tmp_path, graph, model):
    root, sha = model
    p = write(tmp_path, [cand(source=["f90src/Plant_bgc/X.F90:10", "f90src/Plant_bgc/X.F90:15"])], commit=sha)
    assert GG.annotate(p, root) == 0
    src = yaml.safe_load(p.read_text())["candidates"][0]["source"]
    assert src == ["f90src/Plant_bgc/X.F90:10 (SetRate)", "f90src/Plant_bgc/X.F90:15 (Other)"]
    errs, _ = GG.check(p, graph, model_path=root)
    assert errs == []


# ------------------------------------------------------------------------------ verify: from the model file to the graph

GRAPH_LINKS = [("parameter:A", "controls", "mechanism:M"), ("mechanism:M", "affects", "output:O")]


def _graph_file(path, links):
    nodes = [dict(id=i) for i in ("parameter:A", "parameter:B", "mechanism:M", "output:O")]
    path.write_text(json.dumps(dict(directed=True, multigraph=False, graph={}, nodes=nodes,
                                    links=[dict(source=s, target=t, relation_type=r) for s, r, t in links])))
    return path


def _entries(**marks):
    """Accepted model-file entries: B->M (built when the graph holds it), B->O, and a pending one."""
    return [cand(id="toy-001", review="accepted", **marks.get("toy-001", {})),
            cand(id="toy-002", review="accepted", relation="affects", to="output:O", **marks.get("toy-002", {})),
            cand(id="toy-003", review="pending", relation="affects", to="output:O")]


def test_verify_sorts_each_accepted_entry_by_the_graph(tmp_path, capsys):
    g = _graph_file(tmp_path / "g.json", GRAPH_LINKS + [("parameter:B", "controls", "mechanism:M")])
    p = write(tmp_path, _entries(**{"toy-001": {"in_graph": "2026-10-28"}}))
    assert GG.verify(p, graph=g) == 0
    out = capsys.readouterr().out
    assert "1 built, 0 built but unmarked, 1 awaiting the build side, 0 LOST" in out, out


def test_verify_fails_an_entry_marked_in_graph_that_the_graph_lost(tmp_path, capsys):
    g = _graph_file(tmp_path / "g.json", GRAPH_LINKS)
    p = write(tmp_path, _entries(**{"toy-001": {"in_graph": "2026-10-28"}}))
    assert GG.verify(p, graph=g) == 1
    assert "LOST toy-001" in capsys.readouterr().out


def test_verify_wants_the_exact_relation(tmp_path):
    g = _graph_file(tmp_path / "g.json", GRAPH_LINKS + [("parameter:B", "depends_on", "mechanism:M")])
    p = write(tmp_path, _entries(**{"toy-001": {"in_graph": "2026-10-28"}}))
    assert GG.verify(p, graph=g) == 1


def test_verify_mark_stamps_only_what_the_graph_holds(tmp_path):
    g = _graph_file(tmp_path / "g.json", GRAPH_LINKS + [("parameter:B", "controls", "mechanism:M")])
    p = write(tmp_path, _entries())
    assert GG.verify(p, graph=g, mark=True, today="2026-10-29") == 0
    got = {c["id"]: c.get("in_graph") for c in yaml.safe_load(p.read_text())["candidates"]}
    assert got == {"toy-001": "2026-10-29", "toy-002": None, "toy-003": None}


def test_verify_reads_the_committed_graph_not_the_disk(tmp_path, capsys):
    repo = tmp_path / "repo"
    (repo / "rag" / "graphs").mkdir(parents=True)
    for args in (["init", "-q"], ["config", "user.email", "t@example.org"], ["config", "user.name", "t"]):
        subprocess.run(["git", *args], cwd=repo, check=True)
    gp = _graph_file(repo / "rag" / "graphs" / "toy-1.json", GRAPH_LINKS)
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "graph"], cwd=repo, check=True)
    _graph_file(gp, GRAPH_LINKS + [("parameter:B", "controls", "mechanism:M")])   # built, not committed
    p = write(tmp_path, _entries(**{"toy-001": {"in_graph": "2026-10-28"}}))
    assert GG.verify(p, root=repo) == 1, capsys.readouterr().out
    subprocess.run(["git", "commit", "-qam", "built"], cwd=repo, check=True)
    assert GG.verify(p, root=repo) == 0


def test_verify_without_a_committed_graph_could_not_run(tmp_path):
    repo = tmp_path / "empty"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    assert GG.verify(write(tmp_path, _entries()), root=repo) == 2


def test_an_entry_marked_in_graph_is_not_refused_as_already_joined(tmp_path, graph):
    built = cand(**{"from": "parameter:A"}, to="mechanism:M", review="accepted")
    errs, _ = GG.check(write(tmp_path, [built]), graph)
    assert any("already joined" in e for e in errs), errs
    errs, _ = GG.check(write(tmp_path, [dict(built, in_graph="2026-10-28")]), graph)
    assert errs == [], errs


# ------------------------------------------- a staged candidate whose promoted copy the graph now holds
# `promote` copies an accepted candidate into the model's file with `promoted_from` naming it, and
# `verify --mark` stamps that COPY `in_graph`; the staging file in the cycle report is never touched.
# So a report's candidate that was promoted and built must be recognised through its copy, and only
# through a copy that names it, keeps its edge and carries the mark.

STAGED = dict(cand(**{"from": "parameter:A"}, review="accepted"))      # A -controls-> M: the graph holds it


def _model_file(tmp_path, report, profile="toy-1", **over):
    """The model file `promote` writes for the report's G1 (same edge, `promoted_from` naming it), changed by
    `over`; a field set to None is left out."""
    entry = dict(STAGED, id="toy-001", source_commit="abc1234", promoted_from=GG.promoted_key(report, "G1"),
                 promoted_at="2026-12-01", in_graph="2026-12-02")
    entry.update(over)
    models = tmp_path / "models"
    (models / "toy").mkdir(parents=True)
    (models / "toy" / "graph_gap_candidates.yaml").write_text(yaml.safe_dump(
        dict(schema=1, model="toy", profile=profile, source_commit="abc1234", new_nodes={},
             candidates=[{k: v for k, v in entry.items() if v is not None}]), sort_keys=False))
    return models


def test_a_staged_candidate_promoted_and_built_is_accepted(tmp_path, graph):
    report = write(tmp_path, [STAGED])
    errs, _ = GG.check(report, graph, models_root=tmp_path / "no_models")
    assert any("already joined" in e for e in errs), errs          # no model file: still refused
    built = []
    errs, _ = GG.check(report, graph, models_root=_model_file(tmp_path, report), built=built)
    assert errs == [], errs
    assert built == [("G1", "toy-001", "2026-12-02")]


@pytest.mark.parametrize("over, needle", [
    (dict(in_graph=None), "--mark"),                                       # promoted, never marked built
    (dict(promoted_from="elsewhere/graph_gap_candidates.yaml#G1"), "not a gap"),   # a copy of another file's G1
    (dict(relation="affects", to="output:O"), "not a gap"),                 # the copy holds a different edge
    (dict(profile="toy-2"), "not a gap"),                                   # the model file is for another graph
])
def test_a_copy_that_does_not_vouch_for_the_staged_candidate_leaves_it_refused(tmp_path, graph, over, needle):
    report = write(tmp_path, [STAGED])
    errs, _ = GG.check(report, graph, models_root=_model_file(tmp_path, report, **over))
    assert any(needle in e for e in errs), errs


def test_promote_writes_the_key_check_looks_up(tmp_path, graph, model):
    """`promoted_from` and the lookup derive from one function, so the two cannot drift apart."""
    root, sha = model
    src = write(tmp_path, [cand(id="G1", review="accepted", source=GOOD)], commit=sha)
    models = tmp_path / "models"
    assert GG.promote(src, g=graph, models_root=models, model_path=root) == 0
    dst = yaml.safe_load((models / "toy" / "graph_gap_candidates.yaml").read_text())
    assert dst["candidates"][0]["promoted_from"] == GG.promoted_key(src, "G1")
