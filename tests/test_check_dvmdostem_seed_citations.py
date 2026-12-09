"""Tests for the DVM-DOS-TEM seed-citation checker.

visibility: public

A small checkout in the model's layout and a seed that cites it correctly must pass. Each way a
seed can be wrong must fail its own check: a citation outside its file, to a blank line or to a
file that is not there (S1); a reader citation that resolves and is another parameter's read line
(S2); a parameter, mechanism or output name the model or the seed does not have (S3); an inert
parameter that something still names (S4). The committed seed is checked where the checkout is.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_check_dvmdostem_seed_citations.py -v

Author: Jing Tao with Claude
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

import check_dvmdostem_seed_citations as c  # noqa: E402

READER = """#include "x.h"

void CohortLookup::assignBgcCalpar(std::string & dircmt) {
  std::list<std::string> l = temutil::parse_parameter_file(dircmt, 1, 3);
  temutil::pfll2data_pft(l, cmax);
  temutil::pfll2data_pft(l, nmax);
  temutil::pfll2data(l, kdcrawc);
}

void CohortLookup::assignVegDimension(string &dircmt) {
  temutil::pfll2data_pft(l, sla);
  for (int i = 0; i < 2; i++) {
    temutil::pfll2data_pft(l, frootfrac[i]);
  }
  temutil::pfll2data_pft(l, lai);
}
"""
BGC = "double f() {\n  double gpp = cmax * x;\n\n  return gpp;\n}\n"
TEN = " ".join(["1"] * 10)
SEED = {
    "categories": {"cal": {"mechanisms": ["Photosynthesis"], "key_outputs": ["GPP"]}},
    "mechanisms": {"Photosynthesis": {"description": "GPP is cmax times x [src: src/Bgc.cpp:2]", "code_reference": "src/Bgc.cpp:1-4",
                                      "parameters": ["cmax"], "affects": ["GPP"]}},
    "parameters": {
        "cmax": {"category": "cal", "controls": ["Photosynthesis"], "affects": ["GPP"], "code_location": "src/CohortLookup.cpp:5; src/Bgc.cpp:2"},
        "kdcrawc": {"category": "cal", "controls": [], "affects": [], "code_location": "src/CohortLookup.cpp:7", "inert": True},
    },
    "outputs": {"GPP": {"description": "x", "direct_drivers": ["cmax"], "indirect_drivers": [], "code_location": "src/Bgc.cpp:2"}},
}


@pytest.fixture()
def src(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "CohortLookup.cpp").write_text(READER)
    (tmp_path / "src" / "Bgc.cpp").write_text(BGC)
    (tmp_path / "parameters").mkdir()
    (tmp_path / "parameters" / "cmt_calparbgc.txt").write_text(
        f"// CMT01 // A //\n//names\n{TEN} // cmax:\n{TEN} // nmax:\n0.5 // kdcrawc:\n")
    (tmp_path / "parameters" / "cmt_dimvegetation.txt").write_text(
        f"// CMT01 // A //\n//names\n{TEN} // sla:\n{TEN} // frprod[0]:\n{TEN} // frprod[1]:\n{TEN} // initial_lai:\n")
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "output_spec.csv").write_text("Name,Description\nGPP,x\nVEGC,y\n")
    return tmp_path


def bad(seed, src):
    b = c.check(seed, src)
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
    assert c.citations("see src/A.cpp:10-12, 20 and [src: include/B.h:3]") == [("src/A.cpp", 10, 12), ("src/A.cpp", 20, 20), ("include/B.h", 3, 3)]


def test_the_reader_lines_are_counted_by_position_until_a_loop(src):
    r = c.reader_lines(src)
    assert r["cmt_calparbgc"] == [5, 6, 7] and r["cmt_dimvegetation"] == [11, None, None]


def test_a_correct_seed_passes(src):
    assert bad(SEED, src) == {"S1": [], "S2": [], "S3": [], "S4": []}


@pytest.mark.parametrize("where,value,word", [
    ("mechanisms__Photosynthesis__code_reference", "src/Bgc.cpp:1-40", "outside the file"),
    ("mechanisms__Photosynthesis__description", "x [src: src/Bgc.cpp:3]", "blank line"),
    ("outputs__GPP__code_location", "src/Nowhere.cpp:2", "not in the checkout"),
])
def test_a_citation_that_does_not_resolve_fails(src, where, value, word):
    b = bad(edit(**{where: value}), src)
    assert len(b["S1"]) == 1 and word in b["S1"][0]


def test_a_reader_citation_to_another_parameters_line_fails(src):
    b = bad(edit(parameters__cmax__code_location="src/CohortLookup.cpp:6; src/Bgc.cpp:2"), src)
    assert b["S1"] == [] and len(b["S2"]) == 1 and "is read at src/CohortLookup.cpp:5" in b["S2"][0]
    b = bad(edit(parameters__cmax__code_location="src/Bgc.cpp:2"), src)
    assert "cites no line of src/CohortLookup.cpp" in b["S2"][0]


def test_a_position_after_a_loop_is_counted_as_not_checked(src):
    s = copy.deepcopy(SEED)
    s["parameters"]["initial_lai"] = {"category": "cal", "controls": ["Photosynthesis"], "affects": [], "code_location": "src/CohortLookup.cpp:15"}
    s["mechanisms"]["Photosynthesis"]["parameters"].append("initial_lai")
    b = c.check(s, src)
    assert b["S2"] == [] and "1 read position(s) after a loop" in b["_counts"][0]


def test_names_the_model_or_the_seed_does_not_have_fail(src):
    s = copy.deepcopy(SEED)
    s["parameters"]["nosuch"] = {"category": "cal", "controls": ["Missing_Mechanism"], "affects": ["NOT_AN_OUTPUT"], "code_location": "src/CohortLookup.cpp:5"}
    s["mechanisms"]["Photosynthesis"]["parameters"].append("unlisted")
    s["outputs"]["GPP"]["direct_drivers"].append("alsounlisted")
    text = "\n".join(bad(s, src)["S3"])
    for word in ("`nosuch` is not a label", "`Missing_Mechanism`", "`unlisted`, which is not under parameters", "driver `alsounlisted`", "`NOT_AN_OUTPUT` is not a Name"):
        assert word in text, word


def test_an_inert_parameter_something_names_fails(src):
    s = copy.deepcopy(SEED)
    s["mechanisms"]["Photosynthesis"]["parameters"].append("kdcrawc")
    assert len(bad(s, src)["S4"]) == 1


def test_the_command_line_exits_by_result(src, tmp_path, capsys):
    f = tmp_path / "seed.yaml"
    f.write_text(yaml.safe_dump(SEED))
    assert c.main(["--source", str(src), "--yaml", str(f)]) == 0
    f.write_text(yaml.safe_dump(edit(outputs__GPP__code_location="src/Bgc.cpp:99")))
    assert c.main(["--source", str(src), "--yaml", str(f)]) == 1
    assert c.main(["--source", str(tmp_path / "none"), "--yaml", str(f)]) == 2
    capsys.readouterr()


REAL = Path("/global/cfs/cdirs/m5199/jingtao/dvm-dos-tem")


@pytest.mark.skipif(not (REAL / "src" / "CohortLookup.cpp").is_file(), reason="the model checkout is not on this machine")
def test_the_committed_seed_passes_against_the_checkout():
    seed = yaml.safe_load((REPO / "models" / "dvmdostem" / "curated_seed.yaml").read_text())
    b = bad(seed, REAL)
    assert b == {"S1": [], "S2": [], "S3": [], "S4": []}, {k: v[:3] for k, v in b.items()}
