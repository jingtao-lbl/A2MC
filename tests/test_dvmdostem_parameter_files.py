"""Tests for the DVM-DOS-TEM parameter-file parser and in-place writer.

visibility: public

The model reads a community-type block BY POSITION, so the writer's contract is that a changed
file differs from the original in the one value asked for and in nothing else: no line added,
removed or reordered, the other values and the comment untouched, the other community types
untouched. The tests hold it to that on a synthetic file in the model's format, and refuse what
must be refused: an unknown name, an unknown community type, a column outside the line, a
per-plant-type parameter written without its column.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_dvmdostem_parameter_files.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from models.dvmdostem.parameter_parser import (  # noqa: E402
    DvmdostemParameterParser, format_like, read_blocks, split_data_line, write_values)

BLOCK = """// a parameter file
//===========================================================
// CMT{n:02d} // {title} // a note
// Multiple comment lines are allowed.
//Shrub      Sedge       Moss         PFT3         PFT4         PFT5         PFT6         PFT7         PFT8         PFT9         // names: comments
{a}       300.00      1710.00       510.00       108.0        88.0      285.0        0.0      0.0     0.0       //cmax:
 0.00001     0.00001      0.00001      0.0258       0.009       0.14       0.0278     0.0      0.0     0.0       //cfall(0):leaf
