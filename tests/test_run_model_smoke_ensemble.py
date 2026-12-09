"""Tests for the PFLOTRAN and ATS smoke-ensemble scripts and their dispatch from the entry script.

visibility: public

Each model's chain is run for real up to the submission: a parameter list is generated from a
tracked deck, `scripts/run_<model>_smoke_ensemble.py --dry-run` stages the two corner cases
through the materializer and the validator, and the test reads the decks back. Nothing is
submitted and no model runs. Each rule has a case that must FAIL: a corner case that does not hold
its bound, a run length the deck does not get, a run length in the wrong form, a deck with no
run-length card, a missing parameter list, and a `--model` the entry script must hand over.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_run_model_smoke_ensemble.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import importlib
import os
import pathlib
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

np = pytest.importorskip("numpy")
pytest.importorskip("pandas")
yaml = pytest.importorskip("yaml")

from models import registry  # noqa: E402
from scripts import model_generate_bounds as gen  # noqa: E402
from scripts import run_ats_smoke_ensemble as ats_smoke  # noqa: E402
from scripts import run_pflotran_smoke_ensemble as pflotran_smoke  # noqa: E402
from scripts import run_smoke_ensemble as entry  # noqa: E402

DECKS = {
    "ats": "docs/ats-knowledge-base/example_deck_88356cde/w1_hydrology_only.xml",
    "pflotran": "use_cases/PFLOTRAN_template/case_template/pflotran.in",
}
SMOKE = {"ats": ats_smoke, "pflotran": pflotran_smoke}
LENGTH = {"ats": "30", "pflotran": "2 day"}
EXPECT = {"ats": 'name="end time" type="double" value="30.0"', "pflotran": "FINAL_TIME 2 day"}
A2MC_KEYS = ("A2MC_MODEL", "A2MC_BASE_PARAM_FILE", "A2MC_PARAM_LIST_FILE", "A2MC_OUTPUT_DIR",
             "A2MC_CASE_NAME_PATTERN", "A2MC_ENSEMBLE_MATRIX_FILE", "A2MC_USE_CASE_DIR")


@pytest.fixture(params=sorted(DECKS))
def world(request, tmp_path, monkeypatch):
    """A generated six-row list for one model, and an environment holding no case's settings."""
    model = request.param
    deck = REPO / DECKS[model]
    if not deck.exists():
        pytest.skip(f"deck not in this copy: {deck}")
    importlib.import_module(f"models.{model}")
    backend = registry.get_model(model)
    seed = yaml.safe_load(open(REPO / "models" / model / "curated_seed.yaml"))["parameters"]
    files = {"primary": deck}
    rows, omitted, no_range = gen.build_rows(backend, seed, files, None, 0.5)
    rows = rows[:6]
    plist = tmp_path / "list.csv"
    gen.write_list(plist, backend.spec.display_name, model, files, rows, omitted, no_range)
    for k in [k for k in os.environ if k.startswith("A2MC_")]:
        monkeypatch.delenv(k)
    monkeypatch.setenv("A2MC_EXEC_MODE", "hpc")
    return {"model": model, "backend": backend, "deck": deck, "list": plist,
            "runs": tmp_path / "runs", "main": SMOKE[model].main}


def _run_deck(w, case):
    """The deck the case's submit script names: ATS runs `<case>.xml`, PFLOTRAN the base's name."""
    d = w["runs"] / case
    deck = d / (f"{case}.xml" if w["model"] == "ats" else w["deck"].name)
    assert deck.name in (d / "submit.sh").read_text(), "the submit script does not name this deck"
    return deck


def _args(w, *extra):
    return ["--run-root", str(w["runs"]), "--param-list", str(w["list"]),
            "--base-param", str(w["deck"]), "--dry-run", *extra]


