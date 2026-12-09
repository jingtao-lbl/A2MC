"""Tests for the DVM-DOS-TEM output registry: its parser and the script that extracts it.

visibility: public

The registry is the model's own table of output variables. The tests hold the parser to the
table's cell meanings (invalid, available, on, forced), the extractor to writing a file the
parser reads back unchanged, and the run check to FAILING when a run holds a file the registry
cannot explain: an unknown variable, a time step the table calls invalid, a dimension it does not
list. The committed registry is checked as it is.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_dvmdostem_output_registry.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from models.dvmdostem.output_parser import DvmdostemOutputParser, read_output_spec  # noqa: E402
from scripts import extract_dvmdostem_outputs as ex  # noqa: E402

CSV = """Name,Description,Units,Yearly,Monthly,Daily,PFT,Compartments,Layers,Data Type,Placeholder
ALD,Soil active layer depth,m,,invalid,invalid,invalid,invalid,invalid,double,
GPP,Gross primary productivity,g/m2/time,y,,invalid,p,,invalid,double,
TLAYER,Temperature by layer,degree_C,,m,invalid,invalid,invalid,forced,double,
"""


@pytest.fixture()
def checkout(tmp_path):
    c = tmp_path / "model"
    (c / "config").mkdir(parents=True)
    (c / "config" / "output_spec.csv").write_text(CSV)
    for cmd in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x"]):
        subprocess.run(["git", "-C", str(c), *cmd], check=True)
    return c


def test_a_cell_is_invalid_available_on_or_forced(tmp_path):
    f = tmp_path / "o.csv"
    f.write_text(CSV)
    d = read_output_spec(f)
    assert d["GPP"].states == {"Yearly": "on", "Monthly": "available", "Daily": "invalid", "PFT": "on",
                               "Compartments": "available", "Layers": "invalid"}
    assert d["ALD"].time_steps == ["yearly"] and d["ALD"].dimension_level == "site" and d["ALD"].dimensions == ["time", "y", "x"]
    assert d["GPP"].dimensions == ["time", "pftpart", "pft", "y", "x"] and d["GPP"].dimension_level == "pft_compartment"
    assert d["TLAYER"].states["Layers"] == "forced" and d["TLAYER"].dimension_level == "layer"
    assert d["GPP"].category == "carbon_flux" and d["ALD"].category == "thermal"


def test_a_file_name_is_refused_for_a_time_step_or_stage_the_variable_does_not_have(tmp_path):
    f = tmp_path / "o.csv"
    f.write_text(CSV)
    d = read_output_spec(f)
    assert d["GPP"].file_name("monthly", "tr") == "GPP_monthly_tr.nc"
    with pytest.raises(ValueError):
        d["ALD"].file_name("monthly", "eq")
    with pytest.raises(ValueError):
        d["GPP"].file_name("yearly", "xx")


def test_the_extractor_writes_what_the_parser_reads_back(checkout, tmp_path):
    out = tmp_path / "reg.json"
    assert ex.main(["--checkout", str(checkout), "--out", str(out), "--today", "2026-01-01"]) == 0
    doc = json.loads(out.read_text())
    assert doc["n_variables"] == 3 and doc["model"] == "dvmdostem" and len(doc["model_commit"]) == 40
    back = DvmdostemOutputParser().parse(out)
    direct = read_output_spec(checkout / "config" / "output_spec.csv")
    assert {k: v.to_dict() for k, v in back.items()} == {k: v.to_dict() for k, v in direct.items()}


def _nc(path, name, dims):
    import netCDF4 as nc
    path.parent.mkdir(parents=True, exist_ok=True)
    with nc.Dataset(path, "w") as d:
        for x in dims:
            d.createDimension(x, 2)
        d.createVariable(name, "f8", tuple(dims))


def test_the_run_check_passes_a_run_the_table_explains_and_fails_one_it_does_not(checkout, tmp_path):
    reg = ex.build_registry(checkout, "c" * 40, "2026-01-01")
    run = tmp_path / "run"
    _nc(run / "output" / "GPP_yearly_eq.nc", "GPP", ["time", "pft", "y", "x"])
    _nc(run / "output" / "ALD_yearly_eq.nc", "ALD", ["time", "y", "x"])
    assert ex.check_run(reg, run) == []
    assert ex.main(["--checkout", str(checkout), "--out", str(tmp_path / "r.json"), "--check-run", str(run)]) == 0

    _nc(run / "output" / "NOSUCH_yearly_eq.nc", "NOSUCH", ["time", "y", "x"])
    _nc(run / "output" / "ALD_monthly_eq.nc", "ALD", ["time", "y", "x"])            # the table says invalid
    _nc(run / "output" / "TLAYER_monthly_tr.nc", "TLAYER", ["time", "pft", "y", "x"])  # not by plant type
    problems = ex.check_run(reg, run)
    assert len(problems) == 3 and any("NOSUCH" in p for p in problems)
    assert any("cannot be written monthly" in p for p in problems) and any("dimensions" in p for p in problems)
    out = tmp_path / "not_written.json"
    assert ex.main(["--checkout", str(checkout), "--out", str(out), "--check-run", str(run)]) == 1
    assert not out.exists()
    assert ex.check_run(reg, tmp_path / "empty")                                    # no output at all is a problem


def test_the_committed_registry_reads_and_every_variable_has_a_category():
    regs = sorted((REPO / "docs" / "dvmdostem-knowledge-base").glob("dvmdostem_output_info_*.json"))
    assert regs, "no committed registry"
    d = DvmdostemOutputParser().parse(regs[-1])
    assert len(d) > 100 and not [v.name for v in d.values() if not v.category]
    assert d["VEGC"].dimension_level == "pft_compartment" and "yearly" in d["GPP"].time_steps
