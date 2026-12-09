"""Tests of the ecosys parameter parser and in-place writer on the model's own sample input files.

visibility: public
Run: ~/a2mc_env/bin/python -m pytest tests/test_ecosys_parameter_files.py
Author: Jing Tao with Claude
"""
from pathlib import Path

import pytest

from models.ecosys.parameter_parser import EcosysParameterParser, read_list_directed, write_values

FIX = Path(__file__).resolve().parents[1] / "models" / "ecosys" / "tests" / "fixtures"
PLANT, SOIL = FIX / "ndlf62", FIX / "s022852"


def test_plant_type_file_reads_all_101_values_of_16_records():
    p = EcosysParameterParser().parse(PLANT)
    assert len(p) == 101
    assert {q.record for q in p.values()} == set(range(1, 17))
    assert p["ICTYP"].kind == "plant_type" and p["ICTYP"].type == "integer"


@pytest.mark.parametrize("f", [PLANT, SOIL])
def test_unedited_write_is_byte_identical(tmp_path, f):
    out = tmp_path / f.name
    write_values(f, {}, out)
    assert out.read_bytes() == f.read_bytes()


def test_an_edit_changes_only_its_own_characters(tmp_path):
    out = tmp_path / "ndlf62"
    before = EcosysParameterParser().parse(PLANT)["INTYP"].value
    write_values(PLANT, {"INTYP": before + 1}, out)
    a, b = PLANT.read_text().splitlines(), out.read_text().splitlines()
    changed = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
    assert changed == [0] and len(a) == len(b)
    assert EcosysParameterParser().parse(out)["INTYP"].value == before + 1
    others = {k: v.values for k, v in EcosysParameterParser().parse(PLANT).items() if k != "INTYP"}
    assert others == {k: v.values for k, v in EcosysParameterParser().parse(out).items() if k != "INTYP"}


def test_an_integer_slot_refuses_a_fraction(tmp_path):
    with pytest.raises(ValueError, match="integer"):
        write_values(PLANT, {"INTYP": 2.5}, tmp_path / "bad")


def test_the_extra_value_on_record_9_is_left_unread_and_kept(tmp_path):
    p = EcosysParameterParser().parse(PLANT)
    rec9 = [q for q in p.values() if q.record == 9]
    assert len(rec9) == 8
    line = rec9[0].tokens[0].line
    assert len(PLANT.read_text().splitlines()[line].replace(",", " ").split()) == 9


def test_soil_reads_one_value_per_layer_from_the_header_count():
    s = EcosysParameterParser().parse(SOIL)
    n = int(s["NJ"].value) + int(s["NL1"].value) - int(s["NUI"].value) + 1
    assert s["CDPTH"].per_layer and len(s["CDPTH"].values) == n
    assert s["CDPTH"].values == sorted(s["CDPTH"].values)


def test_a_per_layer_edit_must_name_its_layer(tmp_path):
    with pytest.raises(ValueError, match="layer"):
        write_values(SOIL, {"CDPTH": 0.02}, tmp_path / "s")
    write_values(SOIL, {"CDPTH_L1": 0.02}, tmp_path / "s")
    assert EcosysParameterParser().parse(tmp_path / "s")["CDPTH"].values[0] == 0.02


def test_a_read_continues_onto_the_next_line_when_short():
    toks, nxt = read_list_directed(["1 2", "3 4 5", "6"], [3, 1])
    assert [t.text for t in toks[0]] == ["1", "2", "3"] and [t.text for t in toks[1]] == ["6"] and nxt == 3


def test_a_truncated_file_is_refused(tmp_path):
    short = tmp_path / "short"
    short.write_text("\n".join(PLANT.read_text().splitlines()[:5]) + "\n")
    with pytest.raises(ValueError, match="ends after"):
        EcosysParameterParser().parse(short, kind="plant_type")


SITE, TOPO = FIX / "st022852", FIX / "tp022852"


@pytest.mark.parametrize("f", [SITE, TOPO])
def test_site_and_topography_unedited_write_is_byte_identical(tmp_path, f):
    out = tmp_path / f.name
    write_values(f, {}, out)
    assert out.read_bytes() == f.read_bytes()


def test_site_file_reads_four_fixed_records_and_the_grid_widths():
    p = EcosysParameterParser().parse(SITE)
    assert len(p) == 32 and {q.kind for q in p.values()} == {"site"}
    assert p["ALATG"].value == 69.1 and p["IDTBLG"].record == 1 and p["RCHGDG"].record == 4
    assert p["DHI(NX)"].per_layer and p["DHI(NX)"].values == [1.0] and p["DVI(NY)"].values == [1.0]


def _transect_topography(tmp_path):
    f = tmp_path / "tptest"
    f.write_text("1 1 1 1 90.0 0.243 0.0 0.0\nsoila\n2 1 2 1 90.0 8.632 0.0 0.0\nsoilb\n"
                 "3 1 3 1 90.0 0.482 0.0 0.0\nsoilb\n")
    return f


def test_topography_reads_one_value_per_block(tmp_path):
    p = EcosysParameterParser().parse(_transect_topography(tmp_path))
    assert len(p) == 9 and p["SL0"].values == [0.243, 8.632, 0.482] and p["NH1"].values == [1.0, 2.0, 3.0]
    assert [t.text for t in p["DATA(7)"].tokens] == ["soila", "soilb", "soilb"] and p["DATA(7)"].type == "text"


def test_a_block_edit_changes_only_its_own_characters(tmp_path):
    f = _transect_topography(tmp_path)
    out = tmp_path / "tpout"
    write_values(f, {"SL0_L2": 5.0}, out)
    a, b = f.read_text().splitlines(), out.read_text().splitlines()
    assert [i for i, (x, y) in enumerate(zip(a, b)) if x != y] == [2] and b[2] == "2 1 2 1 90.0 5. 0.0 0.0"
    assert EcosysParameterParser().parse(out)["SL0"].values == [0.243, 5.0, 0.482]


def test_a_file_name_is_not_written_as_a_number(tmp_path):
    with pytest.raises(ValueError, match="text field"):
        write_values(_transect_topography(tmp_path), {"DATA(7)_L1": 1.0}, tmp_path / "x")


def test_a_file_of_no_known_kind_is_refused(tmp_path):
    f = tmp_path / "unknown"
    f.write_text("1 2 3\n4 5\n")
    with pytest.raises(ValueError, match="cannot tell the file kind"):
        EcosysParameterParser().parse(f)