-8.06e-05   -8.06e-05    -8.06e-05    -8.06e-05    -8.06e-05   -8.06e-05  -8.06e-05   0.0      0.0     0.0       //kra:coeff(0)inmaintenanceresp.
0.45        //micbnup:parameterforsoilmicrobialimmobializationofN
0.00025    //kdcsomcr:
"""


@pytest.fixture()
def pdir(tmp_path):
    d = tmp_path / "parameters"
    d.mkdir()
    (d / "cmt_calparbgc.txt").write_text(BLOCK.format(n=1, title="Black Spruce", a="395.65 ")
                                         + BLOCK.format(n=20, title="Shrub Tundra", a="2470.00")[len("// a parameter file\n"):])
    (d / "cmt_bgcsoil.txt").write_text("// CMT01 // Black Spruce //\n2.0   // rhq10: comment\n"
                                       "// CMT20 // Shrub Tundra //\n2.5   // rhq10: comment\n0.1 // cmax:\n")
    return d


def test_a_data_line_is_values_then_a_name_and_a_comment():
    assert split_data_line("1.0 2.0  // cfall(0):leaf") == (["1.0", "2.0"], "cfall(0)", "leaf")
    assert split_data_line("0.45 //micbnup:x:y")[1:] == ("micbnup", "x:y")
    assert split_data_line("// CMT20 // name") is None and split_data_line("") is None
    assert split_data_line("Shrub Sedge // names") is None


def test_blocks_are_read_per_community_type_in_file_order(pdir):
    b = read_blocks(pdir / "cmt_calparbgc.txt")
    assert sorted(b) == [1, 20] and b[20]["name"] == "Shrub Tundra"
    assert [p.name for p in b[20]["params"]] == ["cmax", "cfall(0)", "kra", "micbnup", "kdcsomcr"]
    assert [p.position for p in b[20]["params"]] == [0, 1, 2, 3, 4]
    assert b[20]["pft_names"][:3] == ["Shrub", "Sedge", "Moss"] and len(b[20]["pft_names"]) == 10
    cmax = b[20]["params"][0]
    assert cmax.kind == "pft" and cmax.values[0] == 2470.0 and b[1]["params"][0].values[0] == 395.65
    assert b[20]["params"][3].kind == "scalar" and b[20]["params"][2].values[0] == -8.06e-05


def test_parse_takes_a_directory_one_community_type_and_qualifies_a_shared_name(pdir, monkeypatch):
    ps = DvmdostemParameterParser()
    d = ps.parse(pdir, cmt=20)
    assert ps.ambiguous == ["cmax"] and set(d) == {"cmt_calparbgc:cmax", "cmt_bgcsoil:cmax", "cfall(0)", "kra",
                                                   "micbnup", "kdcsomcr", "rhq10"}
    assert d["rhq10"].values == [2.5] and d["rhq10"].category == "soil_bgc" and d["kra"].is_calibratable
    assert d["cfall(0)"].comment == "leaf" and d["micbnup"].default == 0.45
    monkeypatch.setenv("A2MC_DVMDOSTEM_CMT", "1")
    assert DvmdostemParameterParser().parse(pdir)["rhq10"].values == [2.0]
    monkeypatch.delenv("A2MC_DVMDOSTEM_CMT")
    assert DvmdostemParameterParser().parse(pdir / "cmt_bgcsoil.txt")["rhq10"].values == [2.0]   # the first block
    with pytest.raises(KeyError):
        DvmdostemParameterParser().parse(pdir, cmt=99)


def _diff(a: str, b: str):
    la, lb = a.split("\n"), b.split("\n")
    assert len(la) == len(lb), "a line was added or removed"
    return [(i, x, y) for i, (x, y) in enumerate(zip(la, lb)) if x != y]


def test_the_writer_changes_the_one_value_and_nothing_else(pdir, tmp_path):
    src = pdir / "cmt_calparbgc.txt"
    out = tmp_path / "out" / "cmt_calparbgc.txt"
    done = write_values(src, 20, {("cmax", 2): 1234.5, ("micbnup", None): 0.6, ("kra", 0): -9.1e-05}, out)
    assert len(done) == 3
    changed = _diff(src.read_text(), out.read_text())
    assert len(changed) == 3                                   # three lines, all in block 20
    new = read_blocks(out)
    old = read_blocks(src)
    assert [p.values for p in new[1]["params"]] == [p.values for p in old[1]["params"]]
    assert [(p.name, p.position, p.comment) for p in new[20]["params"]] == \
           [(p.name, p.position, p.comment) for p in old[20]["params"]]
    got = {p.name: p.values for p in new[20]["params"]}
    want = {p.name: list(p.values) for p in old[20]["params"]}
    want["cmax"][2], want["micbnup"][0], want["kra"][0] = 1234.5, 0.6, -9.1e-05
    assert got == want
    for _i, a, b in changed:
        assert a.partition("//")[2] == b.partition("//")[2]    # the label is untouched


def test_a_value_wider_than_its_column_still_parses_and_keeps_its_neighbours(pdir, tmp_path):
    out = tmp_path / "o.txt"
    write_values(pdir / "cmt_calparbgc.txt", 20, {("micbnup", None): 0.123456789012, ("cmax", 9): 123456.789}, out)
    p = {x.name: x for x in read_blocks(out)[20]["params"]}
    assert p["micbnup"].values == [pytest.approx(0.123456789012, rel=1e-7)] and p["micbnup"].comment.startswith("parameter")
    assert p["cmax"].values[9] == pytest.approx(123456.789, rel=1e-7) and p["cmax"].values[:2] == [2470.0, 300.0]
    assert len(p["cmax"].values) == 10


@pytest.mark.parametrize("value", [0.0, 1.0, 3.0, 0.00012345678, 2.5e-06, -8.06e-05, 12345678.9, 0.1 + 0.2])
def test_a_written_value_reads_back_to_seven_digits(value):
    s = format_like("1.0", value)
    assert float(s) == pytest.approx(value, rel=1e-7, abs=0) and (("." in s) or ("e" in s))


def test_what_must_be_refused_is_refused(pdir, tmp_path):
    src, out = pdir / "cmt_calparbgc.txt", tmp_path / "o.txt"
    with pytest.raises(KeyError):
        write_values(src, 20, {("no_such_name", None): 1.0}, out)
    with pytest.raises(KeyError):
        write_values(src, 99, {("cmax", 0): 1.0}, out)
    with pytest.raises(IndexError):
        write_values(src, 20, {("cmax", 10): 1.0}, out)
    with pytest.raises(ValueError):
        write_values(src, 20, {("cmax", None): 1.0}, out)       # ten values and no column given
    assert not out.exists()


REAL = Path("/global/cfs/cdirs/m5199/jingtao/dvm-dos-tem/parameters")


@pytest.mark.skipif(not REAL.is_dir(), reason="the model checkout is not on this machine")
def test_the_models_own_files_parse_with_one_shape_per_file():
    """Every community-type block of a file has the same number of data lines: the fixed count
    the model's reader pops. And a name is unique within the community type."""
    for f in sorted(REAL.glob("cmt_*.txt")):
        blocks = read_blocks(f)
        assert len(blocks) >= 30 and len({len(b["params"]) for b in blocks.values()}) == 1, f.name
        assert all(p.name for b in blocks.values() for p in b["params"]), f.name
    ps = DvmdostemParameterParser()
    d = ps.parse(REAL, cmt=20)
    assert ps.ambiguous == [] and len(d) > 150 and d["cmax"].kind == "pft" and d["kdcrawc"].kind == "scalar"
