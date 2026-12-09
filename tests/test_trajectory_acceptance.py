"""A sequence emulator's acceptance report, and what stops it being promoted or packaged.

visibility: public

`trajectory_acceptance` builds the report of a trajectory surrogate through `summarise_per_case_r2`,
and records the scope it claims, the protocol its verdict was measured on, and whether that verdict
was read on the build's final test (docs/49_Surrogate_Build_Loop_Plan.md, Section 6.2). The
promotion and packaging tools read `promotion_refusals`. Every test here asserts a way something
must REFUSE, beside a complete report that must not be refused.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from models.surrogate.spec import Provenance, SurrogateSpec, TargetSpec       # noqa: E402
from models.surrogate.tiers import S1Surrogate                                # noqa: E402
from models.surrogate.validate import (mark_superseded, promotion_refusals,   # noqa: E402
                                       report_passed, trajectory_acceptance)
import tools.promote_surrogate as ps                                          # noqa: E402

RNG = np.random.default_rng(11)


def _traj(noise=0.05, n=30, t=200):
    s = np.sin(np.linspace(0, 12, t))[None, :] * RNG.uniform(1, 3, (n, 1)) + RNG.uniform(0, 5, (n, 1))
    return {"GPP": s, "RA": 0.4 * s}, {"GPP": s + noise * RNG.standard_normal(s.shape),
                                       "RA": 0.4 * s + noise * RNG.standard_normal(s.shape)}


def _saved(d: Path) -> Path:
    spec = SurrogateSpec(name="t", use_mode="online_inference", tier="S1", input_names=("a", "b"),
                         input_lower=(0.0, 0.0), input_upper=(1.0, 1.0), targets=(TargetSpec(name="y"),),
                         provenance=Provenance(model="m"))
    X = RNG.random((60, 2))
    S1Surrogate(spec, learner="ridge").fit(X, X[:, :1]).save(d)
    return d


def _report(d: Path, **kw) -> dict:
    truth, pred = _traj()
    args = dict(scope="new conditions", protocol="withheld conditions")
    if kw.pop("final", True):
        args["final_test"] = {"partition": {"cases": "all", "periods": [["2022-01-01", "2023-12-31"]]},
                              "weights_sha": ps.artifact_digests(d), "read_at": "2026-10-28T12:00:00"}
    args.update(kw)
    rep = asdict(trajectory_acceptance(truth, pred, **args))
    (d / "acceptance.json").write_text(json.dumps(rep, default=float))
    return rep


def _promote(d: Path, force=False):
    return ps.cmd_promote(d, argparse.Namespace(basis="checked the trajectories against EcoSIM",
                                                reviewed_by="tester", force=force))


# ------------------------------------------------------------------------- the writer

def test_the_writer_scores_within_cases_and_records_what_the_verdict_means():
    truth, pred = _traj()
    rep = trajectory_acceptance(truth, pred, scope="training conditions", protocol="held-out cases")
    assert rep.passed
    assert all(b["r2_normalisation"] == "within_case" for b in rep.per_target.values())
    ov = rep.overall
    assert (ov["scope"], ov["protocol"], ov["read_on"], ov["target_kind"]) == \
        ("training conditions", "held-out cases", "validation", "trajectory")
    assert ov["final_test"] is None and any("VALIDATION" in n for n in rep.notes)


def test_the_writer_fails_closed_on_a_missing_prediction_and_on_skill_below_the_bar():
    truth, pred = _traj()
    pred["GPP"] = pred["GPP"].copy()
    pred["GPP"][3, 10] = np.nan
    rep = trajectory_acceptance(truth, pred, scope="new conditions", protocol="withheld conditions")
    assert rep.verdicts["complete_predictions"] is False and not rep.passed
    truth, poor = _traj(noise=2.0)
    assert not trajectory_acceptance(truth, poor, scope="new conditions", protocol="withheld conditions").passed


def test_the_writer_refuses_an_undeclared_scope_a_ranking_mode_and_an_unhashed_final_test():
    truth, pred = _traj()
    with pytest.raises(ValueError, match="scope"):
        trajectory_acceptance(truth, pred, scope="everything", protocol="held-out cases")
    with pytest.raises(ValueError, match="no pointwise R2 bar"):
        trajectory_acceptance(truth, pred, scope="new conditions", protocol="withheld conditions",
                              use_mode="offline_search")
    with pytest.raises(ValueError, match="weights"):
        trajectory_acceptance(truth, pred, scope="new conditions", protocol="withheld conditions",
                              final_test={"partition": {"cases": "all"}})


# ------------------------------------------------------------------------- what refuses promotion

@pytest.mark.parametrize("label,change,needle", [
    ("no scope", lambda r: r["overall"].pop("scope"), "no scope"),
    ("protocol does not test the scope", lambda r: r["overall"].update(protocol="held-out cases"),
     "does not test its scope"),
    ("read on validation only", lambda r: r["overall"].update(final_test=None), "validation only"),
    ("diagnostic attempt", lambda r: r["overall"].update(diagnostic=True), "DIAGNOSTIC"),
    ("superseded", lambda r: mark_superseded(r, "attempt 5", "a harder test"), "SUPERSEDED"),
])
def test_each_condition_refuses_promotion_and_a_complete_report_is_not_refused(tmp_path, label, change, needle):
    rep = _report(_saved(tmp_path))
    assert promotion_refusals(rep) == [] and report_passed(rep)       # control: complete and passing
    change(rep)
    found = promotion_refusals(rep)
    assert len(found) == 1 and needle in found[0], (label, found)


def test_an_online_inference_report_built_by_hand_without_a_scope_is_refused():
    """The shape every hand-built emulator report had before the writer existed."""
    rep = {"per_target": {}, "overall": {"use_mode": "online_inference", "min_r2": 0.9},
           "verdicts": {"min_r2_percase": True}, "notes": []}
    assert len(promotion_refusals(rep)) == 2


def test_promote_refuses_each_condition_even_with_force_and_accepts_a_complete_report(tmp_path):
    d = _saved(tmp_path)
    rep = _report(d)
    rep["overall"]["final_test"] = None
    (d / "acceptance.json").write_text(json.dumps(rep, default=float))
    with pytest.raises(SystemExit, match="validation only"):
        _promote(d, force=True)
    _report(d)
    assert _promote(d) == 0 and ps.check_promotion(d)[0] is True


def test_promote_refuses_a_final_test_read_on_other_weights(tmp_path):
    d = _saved(tmp_path)
    rep = _report(d)
    rep["overall"]["final_test"]["weights_sha"] = {k: "0" * 16 for k in rep["overall"]["final_test"]["weights_sha"]}
    (d / "acceptance.json").write_text(json.dumps(rep, default=float))
    with pytest.raises(SystemExit, match="read on other weights"):
        _promote(d)


def test_superseding_a_promoted_report_makes_it_unusable_and_says_why(tmp_path):
    d = _saved(tmp_path)
    _report(d)
    _promote(d)
    assert ps.check_promotion(d)[0] is True
    ps.cmd_supersede(d, argparse.Namespace(by="attempt 6, a fresh lattice", reason="fails there"))
    ok, why = ps.check_promotion(d)
    assert ok is False and "SUPERSEDED" in why


def test_the_packager_refuses_a_superseded_report_even_for_review(tmp_path):
    from tools.package_surrogate import package
    d = _saved(tmp_path / "art")
    rep = _report(d)
    mark_superseded(rep, "attempt 6", "a harder test")
    (d / "acceptance.json").write_text(json.dumps(rep, default=float))
    with pytest.raises(SystemExit, match="SUPERSEDED"):
        package(d, tmp_path / "bundle", allow_unpromoted=True)
    assert not (tmp_path / "bundle").exists()


# ------------------------------------------------------------------------- the command

def _write_npz(tmp_path: Path) -> Path:
    import datetime as dt
    dates = [dt.date(2020, 1, 1) + dt.timedelta(days=i) for i in range(4 * 365 + 1)]
    truth, pred = _traj(t=len(dates))
    np.savez(tmp_path / "heldout.npz", pred=np.stack([pred["GPP"], pred["RA"]], 1),
             actual=np.stack([truth["GPP"], truth["RA"]], 1), targets=np.array(["GPP", "RA"]),
             cases=np.arange(30), dates=np.array([d.isoformat() for d in dates]))
    return tmp_path / "heldout.npz"


def _cli(*args):
    return subprocess.run([sys.executable, str(REPO / "scripts" / "write_trajectory_acceptance.py"), *args],
                          capture_output=True, text=True, cwd=REPO)


def test_the_command_reads_the_final_test_once_and_refuses_validation_on_it(tmp_path):
    d = _saved(tmp_path / "art")
    npz = _write_npz(tmp_path)
    base = ["--artifact", str(d), "--pred", str(npz), "--scope", "new conditions",
            "--protocol", "withheld conditions"]
    r = _cli(*base, "--scored-years", "2022", "2023", "--final-test-years", "2022", "2023")
    assert r.returncode != 0 and "touch the final test" in r.stderr          # validation on the final test
    r = _cli(*base, "--scored-years", "2020", "2021", "--final-test-years", "2022", "2023")
    assert r.returncode == 0, r.stderr
    rep = json.loads((d / "acceptance.json").read_text())
    assert rep["overall"]["read_on"] == "validation" and promotion_refusals(rep)
    r = _cli(*base, "--scored-years", "2021", "2023", "--final-test", "--final-test-years", "2022", "2023")
    assert r.returncode != 0 and "not all inside" in r.stderr                 # partly outside the final test
    r = _cli(*base, "--scored-years", "2022", "2023", "--final-test", "--final-test-years", "2022", "2023")
    assert r.returncode == 0, r.stderr
    rep = json.loads((d / "acceptance.json").read_text())
    assert rep["overall"]["final_test"]["weights_sha"] == ps.artifact_digests(d)
    assert promotion_refusals(rep) == []
    r = _cli(*base, "--scored-years", "2022", "2023", "--final-test", "--final-test-years", "2022", "2023")
    assert r.returncode != 0 and "already read" in r.stderr                  # read once
