"""Tests for scripts/validate_ats_ensemble.py, the ATS pre-submission validator.

visibility: public

A real chain on the knowledge base's example deck: a list is generated, a small matrix sampled,
the cases materialized with a baseline, and the validator must pass them. Then each check is given
a case that must FAIL: a sampled value edited in the run deck, a parameter the list does not
sample edited, a parameter removed, an input file the deck names missing, a matrix value outside
its bounds, a baseline that is not the base, and a submit script whose DECK, WORK or EXE is not
this case's. The run deck is `<case>.xml`; an edit to the copy under the base deck's name must NOT
be what the validator reads.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_validate_ats_ensemble.py -v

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
from scripts import validate_ats_ensemble as val  # noqa: E402

EXAMPLE = REPO / "docs/ats-knowledge-base/example_deck_88356cde/w1_hydrology_only.xml"
PATTERN = "t_case{N}"
FILE_VALUE = re.compile(r'(name="(?:[^"]* )?file"\s+type="string"\s+value=")[^"]*(")')


def _run(script, *args, env):
    r = subprocess.run([sys.executable, str(REPO / "scripts" / script), *args], env=env,
                       cwd=str(REPO), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       universal_newlines=True)
    assert r.returncode == 0, f"{script} exited {r.returncode}:\n{r.stdout[-2000:]}"


@pytest.fixture(scope="module")
def ensemble(tmp_path_factory):
    if not EXAMPLE.exists():
        pytest.skip(f"deck not in this copy: {EXAMPLE}")
    work = tmp_path_factory.mktemp("ats_val")
    data = work / "input.dat"
    data.write_text("stand-in for a mesh, a restart and a forcing file\n")
    deck = work / "deck.xml"
    text, n = FILE_VALUE.subn(lambda m: f"{m.group(1)}{data}{m.group(2)}", EXAMPLE.read_text())
    assert n > 0, "the example deck names no input file; the input-file check would test nothing"
    deck.write_text(text)

    importlib.import_module("models.ats")
    backend = registry.get_model("ats")
    seed = yaml.safe_load(open(REPO / "models/ats/curated_seed.yaml"))["parameters"]
    files = {"primary": deck}
    rows, omitted, no_range = gen.build_rows(backend, seed, files, None, 0.5)
    plist = work / "list.csv"
    gen.write_list(plist, backend.spec.display_name, "ats", files, rows[:6], omitted, no_range)

    env = {k: v for k, v in os.environ.items() if not k.startswith("A2MC_")}
    env.update(A2MC_MODEL="ats", A2MC_BASE_PARAM_FILE=str(deck), A2MC_PARAM_LIST_FILE=str(plist),
               A2MC_OUTPUT_DIR=str(work / "runs"), A2MC_CASE_NAME_PATTERN=PATTERN,
               A2MC_EXEC_MODE="hpc", A2MC_ENSEMBLE_MATRIX_FILE=str(work / "matrix.txt"),
               A2MC_SALIB_PROBLEM_FILE=str(work / "problem.txt"))
    _run("create_adapter_parameter_sample.py", "--method", "morris", "--trajectories", "2", env=env)
    (work / "runs").mkdir()
    _run("materialize_adapter_ensemble.py", "--baseline", env=env)
    return {"work": work, "deck": deck, "list": plist, "matrix": work / "matrix.txt",
            "runs": work / "runs", "data": data}


def _validate(e, runs=None, matrix=None, flags=("--expect-baseline",)):
    return val.main(["--param-list", str(e["list"]), "--matrix", str(matrix or e["matrix"]),
                     "--run-root", str(runs or e["runs"]), "--case-pattern", PATTERN,
                     "--base-param", str(e["deck"]), *flags])


def _copy(e, tmp_path):
    runs = tmp_path / "runs"
    shutil.copytree(e["runs"], runs)
    # a copied submit script still names the original case directory; point it at the copy
    for sub in runs.glob("*/submit.sh"):
        sub.write_text(sub.read_text().replace(str(e["runs"]), str(runs)))
    return runs


def _edit(path, old, new, count=1):
    text = path.read_text()
    assert old in text, f"{old!r} not in {path.name}"
    path.write_text(text.replace(old, new, count))


def test_a_materialized_ensemble_with_its_baseline_passes(ensemble, capsys):
    assert _validate(ensemble) == 0
    out = capsys.readouterr().out
    assert "input file reference(s)" in out and "OK:" in out


def test_the_run_deck_is_the_one_read_not_the_copy_beside_it(ensemble, tmp_path):
    runs = _copy(ensemble, tmp_path)
    case = runs / "t_case1"
    assert (case / "t_case1.xml").is_file() and (case / ensemble["deck"].name).is_file()
    (case / ensemble["deck"].name).write_text("<ParameterList/>\n")     # the copy that is not run
    assert _validate(ensemble, runs) == 0
    (case / "t_case1.xml").unlink()
    assert _validate(ensemble, runs) == 1


def test_a_sampled_value_edited_after_the_case_was_written_fails(ensemble, tmp_path, capsys):
    runs = _copy(ensemble, tmp_path)
    names, _lo, _hi = val.parse_pft_param_list(str(ensemble["list"]))[:3]
    X = np.loadtxt(ensemble["matrix"])
    deck = runs / "t_case1" / "t_case1.xml"
    leaf = names[0].rsplit("/", 1)[-1]
    written = next(v for a, _t, v in val.deck_parameters(deck) if a == names[0])
    assert float(written) == pytest.approx(X[0, 0])
    _edit(deck, f'name="{leaf}" type="double" value="{written}"',
          f'name="{leaf}" type="double" value="{float(written) * 1.5!r}"')
    assert _validate(ensemble, runs) == 1
    assert "expected" in capsys.readouterr().out


def test_a_parameter_the_list_does_not_sample_edited_fails(ensemble, tmp_path, capsys):
    runs = _copy(ensemble, tmp_path)
    deck = runs / "t_case2" / "t_case2.xml"
    _edit(deck, 'name="end time" type="double" value="', 'name="end time" type="double" value="9')
    assert _validate(ensemble, runs) == 1
    assert "the list does not sample" in capsys.readouterr().out


def test_a_parameter_removed_fails(ensemble, tmp_path, capsys):
    runs = _copy(ensemble, tmp_path)
    deck = runs / "t_case2" / "t_case2.xml"
    lines = deck.read_text().split("\n")
    i = next(k for k, ln in enumerate(lines) if 'name="start time"' in ln)
    deck.write_text("\n".join(lines[:i] + lines[i + 1:]))
    assert _validate(ensemble, runs) == 1
    assert "added or removed" in capsys.readouterr().out


def test_a_missing_input_file_fails(ensemble, tmp_path, capsys):
    runs = _copy(ensemble, tmp_path)
    deck = runs / "t_case1" / "t_case1.xml"
    _edit(deck, str(ensemble["data"]), str(ensemble["data"]) + ".absent", count=1)
    assert _validate(ensemble, runs) == 1
    out = capsys.readouterr().out
    assert "input file not found" in out


def test_a_value_outside_its_bounds_fails(ensemble, tmp_path, capsys):
    X = np.loadtxt(ensemble["matrix"])
    _names, _lo, hi = val.parse_pft_param_list(str(ensemble["list"]))[:3]
    X[0, 0] = hi[0] * 10 + 1.0
    bad = tmp_path / "matrix.txt"
    np.savetxt(bad, X)
    assert _validate(ensemble, matrix=bad) == 1
    assert "outside [" in capsys.readouterr().out


def test_a_baseline_that_is_not_the_base_fails(ensemble, tmp_path):
    runs = _copy(ensemble, tmp_path)
    shutil.copyfile(runs / "t_case1" / "t_case1.xml", runs / "t_case0" / "t_case0.xml")
    assert _validate(ensemble, runs) == 1
    assert _validate(ensemble, runs, flags=()) == 0          # not asked for, not checked


def test_a_missing_baseline_fails_only_when_expected(ensemble, tmp_path):
    runs = _copy(ensemble, tmp_path)
    shutil.rmtree(runs / "t_case0")
    assert _validate(ensemble, runs) == 1
    assert _validate(ensemble, runs, flags=()) == 0


@pytest.mark.parametrize("key,expect", [("DECK", "is not this case's run deck"),
                                        ("WORK", "is not this case dir"),
                                        ("EXE", "does not exist")])
def test_a_submit_script_bound_elsewhere_fails(ensemble, tmp_path, capsys, key, expect):
    runs = _copy(ensemble, tmp_path)
    sub = runs / "t_case1" / "submit.sh"
    base = [ln for ln in sub.read_text().split("\n") if not ln.startswith(("EXE=", "DECK=", "WORK="))]
    good = {"EXE": sys.executable, "DECK": str(runs / "t_case1" / "t_case1.xml"),
            "WORK": str(runs / "t_case1")}
    sub.write_text("\n".join(base + [f"{k}={v}" for k, v in good.items()]) + "\n")
    assert _validate(ensemble, runs) == 0, capsys.readouterr().out      # the control
    good[key] = str(tmp_path / "somewhere_else")
    # the script still MENTIONS the right deck in a comment, which a text search would accept
    sub.write_text("\n".join(base + [f"# runs {runs / 't_case1' / 't_case1.xml'}"]
                             + [f"{k}={v}" for k, v in good.items()]) + "\n")
    assert _validate(ensemble, runs) == 1
    assert expect in capsys.readouterr().out


def test_a_list_address_the_base_deck_lacks_stops_the_run(ensemble, tmp_path):
    other = tmp_path / "deck.xml"
    other.write_text("<ParameterList name=\"Main\"><Parameter name=\"x\" type=\"double\" value=\"1\"/></ParameterList>\n")
    rc = val.main(["--param-list", str(ensemble["list"]), "--matrix", str(ensemble["matrix"]),
                   "--run-root", str(ensemble["runs"]), "--case-pattern", PATTERN,
                   "--base-param", str(other)])
    assert rc == 2


def test_a_plain_submit_script_must_run_this_cases_deck(ensemble, tmp_path, capsys):
    """Without a run template the backend writes `ats <case>.xml`; naming another deck fails,
    and so does naming the right one only in a comment."""
    runs = _copy(ensemble, tmp_path)
    sub = runs / "t_case1" / "submit.sh"
    assert "ats t_case1.xml" in sub.read_text() and "DECK=" not in sub.read_text()
    assert _validate(ensemble, runs) == 0
    sub.write_text("#!/bin/bash\n# runs t_case1.xml\nats t_case2.xml\n")
    assert _validate(ensemble, runs) == 1
    assert "no command runs t_case1.xml" in capsys.readouterr().out

