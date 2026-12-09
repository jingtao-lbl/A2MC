"""Tests for the ecosys seed-citation checker.

visibility: public

A small checkout in the model's layout, a field map, an output registry and a seed that cites them
correctly must pass. Each way a seed can be wrong must fail its own check: a citation outside its
file, to a blank line or to a file that is not there (S1); a parameter whose code_location
resolves but does not cite the line that reads it (S2); a parameter, mechanism or output name the
model or the seed does not have (S3); an inert parameter that something still names (S4). The
committed seed is checked where the checkout is.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_check_ecosys_seed_citations.py -v

Author: Jing Tao with Claude Code
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO))

import check_ecosys_seed_citations as c  # noqa: E402

READQ = "C     the plant-type reader\n      READ(11,*)VCMX\n      READ(11,*)CHL\n"
STOMATE = "      VCMX0=VCMX*CHL\n      GPP=VCMX0*X\n\n      RETURN\n"
FMAP = {"file_kinds": {
    "plant_type": {"records": [{"record": 1, "fields": [
        {"name": "VCMX", "read_at": "f77src/ecosys_core/readq.f:2"},
        {"name": "CHL", "read_at": "f77src/ecosys_core/readq.f:3"}]}]},
    "soil": {"records": []}, "site": {"records": []}, "topography": {"records": []}}}
REGISTRY = {"tapes": {"plant_daily_carbon": {"columns": [{"name": "GPP"}, {"name": "LAI"}]}}}
SEED = {
    "categories": {"plant_type": {"mechanisms": ["Carboxylation"], "key_outputs": ["GPP"]}},
    "mechanisms": {"Carboxylation": {"description": "GPP from VCMX [src: f77src/ecosys_core/stomate.f:2]",
                                     "code_reference": "f77src/ecosys_core/stomate.f:1-2",
                                     "parameters": ["VCMX"], "affects": ["GPP"]}},
    "parameters": {
        "VCMX": {"category": "plant_type", "controls": ["Carboxylation"], "affects": ["GPP"],
                 "code_location": "f77src/ecosys_core/readq.f:2; f77src/ecosys_core/stomate.f:1"},
        "CHL": {"category": "plant_type", "controls": [], "affects": [], "inert": True,
                "code_location": "f77src/ecosys_core/readq.f:3"},
    },
    "outputs": {"GPP": {"description": "x", "direct_drivers": ["VCMX"], "indirect_drivers": [],
                        "code_location": "f77src/ecosys_core/stomate.f:2"}},
}


@pytest.fixture()
def src(tmp_path):
    core = tmp_path / "f77src" / "ecosys_core"
    core.mkdir(parents=True)
    (core / "readq.f").write_text(READQ)
    (core / "stomate.f").write_text(STOMATE)
    (tmp_path / "f77src" / "ecosys_driver").mkdir()
    (tmp_path / "f77src" / "ecosys_driver" / "main.f").write_text("      PROGRAM MAIN\n")
    return tmp_path


def bad(seed, src):
    b = c.check(seed, src, FMAP, REGISTRY)
    b.pop("_counts")
    return b


def edit(**changes):
    s = copy.deepcopy(SEED)
    for path, value in changes.items():
        node = s
        keys = path.split("__")
        for k in keys[:-1]:
            node = node[k]
        node[keys[-1]] = value
    return s


def test_citations_are_split_into_files_and_line_ranges():
    assert c.citations("see f77src/ecosys_core/a.f:10-12, 20 and [src: f77src/ecosys_core/b.h:3]") == [
        ("f77src/ecosys_core/a.f", 10, 12), ("f77src/ecosys_core/a.f", 20, 20), ("f77src/ecosys_core/b.h", 3, 3)]


def test_a_correct_seed_passes(src):
    assert bad(SEED, src) == {"S1": [], "S2": [], "S3": [], "S4": []}


@pytest.mark.parametrize("where,value,word", [
    ("mechanisms__Carboxylation__code_reference", "f77src/ecosys_core/stomate.f:1-40", "outside the file"),
    ("mechanisms__Carboxylation__description", "x [src: f77src/ecosys_core/stomate.f:3]", "blank line"),
    ("outputs__GPP__code_location", "f77src/ecosys_core/nowhere.f:2", "not in the checkout"),
])
def test_a_citation_that_does_not_resolve_fails(src, where, value, word):
    b = bad(edit(**{where: value}), src)
    assert len(b["S1"]) == 1 and word in b["S1"][0]


def test_a_code_location_that_misses_the_reading_line_fails(src):
    b = bad(edit(parameters__VCMX__code_location="f77src/ecosys_core/readq.f:3; f77src/ecosys_core/stomate.f:1"), src)
    assert b["S1"] == [] and len(b["S2"]) == 1 and "readq.f:2" in b["S2"][0]


def test_names_the_model_or_the_seed_does_not_have_fail(src):
    s = copy.deepcopy(SEED)
    s["parameters"]["NOSUCH"] = {"category": "plant_type", "controls": ["Missing_Mechanism"], "affects": ["NOT_A_COLUMN"]}
    s["mechanisms"]["Carboxylation"]["parameters"].append("UNLISTED")
    s["outputs"]["GPP"]["direct_drivers"].append("ALSOUNLISTED")
    text = "\n".join(bad(s, src)["S3"])
    for word in ("`NOSUCH` is not a field", "`Missing_Mechanism`", "`UNLISTED`, which is not under parameters",
                 "driver `ALSOUNLISTED`", "`NOT_A_COLUMN` is not a column"):
        assert word in text, word


def test_an_inert_parameter_something_names_fails(src):
    s = copy.deepcopy(SEED)
    s["mechanisms"]["Carboxylation"]["parameters"].append("CHL")
    assert len(bad(s, src)["S4"]) == 1


def test_the_command_line_exits_by_result(src, tmp_path, monkeypatch, capsys):
    fmap, reg, f = tmp_path / "fmap.yaml", tmp_path / "registry.yaml", tmp_path / "seed.yaml"
    fmap.write_text(yaml.safe_dump(FMAP))
    reg.write_text(yaml.safe_dump(REGISTRY))
    monkeypatch.setattr("models.ecosys.parameter_parser.FIELD_MAP", fmap)
    monkeypatch.setattr("models.ecosys.output_parser.REGISTRY", reg)
    f.write_text(yaml.safe_dump(SEED))
    assert c.main(["--source", str(src), "--yaml", str(f)]) == 0
    f.write_text(yaml.safe_dump(edit(outputs__GPP__code_location="f77src/ecosys_core/stomate.f:99")))
    assert c.main(["--source", str(src), "--yaml", str(f)]) == 1
    assert c.main(["--source", str(tmp_path / "none"), "--yaml", str(f)]) == 2
    capsys.readouterr()


REAL = Path("/global/cfs/cdirs/m5199/jingtao/ecosys")


@pytest.mark.skipif(not (REAL / c.MARKER).is_file(), reason="the model checkout is not on this machine")
def test_the_committed_seed_passes_against_the_checkout():
    from models.ecosys.output_parser import REGISTRY as REG
    from models.ecosys.parameter_parser import FIELD_MAP
    seed = yaml.safe_load((REPO / "models" / "ecosys" / "curated_seed.yaml").read_text())
    b = c.check(seed, REAL, yaml.safe_load(FIELD_MAP.read_text()), yaml.safe_load(REG.read_text()))
    b.pop("_counts")
    assert b == {"S1": [], "S2": [], "S3": [], "S4": []}, {k: v[:3] for k, v in b.items()}
