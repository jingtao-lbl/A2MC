"""From a parameter list to validated case directories, for the two deck-driven models, and the ATS worklist.

visibility: public

One chain per model, through the scripts a round uses and nothing in their place: the bounds
generator writes a list from a tracked deck, `scripts/create_adapter_parameter_sample.py` samples
a small Morris matrix from it, `scripts/materialize_adapter_ensemble.py` writes the cases, and
`scripts/validate_model_ensemble.py` reads every sampled value back. Nothing is submitted and
no model runs. The validator is then shown to fail on a case edited after it was written, a case
removed, and two cases written from one row.

The ATS worklist is tested on case directories built by hand, since no ATS run happens here.
"""
from __future__ import annotations

import importlib
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

np = pytest.importorskip("numpy")
pytest.importorskip("pandas")
pytest.importorskip("SALib")
yaml = pytest.importorskip("yaml")

from models import registry  # noqa: E402
from scripts import ats_worklist  # noqa: E402
from scripts import model_generate_bounds as gen  # noqa: E402
from scripts import validate_model_ensemble as val  # noqa: E402

DECKS = {
    "ats": "docs/ats-knowledge-base/example_deck_88356cde/w1_hydrology_only.xml",
    "pflotran": "use_cases/PFLOTRAN_template/case_template/pflotran.in",
}
PATTERN = "t_case{N}"


def _run(script, *args, env):
    r = subprocess.run([sys.executable, str(REPO / "scripts" / script), *args], env=env,
                       cwd=str(REPO), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       universal_newlines=True)
    assert r.returncode == 0, f"{script} exited {r.returncode}:\n{r.stdout[-2000:]}"
    return r.stdout


@pytest.fixture(scope="module", params=sorted(DECKS))
def ensemble(request, tmp_path_factory):
    """A generated list, a sampled matrix and its materialized cases for one model."""
    model = request.param
    deck = REPO / DECKS[model]
    if not deck.exists():
        pytest.skip(f"deck not in this copy: {deck}")
    work = tmp_path_factory.mktemp(f"ens_{model}")
    importlib.import_module(f"models.{model}")
    backend = registry.get_model(model)
    seed = yaml.safe_load(open(REPO / "models" / model / "curated_seed.yaml"))["parameters"]
    files = {"primary": deck}
    rows, omitted, no_range = gen.build_rows(backend, seed, files, None, 0.5)
    rows = rows[:6]                              # a short list keeps the matrix small
    plist = work / "list.csv"
    gen.write_list(plist, backend.spec.display_name, model, files, rows, omitted, no_range)

    env = {k: v for k, v in os.environ.items() if not k.startswith("A2MC_")}
    env.update(A2MC_MODEL=model, A2MC_BASE_PARAM_FILE=str(deck),
               A2MC_PARAM_LIST_FILE=str(plist), A2MC_OUTPUT_DIR=str(work / "runs"),
               A2MC_CASE_NAME_PATTERN=PATTERN, A2MC_EXEC_MODE="hpc",
               A2MC_ENSEMBLE_MATRIX_FILE=str(work / "matrix.txt"),
               A2MC_SALIB_PROBLEM_FILE=str(work / "problem.txt"))
    _run("create_adapter_parameter_sample.py", "--method", "morris", "--trajectories", "2",
         env=env)
    (work / "runs").mkdir()
    _run("materialize_adapter_ensemble.py", "--baseline", env=env)
    X = np.loadtxt(work / "matrix.txt")
    return {"model": model, "backend": backend, "deck": deck, "work": work, "list": plist,
            "matrix": work / "matrix.txt", "runs": work / "runs", "X": X, "n_ids": len(rows)}


def _validate(e, runs=None, flags=(), **kw):
    argv = ["--model", e["model"], "--param-list", str(e["list"]), "--matrix", str(e["matrix"]),
            "--run-root", str(runs or e["runs"]), "--case-pattern", PATTERN,
            "--base-param", str(e["deck"])]
    for k, v in kw.items():
        argv += [f"--{k.replace('_', '-')}", str(v)]
    return val.main(argv + list(flags))


def test_the_sampler_and_the_materializer_serve_the_model(ensemble):
    X = ensemble["X"]
    assert X.shape == (2 * (ensemble["n_ids"] + 1), ensemble["n_ids"])   # Morris: r x (k + 1)
    cases = sorted(p.name for p in ensemble["runs"].iterdir() if p.is_dir())
    assert len(cases) == X.shape[0] + 1                                  # the rows and the baseline
    first = ensemble["runs"] / PATTERN.replace("{N}", "1")
    assert (first / ensemble["deck"].name).is_file() and (first / "submit.sh").is_file()


def test_every_materialized_value_matches_the_matrix(ensemble, capsys):
    assert _validate(ensemble) == 0
    out = capsys.readouterr().out
    assert "every case matches" in out and f"{ensemble['X'].shape[0]} case(s) checked" in out


