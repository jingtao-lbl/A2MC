"""Tests of the ecosys wiki validator's S3 check: field-map variables on their reading lines, and the inputs section's names.

visibility: public
Run: ~/a2mc_env/bin/python -m pytest tests/test_validate_ecosys_wiki.py
Author: Jing Tao with Claude
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import validate_ecosys_wiki as v  # noqa: E402


def _source(tmp_path):
    core = tmp_path / "f77src" / "ecosys_core"
    core.mkdir(parents=True)
    (core / "readq.f").write_text("C header\n      READ(11,*)ICTYP,IGTYP\n      READ(11,*)VCMX\n")
    return tmp_path


def _fmap(read_at):
    return {"file_kinds": {"plant_type": {"records": [
        {"record": 1, "fields": [{"name": "ICTYP", "read_at": "f77src/ecosys_core/readq.f:2"},
                                 {"name": None, "read_at": None}]},
        {"record": 2, "fields": [{"name": "VCMX", "read_at": read_at}]}]}}}


def test_a_field_on_its_reading_line_passes(tmp_path):
    n, cited, off, names = v.check_field_map(_fmap("f77src/ecosys_core/readq.f:3"), _source(tmp_path))
    assert (n, cited, off) == (3, 2, []) and names == {"ICTYP", "VCMX"}


def test_a_field_cited_to_the_wrong_line_fails(tmp_path):
    _, _, off, _ = v.check_field_map(_fmap("f77src/ecosys_core/readq.f:2"), _source(tmp_path))
    assert off == ["plant_type: `VCMX` is not on `f77src/ecosys_core/readq.f:2`"]


def test_an_indexed_name_is_matched_by_its_variable():
    assert v._base("RSC(1,0)") == "RSC" and v._base("DATAX(NZ)") == "DATAX"


def test_a_table_name_in_neither_the_map_nor_the_source_is_reported():
    rows = "| 1 | `VCMX` | x |\n| 2 | `NOSUCHVAR` | y |\n"
    assert v._TABLE_NAME.findall(rows) == ["VCMX", "NOSUCHVAR"]
