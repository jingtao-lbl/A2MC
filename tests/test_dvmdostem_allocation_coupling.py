"""Tests of the coupled allocation write: a sampled root share sets the stem share and the initial carbon.

visibility: public

DVM-DOS-TEM stops at start-up unless each plant type's `cpartl + cpartw + cpartr` is 1 to within
2 machine epsilons and each fraction times the summed `initvegc*` matches its pool to 0.1 percent
(src/CohortLookup.cpp:371-391). `models/dvmdostem/allocation.py` lets a list sample `cpartr` and
derives the rest. These tests hold it to the model's check on the values AS WRITTEN, and each guard
has a negative control: the naive floating-point stem share is shown to fail the check, a root
share written alone is shown to fail it, and the validator is shown to flag a case written without
the coupling.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_dvmdostem_allocation_coupling.py -v

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

importlib.import_module("models.dvmdostem")
from models import registry  # noqa: E402
from models.dvmdostem.allocation import (  # noqa: E402
    block_startup_errors, coupled_allocation_changes, startup_errors)
from models.dvmdostem.parameter_parser import (  # noqa: E402
    DvmdostemParameterParser, format_like, read_blocks, write_values)
from scripts.validate_dvmdostem_ensemble import check_startup, compare_parameters  # noqa: E402

# The CMT05 allocation lines of the DVM-DOS-TEM_Kougarok base, as written there, and a second
# community type the writer must leave alone.
VEG = """// CMT05 // Tussock Tundra //
//Betula     Decid        EGreen       Sedges       Forbs        Lichens      Feather      Sphag        PFT8         PFT9         // pftnames:
0.019        0.066        0.103        0.179        0.060        1.0          1.0          1.0          0.0          0.0          //cpartl:6/20/22TFS_Joy
0.743        0.708        0.547        0.000        0.000        0.0          0.0          0.0          0.0          0.0          //cpartw:6/20/22TFS_Joy
0.238        0.226        0.350        0.821        0.940        0.0          0.0          0.0          0.0          0.0          //cpartr:6/20/22TFS_Joy
12.02        0.349       42.42         32.17        0.165       32.93        57.26        80.55         0.0          0.0          //initvegcl:6/20/22TFS_Joy
462.96       3.716      224.49          0.0         0.0          0.0          0.0          0.0          0.0          0.0          //initvegcw:6/20/22TFS_Joy
147.94       1.188      143.47       147.65         2.599        0.0          0.0          0.0          0.0          0.0          //initvegcr:6/20/22TFS_Joy
// CMT06 // Other //
//A  B  C  D  E  F  G  H  I  J  // names:
0.5 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0   //cpartl:
0.3 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0   //cpartw:
0.2 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0   //cpartr:
5.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0   //initvegcl:
3.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0   //initvegcw:
2.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0   //initvegcr:
"""
CAL = """// CMT05 // Tussock Tundra //
//Betula     Decid        EGreen       Sedges       Forbs        Lichens      Feather      Sphag        PFT8         PFT9         // pftnames:
1.0 2.0 3.0 4.0 5.0 6.0 7.0 8.0 0.0 0.0   //cmax:
"""
REAL_BASE = Path("/global/cfs/cdirs/m4218/jingtao/DVM-DOS-TEM_Kougarok/base/parameters")


@pytest.fixture()
def base(tmp_path, monkeypatch):
    d = tmp_path / "base"
    d.mkdir()
    (d / "cmt_bgcvegetation.txt").write_text(VEG)
    (d / "cmt_calparbgc.txt").write_text(CAL)
    monkeypatch.setenv("A2MC_DVMDOSTEM_CMT", "5")
    return d


def block(path, cmt=5):
    return DvmdostemParameterParser().parse(path, cmt=cmt)


def test_the_base_passes_the_models_check(base):
    assert block_startup_errors(block(base)) == []


def test_a_root_share_sets_the_stem_share_and_the_three_pools(base):
    p = block(base)
    out = coupled_allocation_changes(p, {("cpartr", 0): 0.4})
    assert out[("cpartr", 0)] == 0.4
    assert out[("cpartw", 0)] == pytest.approx(1 - 0.019 - 0.4, abs=1e-15)
    total = 12.02 + 462.96 + 147.94
    assert sum(out[(n, 0)] for n in ("initvegcl", "initvegcw", "initvegcr")) == pytest.approx(total, rel=1e-12)
    assert out[("initvegcl", 0)] == pytest.approx(total * 0.019, rel=1e-12)   # the leaf share is held
    assert ("cpartl", 0) not in out
    assert not any(k[1] == 1 for k in out)                                  # another plant type untouched


def test_a_small_root_share_is_printed_so_that_the_sum_holds(base):
    """The reason the arithmetic is decimal. NEGATIVE CONTROL: a stem share computed in floating
    point and printed to the file's 8 significant digits fails the model's 4.4e-16 sum test."""
    p = block(base)
    r = 0.0612345678
    naive_w = float(format_like("0.743", 1 - 0.019 - r))
    naive_r = float(format_like("0.238", r))
    assert startup_errors((0.019, naive_w, naive_r), (12.02, 462.96, 147.94))[0].startswith("cpart adds to")

    out = coupled_allocation_changes(p, {("cpartr", 0): r})
    assert out[("cpartr", 0)] == 0.06123457                                 # rounded to 8 decimal places
    w = float(format_like("0.743", out[("cpartw", 0)]))
    assert w == out[("cpartw", 0)] == 0.91976543                            # printed without rounding
    assert 0.019 + w + float(format_like("0.238", out[("cpartr", 0)])) == pytest.approx(1.0, abs=4.5e-16)


@pytest.mark.parametrize("changes, message", [
    ({("cpartl", 0): 0.1}, "cpartl is not sampled"),
    ({("cpartw", 0): 0.5}, "cpartw is not sampled"),
    ({("cpartr", 0): 0.3, ("initvegcl", 0): 10.0}, "set from cpartr"),
    ({("cpartr", 3): 0.5}, "no stem share"),                                # Sedges: cpartw 0
    ({("cpartr", 5): 0.5}, "no stem share"),                                # Lichens: all to leaf
    ({("cpartr", 0): 0.981}, "leaves a stem share"),
    ({("cpartr", None): 0.3}, "one value per plant type"),
])
def test_what_cannot_be_written_is_refused(base, changes, message):
    with pytest.raises(ValueError, match=message):
        coupled_allocation_changes(block(base), changes)


def test_other_edits_pass_through_unchanged(base):
    assert coupled_allocation_changes(block(base), {("cmax", 2): 9.5}) == {("cmax", 2): 9.5}


def test_the_writer_applies_the_coupling_and_touches_nothing_else(base, tmp_path):
    be = registry.get_model("dvmdostem")
    out = tmp_path / "case" / "parameters"
    be.write_parameter_file(base, {"cpartr_1": 0.11, "cpartr_3": 0.6, "cmax_2": 2.5}, out)
    p = block(out)
    assert block_startup_errors(p) == []
    assert p["cpartr"].values[0] == 0.11 and p["cpartw"].values[0] == pytest.approx(0.871, abs=1e-15)
    assert p["cpartr"].values[2] == 0.6 and p["cpartw"].values[2] == pytest.approx(0.297, abs=1e-15)
    assert p["cpartl"].values[:3] == [0.019, 0.066, 0.103]
    assert p["cmax"].values[1] == 2.5
    for n in ("cpartw", "cpartr", "initvegcl", "initvegcw", "initvegcr"):
        assert p[n].values[1] == block(base)[n].values[1]                   # Decid untouched
    b_lines, c_lines = (base / "cmt_bgcvegetation.txt").read_text().split("\n"), (out / "cmt_bgcvegetation.txt").read_text().split("\n")
    changed = [i for i, (a, b) in enumerate(zip(b_lines, c_lines)) if a != b]
    assert len(b_lines) == len(c_lines)
    assert changed == [3, 4, 5, 6, 7]                                       # CMT05's five lines, CMT06 untouched


def test_the_validator_expects_the_coupled_values(base, tmp_path, monkeypatch):
    """NEGATIVE CONTROLS: the matrix value alone does not describe a coupled case (check 3 flags the
    stem share), and a root share written alone fails the start-up check (check 8)."""
    be = registry.get_model("dvmdostem")
    case = tmp_path / "case"
    be.write_parameter_file(base, {"cpartr_1": 0.11}, case / "parameters")
    by_name = {p.name: p for f in sorted(base.glob("cmt_*.txt")) for p in read_blocks(f)[5]["params"]}
    coupled = coupled_allocation_changes(by_name, {("cpartr", 0): 0.11})
    expected = {(by_name[n].file, n, c): v for (n, c), v in coupled.items()}
    assert compare_parameters(base, case, 5, expected, 1e-7) == []
    assert check_startup(case, 5) == []

    alone = {("cmt_bgcvegetation.txt", "cpartr", 0): 0.11}
    assert any("cpartw" in m for m in compare_parameters(base, case, 5, alone, 1e-7))

    broken = tmp_path / "broken" / "parameters"
    broken.mkdir(parents=True)
    write_values(base / "cmt_bgcvegetation.txt", 5, {("cpartr", 0): 0.11}, broken / "cmt_bgcvegetation.txt")
    (broken / "cmt_calparbgc.txt").write_text(CAL)
    assert any("cpart adds to" in m for m in check_startup(broken.parent, 5))


@pytest.mark.skipif(not REAL_BASE.is_dir(), reason="the DVM-DOS-TEM_Kougarok base workspace is not on this machine")
def test_the_kougarok_base_at_the_list_bounds(tmp_path, monkeypatch):
    """The three shrubs' root shares at the bounds the rebuilt list uses: half the base value, and the
    smaller of three times it and 90 percent of what the leaf share leaves."""
    monkeypatch.setenv("A2MC_DVMDOSTEM_CMT", "5")
    p = block(REAL_BASE)
    assert block_startup_errors(p) == []
    be = registry.get_model("dvmdostem")
    for which in ("lower", "upper"):
        mods = {}
        for col in range(3):
            l, r = p["cpartl"].values[col], p["cpartr"].values[col]
            mods[f"cpartr_{col + 1}"] = 0.5 * r if which == "lower" else min(3 * r, 0.9 * (1 - l))
        out = tmp_path / which
        be.write_parameter_file(REAL_BASE, mods, out)
        assert block_startup_errors(block(out)) == [], which


def _stage_template():
    spec = importlib.util.spec_from_file_location(
        "stage_variants_from_base", REPO / "use_cases" / "DVM-DOS-TEM_template" / "scripts" / "stage_variants_from_base.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_staging_template_expects_the_coupled_edits(base, tmp_path):
    """The model's staging template reads each staged variant back and refuses any parameter line the design
    does not explain. Its expected set comes from the writer's own function, so a sampled root share brings
    the stem share and the three pools and nothing else. NEGATIVE CONTROL: the lines the writer actually
    changes include `cpartw`, which the design alone (the check before this fix) does not name."""
    st = _stage_template()
    edits = {"cpartr_1": 0.11, "cmax_2": 2.5}
    expected = st.coupled_edits(block(base), edits)
    assert set(expected) == {"cpartr_1", "cpartw_1", "initvegcl_1", "initvegcw_1", "initvegcr_1", "cmax_2"}
    assert expected["cpartw_1"] == pytest.approx(0.871, abs=1e-15)
    assert st.coupled_edits(block(base), {"cmax_2": 2.5}) == {"cmax_2": 2.5}

    be = registry.get_model("dvmdostem")
    out = tmp_path / "case" / "parameters"
    be.write_parameter_file(base, edits, out)
    b, c = read_blocks(base / "cmt_bgcvegetation.txt")[5], read_blocks(out / "cmt_bgcvegetation.txt")[5]
    changed = {pb.name for pb, pc in zip(b["params"], c["params"]) if pb.tokens != pc.tokens}
    named_by = lambda ids: {cid.rpartition("_")[0] for cid in ids}
    assert changed <= named_by(expected)
    assert not changed <= named_by(edits)                                   # the old check would refuse it
    got = block(out)
    for cid, want in expected.items():
        assert st.read_value(got, cid) == pytest.approx(want, rel=1e-6)