def test_the_baseline_case_holds_the_base_files_values(ensemble, tmp_path, capsys):
    assert _validate(ensemble, flags=["--expect-baseline"]) == 0
    assert "baseline case checked" in capsys.readouterr().out
    runs = _copy_runs(ensemble, tmp_path)
    # a baseline case that carries a sampled row's deck is not the baseline
    name = ensemble["deck"].name
    shutil.copyfile(runs / "t_case1" / name, runs / "t_case0" / name)
    assert _validate(ensemble, runs, flags=["--expect-baseline"]) == 1
    assert "ERROR V8 t_case0" in capsys.readouterr().out
    shutil.rmtree(runs / "t_case0")
    assert _validate(ensemble, runs, flags=["--expect-baseline"]) == 1
    assert "V8 the baseline case" in capsys.readouterr().out


def _copy_runs(e, tmp_path):
    dst = tmp_path / "runs"
    shutil.copytree(e["runs"], dst)
    return dst


def test_a_case_edited_after_it_was_written_fails_v4(ensemble, tmp_path, capsys):
    runs = _copy_runs(ensemble, tmp_path)
    from create_adapter_parameter_sample import parse_pft_param_list
    ids, _, _ = parse_pft_param_list(ensemble["list"])
    case = runs / PATTERN.replace("{N}", "2")
    staged = case / ensemble["deck"].name
    wrong = float(ensemble["X"][1][0]) * 1.05
    ensemble["backend"].write_parameter_file(staged, {ids[0]: wrong}, staged)
    assert _validate(ensemble, runs) == 1
    assert "ERROR V4 t_case2" in capsys.readouterr().out


def test_a_missing_case_fails_v2_and_a_missing_script_fails_v5(ensemble, tmp_path, capsys):
    runs = _copy_runs(ensemble, tmp_path)
    shutil.rmtree(runs / PATTERN.replace("{N}", "3"))
    (runs / PATTERN.replace("{N}", "1") / "submit.sh").unlink()
    assert _validate(ensemble, runs) == 1
    out = capsys.readouterr().out
    assert "ERROR V2 row 3" in out and "ERROR V5 t_case1" in out


def test_two_cases_written_from_one_row_fail(ensemble, tmp_path, capsys):
    runs = _copy_runs(ensemble, tmp_path)
    name = ensemble["deck"].name
    shutil.copyfile(runs / "t_case1" / name, runs / "t_case2" / name)
    assert _validate(ensemble, runs) == 1
    out = capsys.readouterr().out
    assert "ERROR V4 t_case2" in out and "ERROR V6 t_case2 and t_case1" in out


def test_a_matrix_of_another_width_fails_v1(ensemble, tmp_path, capsys):
    narrow = tmp_path / "narrow.txt"
    np.savetxt(narrow, ensemble["X"][:, :-1])
    e = dict(ensemble, matrix=narrow)
    assert _validate(e) == 1
    assert "ERROR V1" in capsys.readouterr().out


def test_an_empty_run_root_fails_v7(ensemble, tmp_path, capsys):
    empty = tmp_path / "none"
    empty.mkdir()
    assert _validate(ensemble, empty) == 1
    assert "V7 no case was checked" in capsys.readouterr().out


# ---------------------------------------------------------------- the ATS worklist

def _obs(path, times):
    head = [f"# Observation File: {path.name} column names:", "# " + "-" * 77,
            "# Observation Name: time [d]", "# " + "-" * 77, "# Observation Name: discharge",
            "# Region: outlet", "# " + "=" * 77, '"time [d]","discharge"']
    path.write_text("\n".join(head + [f"{t:.12e},{1.0:.12e}" for t in times]) + "\n")


def _ats_case(root, name, marker=None, times=None):
    d = root / name
    d.mkdir(parents=True)
    if marker:
        (d / marker).write_text("")
    if times is not None:
        _obs(d / "obs.csv", times)
    (d / "hanford.dat").write_text("'H+' 9.0 1.0 1.0079\n")     # a .dat that is no observation
    return d


@pytest.fixture
def ats_root(tmp_path):
    root = tmp_path / "ats_runs"
    _ats_case(root, "w_case1", ats_worklist.COMPLETED_MARKER, [0, 1, 2, 3])
    _ats_case(root, "w_case2", ats_worklist.COMPLETED_MARKER, [0, 1])          # stops short
    _ats_case(root, "w_case3", ats_worklist.FAILED_MARKER, [0, 1, 2, 3])
    _ats_case(root, "w_case4")                                                 # never ran
    _ats_case(root, "w_case5", ats_worklist.COMPLETED_MARKER)                  # marker, no series
    return root


def test_ats_worklist_lists_everything_but_the_complete_case(ats_root, capsys):
    assert ats_worklist.main(["--run-root", str(ats_root), "--prefix", "w_case",
                              "--t-final", "3"]) == 0
    assert capsys.readouterr().out.split() == ["w_case2", "w_case3", "w_case4", "w_case5"]


def test_ats_worklist_without_t_final_cannot_see_a_short_series(ats_root, capsys):
    assert ats_worklist.main(["--run-root", str(ats_root), "--prefix", "w_case"]) == 0
    captured = capsys.readouterr()
    assert captured.out.split() == ["w_case3", "w_case4", "w_case5"]
    assert "a series that stops short is not detected" in captured.err


