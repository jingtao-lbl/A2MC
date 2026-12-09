"""Tests for scripts/validate_pflotran_ensemble.py: the input files a case needs are read from the deck.

visibility: public

The validator held four file names of one case. It now reads the names from the base deck, so
these tests give it a deck with OTHER names and require it to check those and no others: a file
the deck names and a case lacks must fail, and a file of another case that this deck does not
name must not be asked for. The deck reading itself is tested on the template's example deck and
on the forms it must leave out (numbers, comments) or report without checking (a file-like word
after a card it does not know).

Run:  ~/a2mc_env/bin/python -m pytest tests/test_validate_pflotran_ensemble.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import importlib
import os
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

np = pytest.importorskip("numpy")
pytest.importorskip("pandas")
pytest.importorskip("SALib")
yaml = pytest.importorskip("yaml")

from models import registry  # noqa: E402
from scripts import model_generate_bounds as gen  # noqa: E402
from scripts import validate_pflotran_ensemble as val  # noqa: E402

EXAMPLE = REPO / "use_cases/PFLOTRAN_template/case_template/pflotran.in"
PATTERN = "t_case{N}"
# The example deck's six file names, each replaced by another, so nothing here is that case's.
RENAMES = {
    "pflotran-presteadystate_restart_1-11.h5": "my_restart.h5",
    "mesh_rotated10_0.025_ugi.h5": "my_mesh.h5",
    "./savannah_river.dat": "./my_database.dat",
    "mesh_ugi_top.ss": "my_top.ss",
    "mesh_ugi_east.ss": "my_east.ss",
    "rainfall_PERTH_spinup3224h.txt": "my_rain.txt",
}
MINE = sorted(v[2:] if v.startswith("./") else v for v in RENAMES.values())


def test_the_example_decks_six_input_files_are_read_from_it():
    named, other = val.deck_input_files(EXAMPLE.read_text())
    assert sorted({n for _l, n in named}) == sorted(
        k[2:] if k.startswith("./") else k for k in RENAMES)
    assert other == []


def test_numbers_and_comments_are_not_files():
    deck = "\n".join([
        "  POROSITY 0.025",
        "  FINAL_TIME 1.d0 day",
        "  TOLERANCE 5.e-3",
        "  # FILE commented_out.h5",
        "  FILE real.h5  ! and FILE trailing_comment.h5",
        "  DATABASE ./db/thermo.dat",
        "  TYPE UNSTRUCTURED_EXPLICIT ../shared/mesh.uge",
    ])
    named, other = val.deck_input_files(deck)
    assert [n for _l, n in named] == ["real.h5", "db/thermo.dat", "../shared/mesh.uge"]
    assert other == []


def test_a_file_like_word_after_an_unknown_card_is_reported_not_checked():
    named, other = val.deck_input_files("  SOME_NEW_CARD lookup_table.csv\n  FILE known.txt\n")
    assert [n for _l, n in named] == ["known.txt"]
    assert other == [(1, "lookup_table.csv")]


def test_the_script_holds_no_cases_file_names():
    text = pathlib.Path(val.__file__).read_text()
    for name in ("savannah_river", "rainfall_PERTH", "mesh_rotated10", "presteadystate", "miniLEO_case"):
        assert name not in text, name


def _run(script, *args, env):
    r = subprocess.run([sys.executable, str(REPO / "scripts" / script), *args], env=env,
                       cwd=str(REPO), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       universal_newlines=True)
    assert r.returncode == 0, f"{script} exited {r.returncode}:\n{r.stdout[-2000:]}"


@pytest.fixture(scope="module")
def ensemble(tmp_path_factory):
    """A base case directory with a deck that names six files of its own, and three cases."""
    if not EXAMPLE.exists():
        pytest.skip(f"deck not in this copy: {EXAMPLE}")
    work = tmp_path_factory.mktemp("pfl_val")
    base_dir = work / "base"
    base_dir.mkdir()
    text = EXAMPLE.read_text()
    for old, new in RENAMES.items():
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    deck = base_dir / "pflotran.in"
    deck.write_text(text)
    for name in MINE:
        (base_dir / name).write_text("stand-in\n")

    importlib.import_module("models.pflotran")
    backend = registry.get_model("pflotran")
    seed = yaml.safe_load(open(REPO / "models/pflotran/curated_seed.yaml"))["parameters"]
    files = {"primary": deck}
    rows, omitted, no_range = gen.build_rows(backend, seed, files, None, 0.5)
    plist = work / "list.csv"
    gen.write_list(plist, backend.spec.display_name, "pflotran", files, rows[:4], omitted, no_range)

    env = {k: v for k, v in os.environ.items() if not k.startswith("A2MC_")}
    env.update(A2MC_MODEL="pflotran", A2MC_BASE_PARAM_FILE=str(deck), A2MC_PARAM_LIST_FILE=str(plist),
               A2MC_OUTPUT_DIR=str(work / "runs"), A2MC_CASE_NAME_PATTERN=PATTERN,
               A2MC_EXEC_MODE="hpc", A2MC_ENSEMBLE_MATRIX_FILE=str(work / "matrix.txt"),
               A2MC_SALIB_PROBLEM_FILE=str(work / "problem.txt"),
               A2MC_MODEL_BINARY=sys.executable, A2MC_PFLOTRAN_BINARY=sys.executable)
    _run("create_adapter_parameter_sample.py", "--method", "morris", "--trajectories", "1", env=env)
    (work / "runs").mkdir()
    _run("materialize_adapter_ensemble.py", "--baseline", env=env)
    return {"deck": deck, "list": plist, "matrix": work / "matrix.txt", "runs": work / "runs"}


def _validate(e, runs=None, flags=("--expect-baseline",)):
    return val.main(["--param-list", str(e["list"]), "--matrix", str(e["matrix"]),
                     "--run-root", str(runs or e["runs"]), "--case-pattern", PATTERN,
                     "--base-param", str(e["deck"]), *flags])


def _copy(e, tmp_path):
    runs = tmp_path / "runs"
    shutil.copytree(e["runs"], runs)
    for sub in runs.glob("*/submit.sh"):
        sub.write_text(sub.read_text().replace(str(e["runs"]), str(runs)))
    return runs


def test_an_ensemble_holding_every_file_its_deck_names_passes(ensemble, monkeypatch, capsys):
    monkeypatch.setenv("A2MC_PFLOTRAN_BINARY", sys.executable)
    monkeypatch.setenv("A2MC_MODEL_BINARY", sys.executable)
    rc = _validate(ensemble)
    out = capsys.readouterr().out
    assert "Input files: 6 named by the deck: " + ", ".join(MINE) in out
    assert rc == 0, out


@pytest.mark.parametrize("missing", MINE)
def test_each_file_the_deck_names_is_required_in_every_case(ensemble, tmp_path, capsys, missing):
    runs = _copy(ensemble, tmp_path)
    (runs / "t_case1" / missing).unlink()
    assert _validate(ensemble, runs) == 1
    out = capsys.readouterr().out
    assert f"input file the deck names is not staged: {missing}" in out
    assert out.count("is not staged") == 1                     # that case, that file, and no other


def test_a_file_of_another_case_is_not_asked_for(ensemble, capsys):
    """The four names the validator used to hold are not in this deck, and are not required."""
    _validate(ensemble)
    out = capsys.readouterr().out
    for old in ("savannah_river.dat", "rainfall_PERTH_spinup3224h.txt"):
        assert old not in out


def test_the_case_pattern_has_no_default(ensemble, monkeypatch, capsys):
    monkeypatch.delenv("A2MC_CASE_NAME_PATTERN", raising=False)
    rc = val.main(["--param-list", str(ensemble["list"]), "--matrix", str(ensemble["matrix"]),
                   "--run-root", str(ensemble["runs"]), "--base-param", str(ensemble["deck"])])
    assert rc == 2
    assert "--case-pattern not set" in capsys.readouterr().err
