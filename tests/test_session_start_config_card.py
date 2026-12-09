"""The SessionStart snapshot points at the configuration card and says whether its graph is complete.

visibility: public

WHAT IS UNDER TEST: `config_card()` in `.claude/hooks/session-start.py`. It prints the public card's
path, the private card's when present, and two counts read from the generated graph (the private one
when present): variables set or read in code that no data file lists, and (model, concept) pairs
where a concept every model must bind is neither bound nor declared not applicable.

What would make these FAIL:
  * a card that exists but is not named, or a private card named in a clone that lacks it;
  * a count that is not the graph's, or a non-zero count that does not name what it counts;
  * a concept declared not applicable, or one not required of every model, counted as unbound;
  * a missing or unreadable graph that raises (a hook must never break a session);
  * code the system python3 (3.6 on Perlmutter) cannot run.

Plan 20261112e, Part 3.7; reflection 20261110k, proposal 13.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
HOOK = REPO / ".claude" / "hooks" / "session-start.py"
PUB_CARD = "docs/a2mc_graph/A2MC_Config_Card.md"
PRIV_CARD = "docs/a2mc_graph_private/A2MC_Config_Card_Private.md"


def _hook():
    spec = importlib.util.spec_from_file_location("_session_start_config_card", HOOK)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _graph(unlisted=(), na=(), binds=(("ats", "A2MC_MODEL_BINARY"), ("ecosim", "A2MC_MODEL_BINARY")),
           every=("A2MC_MODEL_BINARY",), optional=("A2MC_MODEL_BINARY_SHA256",)):
    nodes = [{"id": m, "kind": "model"} for m in ("ats", "ecosim")]
    nodes += [{"id": c, "kind": "concept", "every_model": True} for c in every]
    nodes += [{"id": c, "kind": "concept", "every_model": False} for c in optional]
    links = [{"source": m, "target": f"A2MC_{m.upper()}_X", "kind": "binds", "concept": c} for m, c in binds]
    links += [{"source": m, "target": c, "kind": "not_applicable", "why": "no"} for m, c in na]
    return {"schema": 1, "nodes": nodes, "links": links, "unlisted": list(unlisted)}


def _tree(root: Path, graph=None, private=True, raw=None):
    (root / "docs" / "a2mc_graph").mkdir(parents=True)
    (root / PUB_CARD).write_text("# card\n")
    g = json.dumps(graph if graph is not None else _graph())
    (root / "docs" / "a2mc_graph" / "config_graph.json").write_text(g)
    if private:
        (root / "docs" / "a2mc_graph_private").mkdir()
        (root / PRIV_CARD).write_text("# private card\n")
        (root / "docs" / "a2mc_graph_private" / "config_graph_private.json").write_text(raw if raw is not None else g)
    return str(root)


def _run(root):
    lines = []
    _hook().config_card(root, lines)
    return lines


def test_both_cards_are_named_and_a_complete_graph_counts_zero(tmp_path):
    lines = _run(_tree(tmp_path))
    text = "\n".join(lines)
    assert PUB_CARD in text and PRIV_CARD in text
    assert lines[-1] == ("  graph as last generated: 0 variable(s) in code and in no data file; "
                         "0 concept(s) a model leaves unbound with no reason")


def test_variables_in_no_data_file_are_counted_and_named(tmp_path):
    lines = _run(_tree(tmp_path, _graph(unlisted=["A2MC_A", "A2MC_B"])))
    assert "2 variable(s) in code and in no data file: A2MC_A, A2MC_B;" in lines[-1]


def test_more_than_five_are_counted_and_the_list_is_cut(tmp_path):
    lines = _run(_tree(tmp_path, _graph(unlisted=["A2MC_%d" % i for i in range(7)])))
    assert "7 variable(s) in code and in no data file: A2MC_0, A2MC_1, A2MC_2, A2MC_3, A2MC_4, ...;" in lines[-1]


def test_a_concept_a_model_leaves_unbound_is_counted_and_named(tmp_path):
    lines = _run(_tree(tmp_path, _graph(binds=[("ats", "A2MC_MODEL_BINARY")])))
    assert lines[-1].endswith("1 concept(s) a model leaves unbound with no reason: ecosim A2MC_MODEL_BINARY")


def test_CONTROL_a_concept_declared_not_applicable_is_not_unbound(tmp_path):
    lines = _run(_tree(tmp_path, _graph(binds=[("ats", "A2MC_MODEL_BINARY")],
                                        na=[("ecosim", "A2MC_MODEL_BINARY")])))
    assert lines[-1].endswith("0 concept(s) a model leaves unbound with no reason")


def test_CONTROL_a_concept_not_required_of_every_model_is_not_counted(tmp_path):
    """A2MC_MODEL_BINARY_SHA256 here is bound by no model and is not required of every model."""
    lines = _run(_tree(tmp_path))
    assert lines[-1].endswith("0 concept(s) a model leaves unbound with no reason")


def test_a_public_clone_names_the_public_card_and_reads_the_public_graph(tmp_path):
    lines = _run(_tree(tmp_path, _graph(unlisted=["A2MC_PUB"]), private=False))
    text = "\n".join(lines)
    assert PUB_CARD in text and PRIV_CARD not in text and "a2mc_graph_private" not in text
    assert "1 variable(s) in code and in no data file: A2MC_PUB" in lines[-1]


def test_the_private_graph_is_read_when_present(tmp_path):
    root = _tree(tmp_path, _graph(), raw=json.dumps(_graph(unlisted=["A2MC_PRIV"])))
    assert "A2MC_PRIV" in _run(root)[-1]


def test_a_clone_without_the_card_prints_nothing(tmp_path):
    assert _run(str(tmp_path)) == []


def test_an_unreadable_graph_names_the_cards_without_counts_and_does_not_raise(tmp_path):
    lines = _run(_tree(tmp_path, raw="{not json"))
    text = "\n".join(lines)
    assert PUB_CARD in text and PRIV_CARD in text and "graph as last generated" not in text


def test_on_the_repository_both_cards_and_the_counts_are_printed():
    lines = _run(str(REPO))
    text = "\n".join(lines)
    assert PUB_CARD in text
    if (REPO / PRIV_CARD).is_file():
        assert PRIV_CARD in text
    assert lines[-1].startswith("  graph as last generated: ")


def _old_python():
    """The system python3 when it is older than 3.7 (Perlmutter: 3.6.15), else None."""
    p = shutil.which("python3", path="/usr/bin:/bin")
    if not p:
        return None
    v = subprocess.run([p, "-c", "import sys; print(sys.version_info[:2] < (3, 7))"],
                       stdout=subprocess.PIPE, universal_newlines=True)
    return p if v.stdout.strip() == "True" else None


@pytest.mark.skipif(_old_python() is None, reason="no system python3 older than 3.7 here")
def test_it_runs_under_the_system_python3_the_hook_runs_with(tmp_path):
    root = _tree(tmp_path, _graph(unlisted=["A2MC_OLD_PY"]))
    prog = ("import importlib.util, json\n"
            f"s = importlib.util.spec_from_file_location('h', {str(HOOK)!r})\n"
            "m = importlib.util.module_from_spec(s); s.loader.exec_module(m)\n"
            "lines = []\n"
            f"m.config_card({root!r}, lines)\n"
            "print(json.dumps(lines))\n")
    r = subprocess.run([_old_python(), "-c", prog], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert "1 variable(s) in code and in no data file: A2MC_OLD_PY" in json.loads(r.stdout)[-1]
