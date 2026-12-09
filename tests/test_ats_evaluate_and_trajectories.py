"""Tests for the ATS case evaluator and the ATS trajectory extractor.

visibility: public

`tools/ats_evaluate_case.py` and `scripts/extract_ats_trajectories.py` implement no reduction:
both go through `ATSBackend`. So the tests ask that what they return and write IS the backend's,
on case directories holding an observation file in ATS's own format, and that each refusal is a
refusal: a target field dropped on the way to the backend, a run that stops before the window's
last measured day, a row written that the scorer would not reproduce, a target name the file does
not have. The published reference run is scored where it is on the machine.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_ats_evaluate_and_trajectories.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from models.ats.backend import ATSBackend  # noqa: E402
from scripts import extract_ats_trajectories as traj  # noqa: E402
from tools import ats_evaluate_case as ev  # noqa: E402

# The observation-file writer and the target of the backend's own tests, so these cases are in
# the format those tests already hold the backend to.
_spec = importlib.util.spec_from_file_location("ats_discharge_helpers",
                                               REPO / "tests/test_ats_discharge_series.py")
h = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(h)

REF_CASE = Path("/global/cfs/cdirs/m4218/jingtao/HubbardBrook_W1/unpacked/RTM/base_case")
REF_TARGETS = REPO / "use_cases/ATS_HBEF/validation/targets.yaml"


@pytest.fixture()
def world(tmp_path):
    """A targets file with one series target, and three cases: exact, 30% high, and cut short."""
    target = h._target(h._obs(tmp_path, h.OBS))
    tfile = tmp_path / "targets.yaml"
    tfile.write_text(yaml.safe_dump({
        "cost_config": {"error_method": "relative_error", "aggregation_method": "rmsre"},
        "targets": {"q": {k: v for k, v in target.items() if k != "name"},
                    "recorded_only": {"observed": 3.0, "description": "no variable: not scorable"}}}))
    root = tmp_path / "ens"
    h._case_with_observation(root / "c_case1", h.OBS)
    h._case_with_observation(root / "c_case2", h.OBS * 1.3)
    h._case_with_observation(root / "c_case3", h.OBS[: len(h.OBS) // 2])     # stops early
    return {"targets": tfile, "root": root, "target": target, "tmp": tmp_path}


# ------------------------------------------------------------------------------- the evaluator

def test_a_target_reaches_the_backend_with_every_field_as_written(world):
    targets = ev.targets_from_yaml(world["targets"])
    assert [t["name"] for t in targets] == ["q"]                  # the one without a variable is left out
    for field in ATSBackend.TARGET_FIELDS + ("variable", "window", "observed_series_file", "reduce"):
        if field in world["target"]:
            assert targets[0][field] == world["target"][field], field


def test_the_score_is_the_backends(world):
    targets = ev.targets_from_yaml(world["targets"])
    be = ATSBackend()
    for case, exact in (("c_case1", True), ("c_case2", False)):
        total, errors, sim = ev.evaluate_ats_case(world["root"] / case, targets)
        direct = be.reduce_derived(be.extract_history_variables(world["root"] / case, ["surface-water_flux"]),
                                   targets[0], "discharge_series")
        assert sim["q"] == pytest.approx(direct, rel=1e-12)
        assert (sim["q"] == pytest.approx(1.0, abs=1e-9)) is exact      # 1 + cost, and cost 0 when exact
        assert errors["q"] == pytest.approx(sim["q"] - 1.0, abs=1e-12) and total == pytest.approx(errors["q"])


def test_the_series_metrics_are_the_backends(world):
    targets = ev.targets_from_yaml(world["targets"])
    m = ev.series_metrics(world["root"] / "c_case2", targets)["q"]
    be = ATSBackend()
    want = be.discharge_series_metrics(
        be.extract_history_variables(world["root"] / "c_case2", ["surface-water_flux"]), targets[0])
    assert m == want and m["n"] == len(h.OBS) and m["kge"] < 1.0


def test_the_cli_prints_the_metrics_and_refuses_a_run_cut_short(world, capsys):
    assert ev._cli([str(world["root"] / "c_case2"), "--targets", str(world["targets"])]) == 0
    out = capsys.readouterr().out
    assert "NSE" in out and "KGE" in out and "total_cost (rmsre)" in out
    assert ev._cli([str(world["root"] / "c_case3"), "--targets", str(world["targets"])]) == 1
    assert "could not be scored" in capsys.readouterr().err
    assert ev._cli([str(world["root"] / "no_such_case"), "--targets", str(world["targets"])]) == 1


# --------------------------------------------------------------------------------- trajectories

def _extract(world, *extra, last=3):
    out = world["tmp"] / "traj.npz"
    rc = traj.main(["--run-root", str(world["root"]), "--case-pattern", "c_case{N}", "--first", "1",
                    "--last", str(last), "--targets-file", str(world["targets"]), "--out", str(out),
                    "--workers", "1", *extra])
    return rc, out


def test_each_row_is_the_backends_series_and_a_short_run_is_dropped(world, capsys):
    rc, out = _extract(world)
    assert rc == 0
    z = np.load(out)
    assert z["cases"].tolist() == [1, 2]                           # case 3 stops early: dropped
    assert z["targets"].tolist() == ["q"] and z["traj"].shape == (2, 1, len(h.OBS))
    be = ATSBackend()
    al = be.discharge_series(be.extract_history_variables(world["root"] / "c_case2", ["surface-water_flux"]),
                             ev.targets_from_yaml(world["targets"])[0])
    assert np.allclose(z["traj"][1, 0], al["simulated"], rtol=1e-6)
    assert np.allclose(z["observed"][0], al["observed"], rtol=1e-6)
    assert z["dates"].tolist() == [str(d) for d in al["days"]]
    assert np.allclose(z["traj"][1, 0] / z["traj"][0, 0], 1.3, rtol=1e-5)
    text = capsys.readouterr().out
    assert "dropped case 3" in text and "kept 2  dropped 1" in text


def test_nothing_is_written_when_a_row_does_not_reproduce_the_scorer(world, monkeypatch, capsys):
    real = ATSBackend.discharge_series_metrics

    def other(self, extracted, target):
        m = dict(real(self, extracted, target))
        m["nse"] = m["nse"] - 0.25                       # the scorer now says something else
        return m
    monkeypatch.setattr(ATSBackend, "discharge_series_metrics", other)
    rc, out = _extract(world)
    assert rc == 1 and not out.exists()
    assert "do not reproduce the scorer" in capsys.readouterr().err
    rc, out = _extract(world, "--check", "0")            # asked not to check: written
    assert rc == 0 and out.exists()


def test_an_unknown_target_and_a_file_with_no_series_target_stop(world, tmp_path):
    assert _extract(world, "--targets", "no_such_target")[0] == 2
    bare = tmp_path / "bare.yaml"
    bare.write_text(yaml.safe_dump({"targets": {"x": {"variable": "v", "reduce": "mean", "observed": 1.0}}}))
    rc = traj.main(["--run-root", str(world["root"]), "--case-pattern", "c_case{N}", "--first", "1",
                    "--last", "1", "--targets-file", str(bare), "--out", str(tmp_path / "o.npz")])
    assert rc == 2


def test_no_case_readable_is_an_error(world):
    rc, out = _extract(world, last=0)
    assert rc == 1 and not out.exists()


ref = pytest.mark.skipif(not (REF_CASE.is_dir() and REF_TARGETS.is_file()),
                         reason="the published reference run is not on this machine")


@ref
def test_the_published_reference_run_scores_as_the_targets_file_records():
    """The case's targets file records NSE 0.67, KGE 0.78 and rescaled KGE 0.85 for this run."""
    targets = ev.targets_from_yaml(REF_TARGETS)
    m = ev.series_metrics(REF_CASE, targets)["outlet_discharge"]
    assert (round(m["nse"], 2), round(m["kge"], 2), round(m["kge_rescaled"], 2)) == (0.67, 0.78, 0.85)
    total, errors, sim = ev.evaluate_ats_case(REF_CASE, targets)
    assert sim["outlet_discharge"] == pytest.approx(1.0 + (1.0 - m["kge"]), rel=1e-9)
