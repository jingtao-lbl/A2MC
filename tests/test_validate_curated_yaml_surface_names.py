"""The seed validator checks names against every section of a parameter file when the parser offers them.

visibility: public

DVM-DOS-TEM's parameter files hold one block per community type, and a label can be spelled
differently from block to block. Its parser's `parse` returns one community type; `surface_names`
returns every label of every block, and tools/validate_curated_yaml.py adds them to its surface.

It needs the DVM-DOS-TEM adapter, so it skips in a copy of the framework that does not carry it, such
as a project repository given only its own models.

Author: Jing Tao with Claude on Perlmutter
"""
import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

import validate_curated_yaml as v  # noqa: E402

DvmdostemParameterParser = pytest.importorskip(
    "models.dvmdostem.parameter_parser",
    reason="the DVM-DOS-TEM adapter is not in this copy of the framework").DvmdostemParameterParser

TWO_BLOCKS = """// CMT01 // first
//A B C D E F G H I J // names: comments
1 1 1 1 1 1 1 1 1 1 // cmax: rate
0 0 0 0 0 0 0 0 0 0 // nonvasculartype: kind
// CMT02 // second
//A B C D E F G H I J // names: comments
2 2 2 2 2 2 2 2 2 2 // cmax: rate
0 0 0 0 0 0 0 0 0 0 // nonvascular type: kind
"""


class _Spec:
    name = "dvmdostem"
    parameter_parser_class = DvmdostemParameterParser


class _OneSection:
    """A parser with no `surface_names`: the validator must take `parse` alone."""
    def parse(self, path):
        return {"only": object()}


def _folder(tmp_path):
    d = tmp_path / "parameters"
    d.mkdir()
    (d / "cmt_dimvegetation.txt").write_text(TWO_BLOCKS)
    return d


def test_parse_gives_one_community_type_and_surface_names_all(tmp_path, monkeypatch):
    monkeypatch.delenv("A2MC_DVMDOSTEM_CMT", raising=False)
    d = _folder(tmp_path)
    p = DvmdostemParameterParser()
    assert set(p.parse(d)) == {"cmax", "nonvasculartype"}
    assert p.surface_names(d) == ["cmax", "nonvascular type", "nonvasculartype"]


def test_the_validator_surface_holds_a_label_of_another_block(tmp_path, monkeypatch):
    monkeypatch.delenv("A2MC_DVMDOSTEM_CMT", raising=False)
    names = v.parse_parameter_surface(_Spec, _folder(tmp_path))
    assert "nonvascular type" in names and "nonvasculartype" in names


def test_a_name_in_no_block_is_still_reported(tmp_path, monkeypatch):
    """The failing case the check exists for: a seed name no block carries stays an error."""
    monkeypatch.delenv("A2MC_DVMDOSTEM_CMT", raising=False)
    names = v.parse_parameter_surface(_Spec, _folder(tmp_path))
    res = v.validate_parameter_surface({"parameters": {"cmax": {}, "no_such_label": {}}}, names, [Path("x")])
    assert res.status == "FAIL" and len(res.errors) == 1 and "no_such_label" in res.errors[0]


def test_a_parser_without_surface_names_is_unchanged(tmp_path):
    class Spec:
        name = "other"
        parameter_parser_class = _OneSection
    assert v.parse_parameter_surface(Spec, tmp_path) == {"only"}