def test_ats_worklist_states(ats_root):
    state = lambda n, t=None: ats_worklist.case_state(ats_root / n, t)[0]
    assert state("w_case1", 3) == "complete"
    assert state("w_case2", 3) == "short"
    assert state("w_case3", 3) == "failed"
    assert state("w_case4", 3) == "not run"
    assert state("w_case5") == "short"


def test_ats_worklist_ignores_a_torn_last_row(tmp_path):
    d = _ats_case(tmp_path / "r", "w_case1", ats_worklist.COMPLETED_MARKER, [0, 1, 2])
    with open(d / "obs.csv", "a") as fh:
        fh.write("3.000000000000e+00,")                 # cut off before its second field
    assert ats_worklist.observation_end(d / "obs.csv") == (3, 2.0)
    assert ats_worklist.case_state(d, 3)[0] == "short"


def test_ats_worklist_refuses_a_wrong_prefix_and_a_missing_root(ats_root, tmp_path, monkeypatch):
    monkeypatch.delenv("A2MC_CASE_NAME_PATTERN", raising=False)
    assert ats_worklist.main(["--run-root", str(ats_root), "--prefix", "nope_"]) == 2
    assert ats_worklist.main(["--run-root", str(tmp_path / "absent"), "--prefix", "w_case"]) == 2
    assert ats_worklist.main(["--run-root", str(ats_root)]) == 2      # no prefix to derive
    monkeypatch.setenv("A2MC_CASE_NAME_PATTERN", "w_case{N}")
    assert ats_worklist.main(["--run-root", str(ats_root)]) == 0


# ---------------------------------------------------------------- status of the ATS cases

def _status(root):
    r = subprocess.run([sys.executable, str(REPO / "tools" / "model_ensemble_status.py"),
                        "--model", "ats", "--run-root", str(root)], cwd=str(REPO),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    assert r.returncode == 0, r.stdout[-1500:]
    return {ln.split()[1]: ln.split()[0] for ln in r.stdout.splitlines()
            if ln.split()[:1] and ln.split()[0] in ("PENDING", "RUNNING", "COMPLETED", "FAILED",
                                                    "UNKNOWN") and len(ln.split()) > 1}


def test_ensemble_status_reads_ats_cases_by_their_markers(ats_root):
    for d in ats_root.iterdir():
        (d / "submit.sh").write_text("#!/bin/bash\n")
    states = _status(ats_root)
    assert states["w_case1"] == "COMPLETED" and states["w_case2"] == "COMPLETED"
    assert states["w_case3"] == "FAILED" and states["w_case4"] == "PENDING"


# ---------------------------------------------------------------- the EcoSIM worklist

def _ecosim_case(root, n, restart_year=None, runfile=True):
    d = root / f"e_case{n}"
    d.mkdir(parents=True)
    if runfile:
        (d / "runfile.nml").write_text(
            "&ecosim\n  ! forc_periods recycles 2006-2015 once, then runs 2006-2023\n"
            "  start_date = '19960101000000'\n  forc_periods = 2006,2015,1, 2006,2023,1\n/\n")
    (d / "x.ecosim.h0.1996-01-01.nc").write_text("")           # the tape exists from the start
    if restart_year:
        (d / f"x.ecosim.r.{restart_year}-01-01-00000.nc").write_text("")


def test_ecosim_worklist_counts_a_case_done_only_on_its_final_restart(tmp_path):
    from scripts import ecosim_worklist
    root = tmp_path / "eco"
    _ecosim_case(root, 0, 2024)                    # the baseline, left out by default
    _ecosim_case(root, 1, 2024)                    # finished: 1996 + 10 + 18
    _ecosim_case(root, 2, 2010)                    # an earlier restart only
    _ecosim_case(root, 3)                          # a tape and no restart
    _ecosim_case(root, 4, 2024, runfile=False)     # no run file: neither done nor listed
    assert ecosim_worklist.final_restart_year(root / "e_case1" / "runfile.nml") == 2024
    out = tmp_path / "todo.txt"
    argv = sys.argv
    sys.argv = ["ecosim_worklist.py", "--run-root", str(root), "--out", str(out),
                "--pattern", "e_case{N}"]
    try:
        assert ecosim_worklist.main() == 0
    finally:
        sys.argv = argv
    assert out.read_text().split("\n")[:2] == ["e_case2\t2024", "e_case3\t2024"]
    assert "e_case1" not in out.read_text() and "e_case4" not in out.read_text()


def test_the_ats_writer_stores_a_numpy_scalar_as_a_plain_number(tmp_path):
    """A sampled matrix hands the writer NumPy scalars, whose repr is not a number ATS reads."""
    importlib.import_module("models.ats")
    backend = registry.get_model("ats")
    deck = REPO / DECKS["ats"]
    if not deck.exists():
        pytest.skip("deck not in this copy")
    address = next(a for a, r in backend.parse_parameters(deck).items() if r["xml_type"] == "double")
    out = tmp_path / "deck.xml"
    backend.write_parameter_file(deck, {address: np.float64(0.8014285714285714)}, out)
    assert "np.float64" not in out.read_text()
    assert backend.read_list_value(out, address) == 0.8014285714285714
