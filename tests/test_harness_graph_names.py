"""The harness graph gives each name to ONE kind of node, and refuses to build when two kinds share one.

visibility: public

WHAT IS UNDER TEST: tools/generate_harness_graph.py `build()`, its `NameCollision`, and the callers
that must surface it (the script's own `main()` and tools/harness_query.py). Every node in the graph
is keyed by its name alone. Before this rule, a skill whose name was also an artifact's name was
silently absorbed into the artifact node, so the audit reported a wired skill as unwired and the
checker it described as described by nobody.

  invariant   every skill naming a checker that pre-commit runs is on the graph AS A SKILL
  refusal     an artifact, extra node or hook taking a skill's or checker's name raises NameCollision
  callers     the generator exits 2 and writes nothing; harness_query exits 2 and prints the report

Every rule has a case that must FAIL beside the one that passes (feedback_a_check_that_cannot_fail).

Run:  ~/a2mc_env/bin/python -m pytest tests/test_harness_graph_names.py -p no:cacheprovider --basetemp=tmp/pytest_harness_names
"""
from __future__ import annotations

import copy
import importlib.util
import re
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
GEN = REPO / "tools" / "generate_harness_graph.py"


def load(path=GEN, name="_hgen"):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def gen():
    return load()


def live_data(gen):
    return yaml.safe_load(gen.DATA.read_text())


def skills_naming_a_hook_checker(gen):
    checkers = {re.sub(r"^(check|validate)_", "", t) for _n, t, _g in gen.hook_checks()}
    out = []
    for f in sorted(gen.SKILLS.glob("*/SKILL.md")):
        named = {re.sub(r"^(check|validate)_", "", t)
                 for t in re.findall(r"tools/([a-z_]+)\.py", f.read_text(errors="replace"))}
        if named & checkers:
            out.append(f.parent.name)
    return out


def test_every_skill_naming_a_hook_checker_is_on_the_graph_as_a_skill(gen):
    nodes, _edges, _warn = gen.build(live_data(gen))
    skills = skills_naming_a_hook_checker(gen)
    assert len(skills) > 30, skills                      # the derivation found the skills at all
    wrong = {s: nodes.get(s, ("absent",))[0] for s in skills if nodes.get(s, ("absent",))[0] != gen.G_SKILL}
    assert not wrong, wrong


def test_the_two_formerly_merged_skills_are_skills_and_their_artifacts_stand_apart(gen):
    nodes, edges, _warn = gen.build(live_data(gen))
    for skill, artifact in (("calibration-log", "phase-log"), ("model-evolution", "model-evolution-record")):
        assert nodes[skill][0] == gen.G_SKILL and nodes[artifact][0] == gen.G_ART
        assert any(s == skill and l == "enforced by" for s, _t, _ty, l in edges)
        assert any(t == artifact and l == "governs" for _s, t, _ty, l in edges)


def test_an_artifact_named_after_a_skill_is_refused(gen):
    data = copy.deepcopy(live_data(gen))
    gate = next(g for g, v in data["artifacts"].items() if v[0] == "report")
    data["artifacts"][gate] = ["plotting", "an artifact that takes a skill's name"]
    with pytest.raises(gen.NameCollision) as exc:
        gen.build(data)
    clashes = exc.value.args[0]
    assert len(clashes) == 1 and "'plotting' is an artifact" in clashes[0] and "also a skill" in clashes[0]


def test_an_extra_node_named_after_a_checker_is_refused(gen):
    data = copy.deepcopy(live_data(gen))
    data["extra_nodes"]["skill_registry"] = ["calibration", "a git hook that takes a checker's name"]
    with pytest.raises(gen.NameCollision) as exc:
        gen.build(data)
    assert any("'skill_registry'" in c and "a checker" in c for c in exc.value.args[0])


def test_the_generator_exits_2_and_writes_nothing_on_a_collision(gen, tmp_path, monkeypatch, capsys):
    data = copy.deepcopy(live_data(gen))
    gate = next(g for g, v in data["artifacts"].items() if v[0] == "report")
    data["artifacts"][gate] = ["plotting", "x"]
    bad = tmp_path / "harness_data.yaml"
    bad.write_text(yaml.safe_dump(data))
    out = tmp_path / "graph.html"
    monkeypatch.setattr(gen, "DATA", bad)
    monkeypatch.setattr(gen, "OUT", out)
    monkeypatch.setattr(sys, "argv", ["generate_harness_graph.py"])
    assert gen.main() == 2
    assert not out.exists()
    assert "NAME COLLISION" in capsys.readouterr().err


def test_harness_query_reports_a_collision_instead_of_answering(monkeypatch, capsys):
    sys.path.insert(0, str(REPO / "tools"))
    import generate_harness_graph as H
    import harness_query as Q

    def clash(_data):
        raise H.NameCollision(["'x' is an artifact (here) and also a skill (there)"])
    monkeypatch.setattr(H, "build", clash)
    monkeypatch.setattr(sys, "argv", ["harness_query.py", "--audit", "--baseline", "check"])
    assert Q.main() == 2
    out = capsys.readouterr().out
    assert "NAME COLLISION" in out and "'x' is an artifact" in out