def test_the_two_cases_hold_the_lower_and_the_upper_bounds(world, capsys):
    assert world["main"](_args(world)) == 0
    names, X = entry.corner_matrix(world["list"])
    assert X.shape == (2, len(names)) and (X[0] < X[1]).all()
    assert np.allclose(np.loadtxt(world["runs"] / "smoke_matrix.txt"), X)
    for row, case in enumerate(("smoke_case1", "smoke_case2")):
        deck = world["runs"] / case / world["deck"].name
        assert deck.is_file() and (world["runs"] / case / "submit.sh").is_file()
        for j, cid in enumerate(names):
            got = world["backend"].read_list_value(deck, cid, "primary")
            assert got == pytest.approx(X[row, j], rel=1e-6), (case, cid)
    out = capsys.readouterr().out
    assert "nothing submitted" in out and "full-length run" in out


def test_a_run_length_is_written_to_both_decks_and_to_nothing_else(world):
    assert world["main"](_args(world)) == 0
    before = _run_deck(world, "smoke_case1").read_text().split("\n")
    assert EXPECT[world["model"]] not in "\n".join(before)       # the deck's own length differs
    # a second run into the same root rewrites the cases, now with a run length
    assert world["main"](_args(world, "--run-length", LENGTH[world["model"]])) == 0
    for case in ("smoke_case1", "smoke_case2"):
        after = _run_deck(world, case).read_text()
        assert EXPECT[world["model"]] in after, case
    after = _run_deck(world, "smoke_case1").read_text().split("\n")
    assert len(after) == len(before)
    assert sum(1 for a, b in zip(before, after) if a != b) == 1     # only the run-length line


def test_a_run_length_in_the_wrong_form_is_refused(world):
    with pytest.raises(SystemExit) as e:
        world["main"](_args(world, "--run-length", "soon"))
    assert "--run-length must be" in str(e.value)


def test_a_deck_without_the_run_length_card_is_refused(world, tmp_path):
    case = tmp_path / "case"
    case.mkdir()
    (case / "deck").write_text("no run length here\n")
    (case / "case.xml").write_text("<ParameterList/>\n")
    with pytest.raises(SystemExit) as e:
        SMOKE[world["model"]].shorten(case, "deck", LENGTH[world["model"]])
    assert "expected exactly one" in str(e.value)


def test_a_run_length_written_to_a_deck_the_submit_script_does_not_name_stops_the_run(world, capsys):
    """The defect this guards: the length goes to a copy the model never reads, and the run is
    full length while the output says it was shortened."""
    def wrong_file(case_dir, deck_name, value):
        other = pathlib.Path(case_dir) / "not_the_run_deck.txt"
        other.write_text(value)
        return other, "written elsewhere"
    rc = entry.run_corner_smoke(world["model"], wrong_file, "a length",
                                _args(world, "--run-length", LENGTH[world["model"]]))
    assert rc == 1
    assert "submit.sh does not name" in capsys.readouterr().err


def test_a_missing_parameter_list_stops_before_anything_is_written(world):
    argv = ["--run-root", str(world["runs"]), "--param-list", str(world["list"]) + ".absent",
            "--base-param", str(world["deck"]), "--dry-run"]
    assert world["main"](argv) == 1
    assert not world["runs"].exists()


def test_the_entry_script_hands_the_model_to_its_own_script(world):
    assert entry.main(["--model", world["model"], *_args(world)]) == 0
    assert (world["runs"] / "smoke_case2" / world["deck"].name).is_file()


def test_which_models_the_entry_script_hands_over():
    assert entry._own_script(["--model", "pflotran", "--dry-run"]) == (
        "run_pflotran_smoke_ensemble", ["--dry-run"])
    assert entry._own_script(["--run-root", "r", "--model=ats"]) == (
        "run_ats_smoke_ensemble", ["--run-root", "r"])
    assert entry._own_script(["--model", "ecosim", "--run-root", "r"])[0] is None
    for name in entry.model_scripts().values():
        assert (REPO / "scripts" / f"{name}.py").is_file()
