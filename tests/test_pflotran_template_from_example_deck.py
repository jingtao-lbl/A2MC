"""The PFLOTRAN template is built from the example deck, and each part of it agrees with that deck.

visibility: public

WHAT IS UNDER TEST: a new PFLOTRAN case starts from use_cases/PFLOTRAN_template/, whose starting
files are derived from the example input deck (the miniLEO case, contributed by Jianwen Du):

  case_template/pflotran.in          byte-identical to the knowledge base's example deck
  case_template/BASE_CASE_MANIFEST.md   lists exactly the files that deck names, no more, no fewer
  parameters/pflotran_example_param_list.csv   every row resolves to a card of the deck through the
                                     backend's own resolver, and its `default` is the deck's value;
                                     the adapter loader reads it
  validation/targets.yaml            every column it scores is a column of the deck's mass-balance
                                     output (the committed registry), and no window starts before
                                     the deck's experiment start (model hour 806)

Every rule has a case that must FAIL beside the one that passes (feedback_a_check_that_cannot_fail).

Run:  ~/a2mc_env/bin/python -m pytest tests/test_pflotran_template_from_example_deck.py -p no:cacheprovider --basetemp=tmp/pytest_pflotran_template
"""
from __future__ import annotations

import csv
import importlib.util
import json
import math
import re
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

T = REPO / "use_cases/PFLOTRAN_template"
DECK = T / "case_template/pflotran.in"
KB_DECK = REPO / "docs/pflotran-knowledge-base/example_deck_157a26f7/pflotran.in"
MANIFEST = T / "case_template/BASE_CASE_MANIFEST.md"
PARAMS = T / "parameters/pflotran_example_param_list.csv"
TARGETS = T / "validation/targets.yaml"
REGISTRY = REPO / "docs/pflotran-knowledge-base/pflotran_output_info_157a26f7.json"
EXPERIMENT_START_H = 806.0          # the example deck's measured hour 0 (BASE_CASE_MANIFEST.md, targets.yaml)
FILE_REF = re.compile(r"[A-Za-z0-9_./-]+\.(?:h5|txt|ss|dat|ugi)\b")


def deck_files(deck: Path) -> set:
    return {Path(m).name for m in FILE_REF.findall(deck.read_text())}


def manifest_files(text: str) -> set:
    section = text.split("## Worked example", 1)[1].split("\n## ", 1)[0]
    return {m for m in re.findall(r"^\| `([^`]+)` \|", section, flags=re.M)}


def rows(path: Path):
    lines = [l for l in path.read_text().splitlines() if l and not l.startswith("#")]
    return list(csv.DictReader(lines))


def check_rows(deck: Path, param_rows) -> list:
    """The rows whose card the deck lacks, or whose default is not the deck's value."""
    from models.pflotran.backend import PFLOTRANBackend as B
    from models.pflotran.parameter_parser import PFLOTRANParameterParser
    params = PFLOTRANParameterParser().parse(deck)
    bad = []
    for r in param_rows:
        name, sub, default = r["name"], r["pft"], float(r["default"])
        addrs = B._resolve_addresses(name, sub, params)
        if not addrs:
            bad.append(f"{name}_{sub}: no card in the deck")
            continue
        vals = {float(params[a].value) for a in addrs}
        log = name in B._LOG10_LEAF_NAMES
        got = {math.log10(v) for v in vals} if log else vals
        tol = 1e-4 if log else 1e-9 * max(1.0, abs(default))
        if any(abs(g - default) > tol for g in got):
            bad.append(f"{name}_{sub}: default {default}, deck {sorted(got)}")
    return bad


# ------------------------------------------------------------------------------ the deck

def test_the_template_deck_is_the_knowledge_base_example_deck():
    assert DECK.read_bytes() == KB_DECK.read_bytes()


# ------------------------------------------------------------------------------ the manifest

def test_the_manifest_lists_exactly_the_files_the_deck_names():
    named = deck_files(DECK)
    assert named == {"pflotran-presteadystate_restart_1-11.h5", "mesh_rotated10_0.025_ugi.h5",
                     "savannah_river.dat", "mesh_ugi_top.ss", "mesh_ugi_east.ss",
                     "rainfall_PERTH_spinup3224h.txt"}
    assert manifest_files(MANIFEST.read_text()) == named


def test_a_manifest_missing_a_file_the_deck_names_is_caught():
    text = MANIFEST.read_text()
    cut = "\n".join(l for l in text.splitlines() if "mesh_ugi_east.ss" not in l)
    assert manifest_files(cut) != deck_files(DECK)


# ------------------------------------------------------------------------------ the parameter list

def test_every_example_row_is_a_card_of_the_deck_at_the_deck_value():
    param_rows = rows(PARAMS)
    assert len(param_rows) == 16
    assert check_rows(DECK, param_rows) == []


def test_a_row_the_deck_does_not_carry_or_a_wrong_default_is_caught():
    param_rows = rows(PARAMS)
    wrong = [dict(param_rows[0], default=str(float(param_rows[0]["default"]) + 1.0)),
             dict(param_rows[0], pft="Unobtainium")]
    assert len(check_rows(DECK, wrong)) == 2


def test_the_adapter_loader_reads_the_example_list():
    spec = importlib.util.spec_from_file_location("_cps", REPO / "scripts/create_adapter_parameter_sample.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    ids, lo, hi = mod.parse_pft_param_list(str(PARAMS))
    assert len(ids) == 16 and ids[0] == "RATE_CONSTANT_Glass_FB"
    assert all(h > l for l, h in zip(lo, hi))


# ------------------------------------------------------------------------------ the targets

def registry_columns() -> set:
    reg = json.loads(REGISTRY.read_text())
    cols = reg.get("columns") or reg.get("variables") or reg
    return set(cols) if isinstance(cols, dict) else {c.get("name") or c.get("header") for c in cols}


def target_problems(targets: dict) -> list:
    cols, bad = registry_columns(), []
    for name, t in targets.items():
        for key in ("variable", "denominator"):
            if t.get(key) and t[key] not in cols:
                bad.append(f"{name}.{key}: {t[key]!r} is not a column of the example deck's output")
        if float(t["window"][0]) < EXPERIMENT_START_H:
            bad.append(f"{name}.window starts at {t['window'][0]}, before the experiment start")
        if "experiment_start_h" not in t:     # else the backend's default clock is used silently
            bad.append(f"{name} declares no experiment_start_h")
    return bad


def test_every_template_target_scores_a_real_column_after_the_experiment_start():
    targets = yaml.safe_load(TARGETS.read_text())["targets"]
    assert set(targets) == {"outflow_Si", "hydrograph"}
    assert target_problems(targets) == []
    assert targets["outflow_Si"]["observed"] is None, "a template carries structure, never a case's value"


def test_a_window_in_measured_hours_or_a_wrong_column_is_caught():
    targets = yaml.safe_load(TARGETS.read_text())["targets"]
    no_start = {k: v for k, v in targets["outflow_Si"].items() if k != "experiment_start_h"}
    broken = {"a": dict(targets["outflow_Si"], window=[0, 768]),
              "b": dict(targets["outflow_Si"], variable="east SiO2 [mol/h]"),
              "c": no_start}
    assert len(target_problems(broken)) == 3


def test_the_TEMPLATE_fallback_targets_are_the_authored_template_targets():
    """`create_use_case.py --seed TEMPLATE` copies this file; it was left with a measured-hours window once."""
    fallback = REPO / "use_cases/TEMPLATE/validation/pflotran_template_targets.yaml"
    assert fallback.read_bytes() == TARGETS.read_bytes()
