"""The PFLOTRAN knowledge base builds from its own committed deck, with no case bundle.

visibility: public

WHAT IS UNDER TEST: PFLOTRAN has no model-wide parameter file, so the knowledge base commits one
example input deck (docs/pflotran-knowledge-base/example_deck_157a26f7/, the miniLEO case contributed
by Jianwen Du) and registers it as the milestone's `param_file`. The builder reads it for each
parameter node's deck `addresses`.

  the committed deck   exists, is tracked, and reproduces every address list the committed graph
                       holds, read with no case config sourced
  resolve_deck         the committed deck wins over a case's $A2MC_PFLOTRAN_DECK; a case's deck is
                       used only when the milestone commits none or its file is missing

Every rule has a case that must FAIL beside the one that passes (feedback_a_check_that_cannot_fail).

Run:  ~/a2mc_env/bin/python -m pytest tests/test_pflotran_example_deck.py -p no:cacheprovider --basetemp=tmp/pytest_pflotran_example_deck
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

PROFILE = next(k for k, v in json.loads((REPO / "rag/milestones.json").read_text())["milestones"].items()
               if v.get("adapter") == "pflotran" and not v.get("legacy"))
MS = json.loads((REPO / "rag/milestones.json").read_text())["milestones"][PROFILE]


def _builder():
    spec = importlib.util.spec_from_file_location("_build_pflotran_rag", REPO / "scripts/build_pflotran_rag.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _addresses(deck: Path) -> dict:
    from models.pflotran.parameter_parser import PFLOTRANParameterParser
    out: dict = {}
    for path in PFLOTRANParameterParser().parse(deck):
        leaf = path.split("/")[-1].split("[")[0]
        if "#" in leaf:
            leaf = leaf.split("#")[-1]
        out.setdefault(leaf, []).append(path)
    return out


def test_the_milestone_names_a_committed_deck_inside_the_knowledge_base():
    rel = MS.get("param_file")
    assert rel and rel.startswith(MS["knowledge_base_dir"] + "/"), rel
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=REPO, capture_output=True)
    assert tracked.returncode == 0, f"{rel} is not tracked"
    assert (REPO / rel).with_name("README.md").is_file(), "the deck's provenance note is missing"


def test_the_committed_deck_reproduces_every_address_list_the_committed_graph_holds():
    graph = json.loads(subprocess.run(["git", "show", f"HEAD:rag/graphs/{PROFILE}.json"], cwd=REPO,
                                      capture_output=True, text=True, check=True).stdout)
    held = {n["id"].split(":", 1)[1]: n["addresses"] for n in graph["nodes"]
            if n["id"].startswith("parameter:") and n.get("addresses")}
    assert held, "the committed graph carries no addresses: nothing to compare"
    parsed = _addresses(REPO / MS["param_file"])
    assert {k: parsed.get(k) for k in held} == held


def test_a_deck_with_one_card_removed_does_not_reproduce_them(tmp_path):
    """The control: the comparison above can fail."""
    text = (REPO / MS["param_file"]).read_text().splitlines(keepends=True)
    cut = [l for l in text if "RATE_CONSTANT" not in l]
    assert len(cut) < len(text)
    d = tmp_path / "pflotran.in"
    d.write_text("".join(cut))
    assert "RATE_CONSTANT" not in _addresses(d)


def test_resolve_deck_prefers_the_committed_deck_over_a_case_deck(monkeypatch, tmp_path):
    b = _builder()
    case_deck = tmp_path / "case_pflotran.in"
    case_deck.write_text("CHEMISTRY\nEND\n")
    monkeypatch.setenv("A2MC_PFLOTRAN_DECK", str(case_deck))
    assert b.resolve_deck(MS) == REPO / MS["param_file"]
    assert b.resolve_deck(dict(MS, param_file=None)) == case_deck
    assert b.resolve_deck(dict(MS, param_file="docs/nowhere/pflotran.in")) == case_deck
    monkeypatch.delenv("A2MC_PFLOTRAN_DECK")
    assert b.resolve_deck(dict(MS, param_file=None)) is None
