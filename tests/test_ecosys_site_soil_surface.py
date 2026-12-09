"""Tests for the ecosys deck's site and soil addresses: what the writer writes, the reader reads and the validator checks.

visibility: public

A two-cell deck built from the committed fixtures (the model's own sample site, soil and plant-type
files): the site file, a topography naming two soil files `soila` and `soilb` (the second with its
own bulk densities), and one plant slot. Each test states a behaviour whose opposite it would
catch: a site value written into another record; a factor over the soil file's -1 "unknown"
sentinel; two ids writing one value; `all` missing one of the soil files; an absolute read of
layers that differ; a plant write that is no longer byte-identical to the plain plant writer; a
soil file named `all`; a file losing its line endings; a materialized case holding a second, nested
copy of the deck; and the ensemble validator passing a correct case and failing a tampered one.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_ecosys_site_soil_surface.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import importlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

importlib.import_module("models.ecosys")
from models import registry  # noqa: E402
from models.ecosys.backend import resolve_address  # noqa: E402
from models.ecosys.parameter_parser import EcosysParameterParser, write_values  # noqa: E402

FIX = REPO / "models" / "ecosys" / "tests" / "fixtures"
SCENE = ["w1950", "o1950", "NO", "pm"] + ["NO"] * 5 + ["dc"] + ["NO"] * 4
SOILB_BKDSI = {"BKDSI_L1": 1.3, "BKDSI_L2": 1.3}       # soilb differs from soila in its top two layers


def make_deck(base: Path, soil_names=("soila", "soilb")) -> Path:
    base.mkdir(parents=True)
    (base / "runscript").write_text("\n".join(["1 1 2 1 0", "site", "topo", "1 1", "1 1"] + SCENE + ["0 0", ""]))
    site = FIX.joinpath("st022852").read_text().split("\n")
    site[4] = "10.0 20.0"                                # two columns
    (base / "site").write_text("\n".join(site))
    (base / "topo").write_text(f"1 1 1 1 270.0 2.0 0.01 0.0\n{soil_names[0]}\n2 1 2 1 270.0 5.0 0.01 0.0\n{soil_names[1]}\n")
    for s in soil_names:
        shutil.copy(FIX / "s022852", base / s)
    write_values(base / soil_names[1], SOILB_BKDSI, base / soil_names[1], kind="soil")
    shutil.copy(FIX / "ndlf62", base / "ptya")
    (base / "pm").write_text("1 1 2 1 1\nptya plnta\n")
    (base / "o1950").write_text("01011950 31121950\n")
    for f in ("w1950", "plnta"):
        (base / f).write_text("x\n")
    (base / "dc").write_text("\n".join(["0101", "3112"] + ["YES" if k == 1 else "NO" for k in range(1, 101)]) + "\n")
    return base


@pytest.fixture()
def deck(tmp_path, monkeypatch):
    monkeypatch.setenv("A2MC_ECOSYS_RUNSCRIPT", "runscript")
    return make_deck(tmp_path / "base")


@pytest.fixture()
def be():
    return registry.get_model("ecosys")


def lines(p: Path):
    return p.read_text().replace("\r", "").split("\n")


def soil(p: Path, name: str):
    return EcosysParameterParser().parse(p, kind="soil")[name].values


# ---- site ----

def test_a_site_value_lands_in_its_own_record_and_nothing_else_moves(deck, be, tmp_path):
    out = tmp_path / "case"
    be.write_parameter_file(deck, {"DTBLIG": 1.25, "RCHGDG": 0.5}, out)
    before, after = lines(deck / "site"), lines(out / "site")
    assert after[2].split()[4] == "1.25" and after[3].split()[12] == "0.5"     # record 3 value 5, record 4 value 13
    changed = [i for i, (x, y) in enumerate(zip(before, after)) if x != y]
    assert changed == [2, 3]                                                     # no other record touched
    assert [t for k, t in enumerate(after[2].split()) if k != 4] == [t for k, t in enumerate(before[2].split()) if k != 4]
    assert be.read_list_value(out, "DTBLIG") == 1.25 and be.read_list_value(out, "DTBLIG", "secondary") == 1.25
    assert be.read_list_value(deck, "DTBLIG") == 3.0                             # the base is untouched


def test_a_flag_a_vector_or_a_wrong_surface_is_refused(deck, be):
    for cid, match in (("IDTBLG", "integer"), ("DHI(NX)", "vector")):
        with pytest.raises(ValueError, match=match):
            be.read_list_value(deck, cid)
    with pytest.raises(ValueError, match="soil ids only"):
        be.read_list_value(deck, "DTBLIG", "tertiary")
    with pytest.raises(KeyError):
        be.read_list_value(deck, "NOT_A_SITE_FIELD")


# ---- soil ----

def test_a_soil_range_writes_those_layers_of_that_file_only(deck, be, tmp_path):
    out = tmp_path / "case"
    be.write_parameter_file(deck, {"BKDSI_soila_L2-3": 0.9}, out)
    a0, a1 = soil(deck / "soila", "BKDSI"), soil(out / "soila", "BKDSI")
    assert a1[1] == a1[2] == 0.9 and a1[0] == a0[0] and a1[3:] == a0[3:]
    assert (out / "soilb").read_bytes() == (deck / "soilb").read_bytes()
    assert be.read_list_value(out, "BKDSI_soila_L2-3", "tertiary") == 0.9


def test_all_scales_every_soil_file_from_its_own_base_values(deck, be, tmp_path):
    out = tmp_path / "case"
    be.write_parameter_file(deck, {"BKDSI_all_L1_x": 1.5}, out)
    for f in ("soila", "soilb"):
        assert soil(out / f, "BKDSI")[0] == pytest.approx(1.5 * soil(deck / f, "BKDSI")[0])
        assert soil(out / f, "BKDSI")[1:] == soil(deck / f, "BKDSI")[1:]
    assert soil(out / "soilb", "BKDSI")[0] == pytest.approx(1.95)                # 1.3 x 1.5, not soila's 1.1 x 1.5
    assert be.read_list_value(deck, "BKDSI_all_L1_x") == 1.0
    assert {t.file for t in resolve_address(deck, "SCNV_all_Lall_x").targets} == {"soila", "soilb"}


def test_a_factor_over_the_unknown_sentinel_is_refused(deck, be, tmp_path):
    assert soil(deck / "soila", "FC")[0] < 0                                     # the sample leaves FC to the model
    with pytest.raises(ValueError, match="sentinel"):
        be.write_parameter_file(deck, {"FC_all_Lall_x": 1.1}, tmp_path / "case")
    with pytest.raises(ValueError, match="sentinel"):
        be.read_list_value(deck, "FC_soila_L1_x")
    assert not (tmp_path / "case").exists()                                      # refused before anything is copied


def test_an_absolute_read_of_layers_that_differ_is_refused(deck, be):
    assert be.read_list_value(deck, "BKDSI_soila_L1-2") == 1.1                    # the sample's top two layers agree
    with pytest.raises(ValueError, match="several values that differ"):
        be.read_list_value(deck, "BKDSI_soila_Lall")
    with pytest.raises(ValueError, match="several values that differ"):
        be.read_list_value(deck, "BKDSI_all_L1")                                  # 1.1 in soila, 1.3 in soilb
    with pytest.raises(KeyError, match="outside 1..6"):
        be.read_list_value(deck, "BKDSI_soila_L7")
    with pytest.raises(KeyError, match="not a soil file"):
        be.read_list_value(deck, "BKDSI_soilz_L1")


def test_two_ids_writing_one_value_are_refused(deck, be, tmp_path):
    with pytest.raises(ValueError, match="both write"):
        be.write_parameter_file(deck, {"BKDSI_soila_L1-2": 1.0, "BKDSI_all_L2_x": 1.1}, tmp_path / "case")
    be.write_parameter_file(deck, {"BKDSI_soila_L1": 1.0, "BKDSI_soila_L2": 1.0}, tmp_path / "ok")  # disjoint layers


def test_a_soil_file_named_all_is_refused(tmp_path, monkeypatch, be):
    monkeypatch.setenv("A2MC_ECOSYS_RUNSCRIPT", "runscript")
    deck = make_deck(tmp_path / "base", soil_names=("all", "soilb"))
    with pytest.raises(ValueError, match="'all'"):
        be.read_list_value(deck, "BKDSI_soilb_L1")


def test_line_endings_survive_a_write(deck, be, tmp_path):
    (deck / "soila").write_bytes((deck / "soila").read_bytes().replace(b"\n", b"\r\n"))
    be.write_parameter_file(deck, {"BKDSI_soila_L1": 1.0}, tmp_path / "case")
    raw = (tmp_path / "case" / "soila").read_bytes()
    assert raw.count(b"\r\n") == (deck / "soila").read_bytes().count(b"\r\n") and b"\n" not in raw.replace(b"\r\n", b"")


# ---- plants, names and rows ----

def test_a_plant_write_is_the_plain_plant_writers_bytes(deck, be, tmp_path):
    be.write_parameter_file(deck, {"VCMX_1": 51.5}, tmp_path / "case")
    direct = tmp_path / "direct_ptya"
    write_values(deck / "ptya", {"VCMX": 51.5}, direct, kind="plant_type")
    assert (tmp_path / "case" / "ptya").read_bytes() == direct.read_bytes()
    for f in ("site", "soila", "soilb", "topo"):
        assert (tmp_path / "case" / f).read_bytes() == (deck / f).read_bytes()


def test_the_knowledge_base_name_of_each_form(be):
    assert be.knowledge_base_name("SCNV_s056129_core_2_L1-4_x") == "SCNV"
    assert be.knowledge_base_name("RSC(1,L)_soila_L3") == "RSC(1,L)"
    assert be.knowledge_base_name("DTBLIG") == "DTBLIG" and be.knowledge_base_name("VCMX_3") == "VCMX"


def test_seed_rows_for_a_site_scalar_and_a_soil_factor(deck, be):
    rows = lambda n: be.list_rows_for_seed_parameter(n, {}, {"primary": deck})   # noqa: E731
    assert [(r["name"], r["pft"], r["value"]) for r in rows("DTBLIG")] == [("DTBLIG", "", 3.0)]
    got = rows("BKDSI")
    assert [(r["name"], r["pft"], r["value"]) for r in got] == [("BKDSI", "all_Lall_x", 1.0)]
    assert be.read_list_value(deck, "BKDSI_all_Lall_x") == 1.0 and "," not in got[0]["description"]
    with pytest.raises(LookupError, match="sentinel"):
        rows("FC")
    with pytest.raises(LookupError, match="integer"):
        rows("IDTBLG")
    assert [r["pft"] for r in rows("VCMX")] == ["1"]                              # plant rows as before


# ---- the materialized ensemble ----

def materialize(tmp_path, deck, matrix, names_pfts):
    exe = tmp_path / "ecosys.x"
    exe.write_text("#!/bin/sh\n")
    exe.chmod(0o755)
    lst = tmp_path / "list.csv"
    lst.write_text("name,pft,lower_bound,upper_bound\n" + "".join(f"{n},{p},{lo},{hi}\n" for n, p, lo, hi in names_pfts))
    np.savetxt(tmp_path / "matrix.txt", np.array(matrix))
    env = {k: v for k, v in os.environ.items() if not k.startswith("A2MC_")}
    env.update({"A2MC_ECOSYS_RUNSCRIPT": "runscript", "A2MC_MODEL_BINARY": str(exe),
                "A2MC_MODEL_RUNTEMPLATE": str(REPO / "models" / "ecosys" / "runtemplates" / "local_standalone.sh.tmpl")})
    runs = tmp_path / "runs"
    r = subprocess.run([sys.executable, str(REPO / "scripts" / "materialize_adapter_ensemble.py"), "--model", "ecosys",
                        "--param-list", str(lst), "--matrix", str(tmp_path / "matrix.txt"), "--run-root", str(runs),
                        "--base-param", str(deck), "--case-pattern", "c_{N}", "--baseline"],
                       capture_output=True, text=True, cwd=str(REPO), env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    return runs, exe, lst


def test_a_materialized_case_holds_one_deck_and_validates(deck, tmp_path, capsys):
    from scripts import validate_ecosys_ensemble as v
    design = [("DTBLIG", "", 0.5, 4.0), ("BKDSI", "all_L1-2_x", 0.8, 1.2), ("VCMX", "1", 30, 90)]
    runs, exe, lst = materialize(tmp_path, deck, [[1.5, 0.9, 50.0], [2.5, 1.1, 60.0]], design)
    for case in ("c_0", "c_1", "c_2"):
        kids = [p.name for p in (runs / case).iterdir() if p.is_dir()]
        assert kids == [], f"{case} holds a nested directory {kids}: two copies of the deck"
    assert soil(runs / "c_2" / "soilb", "BKDSI")[:2] == pytest.approx([1.3 * 1.1, 1.3 * 1.1])
    argv = ["--param-list", str(lst), "--matrix", str(tmp_path / "matrix.txt"), "--run-root", str(runs),
            "--base-param", str(deck), "--case-pattern", "c_{N}", "--runscript", "runscript", "--binary", str(exe),
            "--expect-baseline"]
    assert v.main(argv) == 0, capsys.readouterr().out
    capsys.readouterr()
    write_values(runs / "c_1" / "soila", {"BKDSI_L5": 1.0}, runs / "c_1" / "soila", kind="soil")   # unsampled layer
    write_values(runs / "c_2" / "site", {"DTBLIG": 3.3}, runs / "c_2" / "site", kind="site")       # not the design
    assert v.main(argv) == 1
    out = capsys.readouterr().out
    assert "c_1" in out and "soila BKDSI" in out and "does not sample it" in out
    assert "c_2" in out and "site DTBLIG: case holds 3.3, the design says 2.5" in out


def test_the_validator_refuses_a_design_that_cannot_be_written(deck, tmp_path, capsys):
    from scripts import validate_ecosys_ensemble as v
    lst = tmp_path / "list.csv"
    lst.write_text("name,pft,lower_bound,upper_bound\nBKDSI,soila_L1-2,0.5,2\nBKDSI,all_L2_x,0.5,2\n")
    np.savetxt(tmp_path / "matrix.txt", np.array([[1.0, 1.1]]))
    rc = v.main(["--param-list", str(lst), "--matrix", str(tmp_path / "matrix.txt"), "--run-root", str(tmp_path / "r"),
                 "--base-param", str(deck), "--case-pattern", "c_{N}", "--runscript", "runscript", "--binary", "x"])
    assert rc == 2 and "both write" in capsys.readouterr().err
