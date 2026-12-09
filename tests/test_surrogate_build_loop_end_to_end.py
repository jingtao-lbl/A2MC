"""The surrogate build loop, end to end, on a toy ensemble small enough for a CPU.

visibility: public

The gate for stage 3 of `docs/49_Surrogate_Build_Loop_Plan.md`. A toy process model whose output
drops after two cuts a year, on dates that differ every year, so an emulator given only the weather
cannot know when a withheld year was cut. The loop must then run as the plan says:

  attempt 1   weather only; fails on the validation year; the diagnosis shows the post-event signature
  attempt 2   adds the cut schedule, a prescribed driver; passes on validation
  final test  the frozen artifact's acceptance is written once on the final-test year and read once
  exit 1      accepted

and the same build with the limit at 1 ends at exit 4. A build interrupted between `attempt` and
`close-attempt` resumes from `next` with nothing lost or repeated, a save interrupted half way leaves
the previous ledger whole, and the refusals fire: a model-generated input in a non-diagnostic
attempt, a diagnosis on the final test, a diagnosis not checked against the ledger, a second
final-test read.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

torch = pytest.importorskip("torch")

from models.surrogate.sequence import KGMLEmulator                         # noqa: E402
from models.surrogate.spec import Provenance, SurrogateSpec, TargetSpec     # noqa: E402
import tools.surrogate_build_ledger as sbl                                  # noqa: E402

YEARS = range(2001, 2007)                       # 2001-2004 train, 2005 validation, 2006 final test
CUTS = {2001: (100, 200), 2002: (130, 240), 2003: (110, 260), 2004: (150, 210), 2005: (120, 230),
        2006: (140, 250)}
RECOVERY = 45


def _toy(n=40, seed=0):
    rng = np.random.default_rng(seed)
    dates = [dt.date(2001, 1, 1) + dt.timedelta(days=i) for i in range((dt.date(2007, 1, 1) - dt.date(2001, 1, 1)).days)]
    yrs = np.array([d.year for d in dates])
    doy = np.array([d.timetuple().tm_yday for d in dates])
    season = 1.0 + 0.15 * np.sin(2 * np.pi * doy / 365.0)
    since = np.full(len(dates), 10_000)
    for k, d in enumerate(dates):
        for c in CUTS[d.year]:
            if 0 <= d.timetuple().tm_yday - c < since[k]:
                since[k] = d.timetuple().tm_yday - c
    recovery = np.where(since < RECOVERY, 0.1 + 0.9 * since / RECOVERY, 1.0)
    X = rng.uniform(0, 1, (n, 2))
    level = (2.0 + 3.0 * X[:, :1]) * (1.0 + 0.2 * X[:, 1:])
    Y = level * season[None, :] * recovery[None, :] + 0.01 * rng.standard_normal((n, len(dates)))
    events = [dt.date(y, 1, 1) + dt.timedelta(days=c - 1) for y in YEARS for c in CUTS[y]]
    return X, Y[:, None, :].astype("f4"), dates, yrs, season, recovery, events


def _fit_and_save(art: Path, X, Y, yrs, drivers, names):
    spec = SurrogateSpec(name="toy", tier="S3", use_mode="online_inference", input_names=["a", "b"],
                         input_lower=(0.0, 0.0), input_upper=(1.0, 1.0),
                         targets=[TargetSpec("Y", observed=1.0)], provenance=Provenance(model="toy"))
    fit = yrs <= 2005                                              # the final test never reaches fit
    m = KGMLEmulator(spec, driver_names=names, time_index=yrs[fit], hidden=16, layers=1, dropout=0.0,
                     epochs=25, batch_size=8, chunk_days=365, random_state=0, device="cpu")
    m.fit(X, None, trajectories=Y[:, :, fit], drivers=drivers[fit], val_steps=(yrs[fit] == 2005),
          val_fraction=0.0, verbose=False)
    m.save(art)
    (art / "fit_info.json").write_text(json.dumps(m.fit_info_, default=float))
    return m.predict_trajectories(X, drivers).astype("f4")


def _npz(path: Path, arr, dates, held=None, key="pred"):
    kw = {key: arr, "targets": np.array(["Y"]), "cases": np.arange(len(arr)),
          "dates": np.array([d.isoformat() for d in dates])}
    if held is not None:
        kw["held"] = held
    np.savez(path, **kw)
    return path


def _run(script, *args):
    r = subprocess.run([sys.executable, str(REPO / script), *map(str, args)], capture_output=True,
                       text=True, cwd=REPO)
    return r


def _ledger(*args):
    return sbl.main([str(a) for a in args])


def _open(led: Path, max_attempts=5):
    decl = led.parents[2] / "config" / "viability.yaml"          # the case's viability declaration
    decl.parent.mkdir(parents=True, exist_ok=True)
    decl.write_text("collapse:\n  rule: none\n")
    _ledger("open", led, "--use-mode", "online_inference", "--scope", "new conditions",
            "--training", "40 cases, 2001-2004", "--validation", "40 cases, 2005",
            "--final-test-years", 2006, 2006, "--input", "a:parameter:toy", "--input", "b:parameter:toy",
            "--input", "season:prescribed driver:toy weather", "--events", "management",
            "--bar", "within-case median R2 >= 0.9 on 2005", "--max-attempts", max_attempts)


def _diagnose(tmp: Path, stem: str, pred_npz: Path, truth_npz: Path, led: Path, events_csv: Path, *extra):
    out = tmp / stem
    r = _run("scripts/diagnose_surrogate.py", "trajectory", "--pred", f"arm={pred_npz}", "--truth", truth_npz,
             "--out", out, "--ledger", led, "--events", events_csv, "--event-window", RECOVERY,
             "--reference-years", 2001, 2004, "--scope", "new conditions", "--fit-dir", f"arm={pred_npz.parent}",
             "--no-figure", *extra)
    return r, out / "diagnosis.json"


def test_the_build_loop_end_to_end(tmp_path):
    X, Y, dates, yrs, season, recovery, events = _toy()
    truth = _npz(tmp_path / "truth.npz", Y, dates, key="traj")
    ev = tmp_path / "cuts.csv"
    with open(ev, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["date"]); w.writerows([[e.isoformat()] for e in events])
    val = yrs == 2005
    led = tmp_path / "case" / "memory" / "surrogate_builds" / "toy_build.json"
    _open(led)
    assert "attempt 1" in sbl.next_action(sbl.load(led))

    # a model-generated input in a non-diagnostic attempt is refused
    with pytest.raises(SystemExit, match="model-generated"):
        _ledger("attempt", led, "--change", "feed the truth", "--bar", "x",
                "--input-added", "Y_lag:model-generated state:the toy model's own output")

    # ---- attempt 1: weather only ---------------------------------------------------------------
    _ledger("attempt", led, "--change", "weather only", "--bar", "within-case median R2 >= 0.9 on 2005",
            "--stem", "a1")
    a1 = tmp_path / "a1"
    P1 = _fit_and_save(a1, X, Y, yrs, season[:, None].astype("f4"), ["season"])
    r, d1 = _diagnose(tmp_path, "a1_diag", _npz(a1 / "heldout.npz", P1, dates, held=val), truth, led, ev)
    assert r.returncode == 0, r.stderr
    rep1 = json.loads(d1.read_text())
    skill1 = rep1["arms"]["arm"]["targets"]["Y"]["within_case"]["r2"]
    conc1 = rep1["arms"]["arm"]["targets"]["Y"]["event_concentration"]["concentration"]
    assert skill1 < 0.9, skill1                                      # fails on validation
    assert "post_event_concentration" in {s["indicator"] for s in rep1["signatures"]}, conc1

    # a diagnosis on the final test is refused, by the command and by the ledger
    r, _ = _diagnose(tmp_path, "a1_on_final", tmp_path / "a1" / "heldout.npz", truth, led, ev,
                     "--scored-years", 2006, 2006)
    assert r.returncode != 0 and "touch the final test" in r.stderr
    forged = tmp_path / "forged.json"
    forged.write_text(json.dumps({"inputs": {"ledger": str(led)}, "scored_periods": [2006]}))
    with pytest.raises(SystemExit, match="in the final test"):
        _ledger("close-attempt", led, "--diagnosis", forged, "--mechanism", "missing driver",
                "--verdict", "failed", "--script", "none", "--skill", "none", "--defect", "none")
    unchecked = tmp_path / "unchecked.json"
    unchecked.write_text(json.dumps({"inputs": {}, "scored_periods": [2005]}))
    with pytest.raises(SystemExit, match="not checked against this build"):
        _ledger("close-attempt", led, "--diagnosis", unchecked, "--mechanism", "missing driver",
                "--verdict", "failed", "--script", "none", "--skill", "none", "--defect", "none")
    with pytest.raises(SystemExit, match="unanswered"):
        _ledger("close-attempt", led, "--diagnosis", d1, "--mechanism", "missing driver", "--verdict", "failed")
    _ledger("close-attempt", led, "--diagnosis", d1, "--mechanism", "missing driver", "--verdict", "failed",
            "--script", "none", "--skill", "none", "--defect", "none")
    assert "attempt 2" in sbl.next_action(sbl.load(led))

    # ---- attempt 2, interrupted after it opens: resume from `next`, nothing repeated -------------
    _ledger("attempt", led, "--change", "add the cut schedule as a prescribed driver",
            "--bar", "within-case median R2 >= 0.9 on 2005 and post-cut concentration near 1", "--stem", "a2",
            "--input-added", "recovery:prescribed driver:the management file's cut dates")
    resumed = sbl.load(led)                                          # a fresh process reads the file
    assert "close attempt 2" in sbl.next_action(resumed) and len(resumed["attempts"]) == 2
    with pytest.raises(SystemExit, match="still open"):
        _ledger("attempt", led, "--change", "again", "--bar", "x")
    a2 = tmp_path / "a2"
    M2 = np.column_stack([season, recovery]).astype("f4")
    P2 = _fit_and_save(a2, X, Y, yrs, M2, ["season", "recovery"])
    r, d2 = _diagnose(tmp_path, "a2_diag", _npz(a2 / "heldout.npz", P2, dates, held=val), truth, led, ev)
    assert r.returncode == 0, r.stderr
    rep2 = json.loads(d2.read_text())
    skill2 = rep2["arms"]["arm"]["targets"]["Y"]["within_case"]["r2"]
    assert skill2 >= 0.9 and skill2 > skill1, (skill1, skill2)
    _ledger("close-attempt", led, "--diagnosis", d2, "--mechanism", "missing driver",
            "--verdict", "passed on validation", "--script", "none", "--skill", "none", "--defect", "none")
    assert "final-test" in sbl.next_action(sbl.load(led))

    # ---- the final test, read once ---------------------------------------------------------------
    pred_final = _npz(tmp_path / "a2_final.npz", P2, dates, key="pred")
    r = _run("scripts/write_trajectory_acceptance.py", "--artifact", a2, "--pred", pred_final, "--truth", truth,
             "--scope", "new conditions", "--protocol", "withheld conditions", "--protocol-detail", "2006 withheld",
             "--scored-years", 2006, 2006, "--final-test", "--ledger", led)
    assert r.returncode == 0, r.stderr
    _ledger("final-test", led, "--artifact", a2)
    assert sbl.load(led)["final_test_read"]["passed"] is True
    with pytest.raises(SystemExit, match="already been read"):
        _ledger("final-test", led, "--artifact", a2)
    _ledger("exit", led, "--exit", 1, "--evidence", "final test 2006 passed", "--script", "none",
            "--skill", "none", "--defect", "none")
    done = sbl.load(led)
    assert done["exit"]["n"] == 1 and [a["verdict"] for a in done["attempts"]] == ["failed", "passed on validation"]
    with pytest.raises(SystemExit, match="already ended"):
        _ledger("attempt", led, "--change", "x", "--bar", "x")
    from tools.promote_surrogate import check_promotion  # noqa: F401 -- promotion is Step 12, a human act
    from models.surrogate.validate import promotion_refusals
    assert promotion_refusals(json.loads((a2 / "acceptance.json").read_text())) == []


def test_the_same_build_with_a_limit_of_one_ends_at_exit_4(tmp_path):
    led = tmp_path / "case" / "memory" / "surrogate_builds" / "limited.json"
    _open(led, max_attempts=1)
    _ledger("attempt", led, "--change", "weather only", "--bar", "within-case median R2 >= 0.9")
    d = tmp_path / "diag.json"
    d.write_text(json.dumps({"inputs": {"ledger": str(led)}, "scored_periods": [2005]}))
    _ledger("close-attempt", led, "--diagnosis", d, "--mechanism", "missing driver", "--verdict", "failed",
            "--script", "none", "--skill", "none", "--defect", "none")
    nxt = sbl.next_action(sbl.load(led))
    assert "limit" in nxt and "exit 4" in nxt and "exit 3" not in nxt    # a missing driver has no exit of its own
    with pytest.raises(SystemExit, match="limit"):
        _ledger("attempt", led, "--change", "add the driver", "--bar", "x")
    with pytest.raises(SystemExit, match="passed final-test"):
        _ledger("exit", led, "--exit", 1, "--evidence", "x", "--script", "none", "--skill", "none", "--defect", "none")
    _ledger("exit", led, "--exit", 4, "--evidence", "one attempt, failed", "--script", "none",
            "--skill", "none", "--defect", "none")
    assert sbl.load(led)["exit"]["last_mechanism"] == "missing driver"


def test_at_the_limit_a_mechanism_with_its_own_exit_is_named_before_exit_4(tmp_path):
    """Exit 4 is the limit with none of the other exits reached; extrapolation in conditions routes to
    exit 3 or 5 even at the limit, so `next` must not advise exit 4 alone."""
    led = tmp_path / "case" / "memory" / "surrogate_builds" / "lim_extrap.json"
    _open(led, max_attempts=1)
    _ledger("attempt", led, "--change", "split by weather year", "--bar", "R2 >= 0.9 on unseen years")
    d = tmp_path / "diag.json"
    d.write_text(json.dumps({"inputs": {"ledger": str(led)}, "scored_periods": [2005]}))
    _ledger("close-attempt", led, "--diagnosis", d, "--mechanism", "extrapolation in conditions", "--verdict",
            "failed", "--script", "none", "--skill", "none", "--defect", "none")
    nxt = sbl.next_action(sbl.load(led))
    assert "exit 3 or exit 5" in nxt and "exit 4" in nxt


def test_a_save_interrupted_half_way_leaves_the_previous_ledger_whole(tmp_path, monkeypatch):
    led = tmp_path / "case" / "memory" / "surrogate_builds" / "b.json"
    _open(led)
    before = led.read_text()

    def boom(*a, **k):
        raise KeyboardInterrupt("killed mid-save")
    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(KeyboardInterrupt):
        _ledger("attempt", led, "--change", "x", "--bar", "y")
    assert led.read_text() == before and json.loads(before)["attempts"] == []


def test_exit_3_writes_the_hand_off_into_the_case_state(tmp_path):
    case = tmp_path / "case"
    led = case / "memory" / "surrogate_builds" / "e3.json"
    _open(led)
    with pytest.raises(SystemExit, match="handoff"):
        _ledger("exit", led, "--exit", 3, "--evidence", "x", "--script", "none", "--skill", "none", "--defect", "none")
    _ledger("exit", led, "--exit", 3, "--evidence", "every withheld year fails without event concentration",
            "--handoff", "vary the forcing record across cases", "--state-round", 2,
            "--script", "none", "--skill", "none", "--defect", "none")
    st = json.loads((case / "memory" / "workflow_state_offline_r02.json").read_text())
    assert any("vary the forcing record" in json.dumps(t) for t in st.get("open_threads", st.get("threads", [])))


def test_reopen_withdraws_an_exit_with_its_reason_and_refuses_what_it_must(tmp_path):
    """A later measurement can take an exit's ground away. Catches: a reopening with no reason or no
    decider, the withdrawn exit dropped from the record, a reopened build allowed past its limit, and
    an accepted build reopened."""
    led = tmp_path / "case" / "memory" / "surrogate_builds" / "re.json"
    _open(led, max_attempts=2)
    with pytest.raises(SystemExit, match="no exit to withdraw"):
        _ledger("reopen", led, "--reason", "x", "--decided-by", "PI")
    _ledger("attempt", led, "--change", "weather only", "--bar", "R2 >= 0.9 on unseen years")
    d = tmp_path / "diag.json"
    d.write_text(json.dumps({"inputs": {"ledger": str(led)}, "scored_periods": [2005]}))
    _ledger("close-attempt", led, "--diagnosis", d, "--mechanism", "extrapolation in conditions", "--verdict",
            "failed", "--script", "none", "--skill", "none", "--defect", "none")
    _ledger("exit", led, "--exit", 3, "--evidence", "2005 is new weather", "--handoff", "vary the weather",
            "--script", "none", "--skill", "none", "--defect", "none")
    with pytest.raises(SystemExit, match="ended at exit 3"):
        _ledger("attempt", led, "--change", "y", "--bar", "z")
    with pytest.raises(SystemExit, match="--reason"):
        _ledger("reopen", led, "--decided-by", "PI")
    with pytest.raises(SystemExit, match="--decided-by"):
        _ledger("reopen", led, "--reason", "a joint check found 2005 ordinary")
    _ledger("reopen", led, "--reason", "a joint check found 2005 ordinary", "--decided-by", "PI")
    rec = sbl.load(led)
    assert rec["exit"] is None and rec["withdrawn_exits"][0]["n"] == 3
    assert rec["withdrawn_exits"][0]["evidence"] == "2005 is new weather" and rec["withdrawn_exits"][0]["decided_by"] == "PI"
    assert "attempt 2" in sbl.next_action(rec)
    _ledger("attempt", led, "--change", "a management-timing driver", "--bar", "z")          # allowed again
    _ledger("close-attempt", led, "--diagnosis", d, "--mechanism", "missing driver", "--verdict", "failed",
            "--script", "none", "--skill", "none", "--defect", "none")
    _ledger("exit", led, "--exit", 4, "--evidence", "two attempts, failed", "--script", "none", "--skill", "none",
            "--defect", "none")
    with pytest.raises(SystemExit, match="attempts are used"):
        _ledger("reopen", led, "--reason", "x", "--decided-by", "PI")
    acc = tmp_path / "case" / "memory" / "surrogate_builds" / "acc.json"
    _open(acc)
    led_acc = sbl.load(acc)
    led_acc["exit"] = {"n": 1, "name": sbl.EXITS[1]}
    acc.write_text(json.dumps(led_acc))
    with pytest.raises(SystemExit, match="accepted the artifact"):
        _ledger("reopen", acc, "--reason", "x", "--decided-by", "PI")


def test_close_attempt_REFUSES_a_diagnosis_silent_on_blind_windows():
    gap = sbl._diagnosis_window_gap
    base = {"kind": "trajectory", "arms": {"arm": {"targets": {"Y": {}}}}}
    assert "does not report" in gap(base)
    unknown = {"kind": "trajectory", "arms": {"arm": {"window_layout": {"applies": None, "why": "pass --window-steps"},
                                                      "targets": {"Y": {}}}}}
    assert "unknown" in gap(unknown) and "--window-steps" in gap(unknown)
    missing = {"kind": "trajectory", "arms": {"arm": {"window_layout": {"applies": True}, "targets": {"Y": {}}}}}
    assert "no window-reset estimate" in gap(missing)
    done = {"kind": "trajectory", "arms": {"arm": {"window_layout": {"applies": True},
                                                   "targets": {"Y": {"window_reset": {}}}}}}
    carried = {"kind": "trajectory", "arms": {"arm": {"window_layout": {"applies": False}, "targets": {"Y": {}}}}}
    assert gap(done) is None and gap(carried) is None and gap({"kind": "ranking"}) is None   # controls


def test_a_build_opens_without_a_viability_declaration_and_records_the_default(tmp_path):
    """No declaration file is the default, collapse rule none (viability.py): the build opens and its
    ledger says no file was read, with no hash of a file that does not exist. Against the previous
    code the build refused to open with "no viability declaration"."""
    led = tmp_path / "case" / "memory" / "surrogate_builds" / "undeclared.json"
    _ledger("open", led, "--use-mode", "online_inference", "--scope", "new conditions",
            "--training", "x", "--validation", "y", "--no-final-test-yet", "none drawn",
            "--events", "management", "--bar", "R2 >= 0.9")
    v = sbl.load(led)["viability"]
    assert v["declaration"] is None and v["collapse"] == {"rule": "none"} and "sha256" not in v
    assert "no file at" in v["default"]
    declared = tmp_path / "case2" / "memory" / "surrogate_builds" / "declared.json"
    _open(declared)                                                # control: a file is read and hashed
    w = sbl.load(declared)["viability"]
    assert w["collapse"] == {"rule": "none"} and w["declaration"] and len(w["sha256"]) == 64


def test_a_build_refuses_a_given_declaration_path_that_does_not_exist_even_when_backfilled(tmp_path):
    """A misspelled --viability must not open a build on the default. --backfill tolerates a build
    that predates the rule, not a mistake in the command. Against the previous code both opened."""
    for extra in ((), ("--backfill",)):
        led = tmp_path / "case" / "memory" / "surrogate_builds" / f"typo{len(extra)}.json"
        with pytest.raises(SystemExit, match="does not exist"):
            _ledger("open", led, "--use-mode", "online_inference", "--scope", "new conditions",
                    "--training", "x", "--validation", "y", "--no-final-test-yet", "none drawn",
                    "--events", "management", "--bar", "R2 >= 0.9",
                    "--viability", tmp_path / "case" / "config" / "viabilty.yaml", *extra)
        assert not led.exists()
