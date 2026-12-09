"""The screening script's adapter branch reads each target from the tape the target names, and says why a case was skipped.

visibility: public

A model that writes one file per variable and tape has no default tape. The branch once called
the backend with no tape for every case, the backend raised, the error was swallowed, and the run
ended "No valid cases found" with every case skipped and no reason shown.

Author: Jing Tao with Claude on Perlmutter
"""
import importlib
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
se = importlib.import_module("phases.phase2_screening.screen_ensemble")
from tools.optimize_function import Target  # noqa: E402


class _Spec:
    name = "fake"


class _TapedBackend:
    """Needs a tape per call, and a compartment to pick a row; records the calls it gets."""
    spec = _Spec()
    TARGET_FIELDS = ("tape", "compartment")

    def __init__(self):
        self.calls = []

    def check_case_status(self, d):
        return "COMPLETED"

    def extract_history_variables(self, case_dir, variables, time_range=None, tape="h0"):
        self.calls.append((Path(case_dir).name, tuple(variables), tape))
        if tape == "h0":
            raise KeyError("this model has no default tape")
        base = {"yearly_eq": 1.0, "monthly_eq": 100.0}[tape]
        return {v: np.array([[base, base * 2], [base, base * 2]]) for v in variables}      # (time, compartment)

    def select_group_series(self, data, target):
        return np.asarray(data)[:, {"leaf": 0, "stem": 1}[target["compartment"]]]


class _UntapedBackend:
    spec = _Spec()

    def __init__(self):
        self.calls = []

    def check_case_status(self, d):
        return "COMPLETED"

    def extract_history_variables(self, case_dir, variables, time_range=None, tape="h0"):
        self.calls.append((tuple(variables), tape))
        return {v: np.array([3.0, 3.0]) for v in variables}

    def select_group_series(self, data, target):
        return np.asarray(data)


def _target(name, variable, **extra):
    return Target(name=name, observed=1.0, uncertainty=0.2, variable=variable, window=[-2, -1], reduce="mean",
                  extra=dict(extra))


def _root(tmp_path):
    for n in (1, 2):
        (tmp_path / f"c_case{n}").mkdir()
    return tmp_path


def test_each_target_is_read_from_the_tape_it_names_with_its_compartment(tmp_path):
    b = _TapedBackend()
    targets = {"leaf": _target("leaf", "VEGC", tape="yearly_eq", compartment="leaf"),
               "stem": _target("stem", "VEGC", tape="yearly_eq", compartment="stem"),
               "month": _target("month", "GPP", tape="monthly_eq", compartment="leaf")}
    sim, cases = se._load_ensemble_simulated_backend(_root(tmp_path), targets, se.ScreeningConfig(), b,
                                                     tmp_path / ".cache.pkl", False, False)
    assert cases == [1, 2]
    assert sim["leaf"].ravel().tolist() == [1.0, 1.0]
    assert sim["stem"].ravel().tolist() == [2.0, 2.0]          # the compartment reached the backend
    assert sim["month"].ravel().tolist() == [100.0, 100.0]     # the other tape
    assert {c[2] for c in b.calls} == {"yearly_eq", "monthly_eq"}


def test_a_case_that_cannot_be_extracted_is_reported_with_its_reason(tmp_path, capsys):
    """The failing case: targets that name no tape, for a backend that needs one."""
    b = _TapedBackend()
    targets = {"leaf": _target("leaf", "VEGC", compartment="leaf")}
    sim, cases = se._load_ensemble_simulated_backend(_root(tmp_path), targets, se.ScreeningConfig(), b,
                                                     tmp_path / ".cache.pkl", False, False)
    assert cases == []
    out = capsys.readouterr().out
    assert "2 case(s) could not be extracted" in out and "this model has no default tape" in out


def test_a_model_whose_targets_name_no_tape_gets_the_single_call_it_always_had(tmp_path):
    b = _UntapedBackend()
    targets = {"a": _target("a", "X"), "b": _target("b", "Y")}
    sim, cases = se._load_ensemble_simulated_backend(_root(tmp_path), targets, se.ScreeningConfig(), b,
                                                     tmp_path / ".cache.pkl", False, False)
    assert cases == [1, 2] and sim["a"].ravel().tolist() == [3.0, 3.0]
    assert b.calls == [(("X", "Y"), "h0"), (("X", "Y"), "h0")]


def test_the_results_are_saved_when_each_case_holds_a_one_point_array(tmp_path):
    """The summary writer once formatted the per-case array itself and raised on every adapter round."""
    from tools.optimize_function import OptimizationConfig, optimize_ensemble, save_optimization_results
    targets = {"small": Target(name="small", observed=4.7e-4, uncertainty=0.2),
               "big": Target(name="big", observed=100.0, uncertainty=0.2)}
    simulated = {"small": np.array([[4.6e-4], [9.0e-4]]), "big": np.array([[90.0], [300.0]])}
    cfg = OptimizationConfig(n_top=2, save_plots=False, verbose=False)
    res = optimize_ensemble(simulated, targets, cfg)
    save_optimization_results(res, simulated, tmp_path, prefix="screening")
    text = (tmp_path / "screening_summary.txt").read_text()
    assert "Sim=   0.00046" in text and "Sim=        90" in text          # the small value is not printed as 0.00
