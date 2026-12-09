"""The closed loop, `tools/bayesian_optimization/bo_closed_loop.py` (docs/42 stage S4).

visibility: public

A synthetic three-parameter ensemble drives the real S3 propose step; the physics model is stood
in for by writing each batch's Y matrix from a known function (`ingest --y-batch`). What is
tested is the loop's bookkeeping and judgement, each written so that it fails if the behaviour it
names is removed: the V0 control is appended to batch 1 and never trained on; a control that does
not reproduce the training row halts the loop; ingested picks join the next fit under new case
numbers; each stopping rule fires when its condition holds and not otherwise, PLATEAU only when
BOTH of its conditions hold; a batch ledgered on another binary, or under another job id than the
one watched, is refused; a pick collapsed by the case's declared rule is never a SUCCESS, and an
unresolved pick is refused with its route and not counted; and steps out of order are refused. The submission
path is tested for what the run gate needs: stage archives the launcher and a namelist into the
stem's submit_scripts/, submit prints ONE command with tools/submit_run.py on it rather than a
script that would hide it, and watch gives the watcher the task-log dir and the settle hook.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.bayesian_optimization import bo_closed_loop as L  # noqa: E402

pytestmark = pytest.mark.filterwarnings("ignore::sklearn.exceptions.ConvergenceWarning",
                                        "ignore:.*unstamped provenance")

LOWER = np.array([0.0, 0.0, 0.0])
UPPER = np.array([1.0, 1.0, 1.0])
N = 40
OBS = {"T1": 2.0, "T2": 7.0, "T3": 1.0}     # T2 is out of the model's reach (at most 6)
UNC = {"T1": 0.1, "T2": 0.1, "T3": 0.2}
Q = 3


def model(x):
    """The stand-in physics: smooth, and T2 cannot reach its band (at most 6.0 against 7.0 - 10%),
    so no parameter set is feasible and only an explicit override can trigger SUCCESS."""
    return {"T1": 2.0 * (0.7 + 0.5 * x[0]), "T2": 5.0 * (1.2 - 0.5 * x[1]),
            "T3": 1.0 * (0.6 + 0.8 * x[2]), "guard": 100.0 * x[0]}


def _write_y(path, rows, cols=("T1", "T2", "T3", "guard")):
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["case", "status"] + list(cols))
        for c, st, y in rows:
            w.writerow([c, st] + [y[k] for k in cols])


@pytest.fixture()
def env(tmp_path):
    d = tmp_path
    case = d / "use_cases" / "Synth_Case"
    (case / "memory").mkdir(parents=True)
    (d / "params.csv").write_text("name,pft,lower_bound,upper_bound\nA,1,0,1\nB,1,0,1\nC,0,0,1\n")
    (d / "targets.yaml").write_text("model: synthmodel\ntargets:\n" + "".join(
        f"  {k}: {{observed: {OBS[k]}, uncertainty: {UNC[k]}}}\n" for k in OBS)
        + "  guard: {observed: 50.0, uncertainty: 1.0, scored: false}\n")
    X = np.random.default_rng(7).uniform(size=(N, 3))
    np.savetxt(d / "X.txt", X)
    _write_y(d / "Y.csv", [(c, "COMPLETED", model(X[c - 1])) for c in range(1, N + 1)])
    (d / "round.sh").write_text("export A2MC_CASE_NAME_PATTERN='Synth_case{N}'\n")
    (d / "bin").mkdir()
    (d / "bin" / "synth_v1").mkdir()
    (d / "bin" / "synth_v1" / "model.x").write_text("binary")
    (d / "manifest.json").write_text(json.dumps({"_archive_root": str(d / "bin"), "archives": [
        {"label": "synth_v1", "sha256": "0" * 64, "binary": "model.x", "source": "synth@abcdef1"}]}))
    (d / "launcher.sh").write_text("#!/bin/bash\n")
    _write_decl(case, {"rule": "none"})
    return {"d": d, "case": case, "X": X}


def _write_decl(case, collapse):
    """The case's viability declaration, at its default place."""
    import yaml
    (case / "config").mkdir(exist_ok=True)
    (case / "guard_hist.png").write_bytes(b"\x89PNG")
    (case / "config" / "viability.yaml").write_text(yaml.safe_dump({"collapse": collapse}))


def _loop(env):
    return env["case"] / "memory" / "phase_results" / "20261022z_bo_loop_r03"


def _init(env, *extra, budget=50, delta=0.01, k=2, eps=0.05):
    d = env["d"]
    argv = ["init", "--case-dir", str(env["case"]), "--round", "3", "--loop-dir", str(_loop(env)),
            "--x-matrix", str(d / "X.txt"), "--y-matrix", str(d / "Y.csv"),
            "--param-list", str(d / "params.csv"), "--targets", str(d / "targets.yaml"),
            "--round-config", str(d / "round.sh"), "--training-binary", "synth_v1",
            "--binary-manifest", str(d / "manifest.json"), "--launcher", str(d / "launcher.sh"),
            "--only", "T1,T2,T3", "--q", str(Q), "--n-cand", "64",
            "--budget-runs", str(budget), "--plateau-delta", str(delta), "--plateau-k", str(k),
            "--plateau-eps", str(eps)] + list(extra)
    assert L.main(argv) == 0
    return str(L.state_path(env["case"], 3))


def _batch_y(env, state, path, *, v0_shift=0.0, override=None, status=None):
    """The stand-in physics for the current batch: rows 1..n from `model`, the V0 row optionally
    shifted, any pick's values optionally overridden."""
    s = json.loads(Path(state).read_text())
    b = s["batches"][-1]
    P = np.loadtxt(b["matrix"], ndmin=2)
    rows = []
    for i in range(1, len(P) + 1):
        y = model(P[i - 1])
        if b["has_v0"] and i == len(P):
            y = {k: v * (1 + v0_shift) if k != "guard" else v for k, v in y.items()}
        if override and i in override:
            y.update(override[i])
        rows.append((i, (status or {}).get(i, "COMPLETED"), y))
    _write_y(path, rows)
    return path


def _ready(state):
    """Stand in for stage + submit + watch, which need the model's materialiser and the scheduler."""
    s = json.loads(Path(state).read_text())
    s["batches"][-1].update(status="watching", record="BOloop_r03_b%02d" % s["batches"][-1]["k"],
                            run_root="unused", case_pattern="Synth_case{N}", job_id="1")
    Path(state).write_text(json.dumps(s))


def _state(state):
    return json.loads(Path(state).read_text())


def test_init_records_the_incumbent_and_refuses_a_second_loop(env):
    state = _init(env)
    s = _state(state)
    V = [max(abs(model(env["X"][c])[k] - OBS[k]) / (UNC[k] * OBS[k]) for k in OBS) for c in range(N)]
    assert s["base"]["V_star_case"] == int(np.argmin(V)) + 1
    assert s["base"]["V_star"] == pytest.approx(min(V))
    assert s["config"]["v0_case"] == s["base"]["V_star_case"]
    with pytest.raises(SystemExit):
        _init(env)


def test_batch_1_carries_the_v0_row_and_trains_on_the_base_only(env):
    state = _init(env)
    assert L.main(["propose", "--state", state]) == 0
    b = _state(state)["batches"][0]
    P = np.loadtxt(b["matrix"], ndmin=2)
    assert b["has_v0"] and b["n_rows"] == Q + 1 and b["n_picks"] == Q
    np.testing.assert_array_equal(P[-1], env["X"][_state(state)["config"]["v0_case"] - 1])
    assert len(np.loadtxt(Path(b["dir"]) / "train_x.txt", ndmin=2)) == N
    assert b["p_feasible_max_admissible"] is not None


def test_ingested_picks_join_the_next_fit_and_the_v0_row_does_not(env, tmp_path):
    state = _init(env)
    L.main(["propose", "--state", state])
    _ready(state)
    assert L.main(["ingest", "--state", state, "--y-batch", str(_batch_y(env, state, tmp_path / "y1.csv"))]) == 0
    s = _state(state)
    b = s["batches"][0]
    assert b["status"] == "ingested" and b["v0_gate"]["passed"]
    assert [r["case"] for r in b["rows"] if r["role"] == "pick"] == list(range(N + 1, N + Q + 1))
    assert s["runs_used"] == Q + 1
    assert L.main(["propose", "--state", state]) == 0
    b2 = _state(state)["batches"][1]
    assert not b2["has_v0"] and b2["n_rows"] == Q
    tx = np.loadtxt(Path(b2["dir"]) / "train_x.txt", ndmin=2)
    assert len(tx) == N + Q                                    # the V0 row was not added
    np.testing.assert_array_equal(tx[N:], np.loadtxt(b["matrix"], ndmin=2)[:Q])
    ty = list(csv.DictReader(open(Path(b2["dir"]) / "train_y.csv")))
    assert [int(r["case"]) for r in ty[-Q:]] == list(range(N + 1, N + Q + 1))


def test_a_v0_control_that_does_not_reproduce_halts_the_loop(env, tmp_path):
    state = _init(env)
    L.main(["propose", "--state", state])
    _ready(state)
    y = _batch_y(env, state, tmp_path / "y1.csv", v0_shift=1e-3)
    assert L.main(["ingest", "--state", state, "--y-batch", str(y)]) == L.VERDICT_EXIT
    s = _state(state)
    assert s["batches"][0]["status"] == "v0_failed" and s["verdict"]["rule"] == "HALTED"
    with pytest.raises(SystemExit):
        L.main(["propose", "--state", state])


def test_success_fires_on_a_physics_V_at_or_below_one(env, tmp_path):
    state = _init(env)
    L.main(["propose", "--state", state])
    _ready(state)
    y = _batch_y(env, state, tmp_path / "y1.csv", override={2: dict(OBS)})
    assert L.main(["ingest", "--state", state, "--y-batch", str(y)]) == L.VERDICT_EXIT
    v = _state(state)["verdict"]
    assert v["rule"] == "SUCCESS" and v["V"] == pytest.approx(0.0)


def test_success_does_not_fire_on_a_collapsed_row_at_the_observation(env, tmp_path):
    """A pick that lands on the observation but whose declared collapse state holds (here the
    unscored `guard` at zero). Catches: a collapsed row taken for a usable result because it
    finished and its targets are finite, the old status rule."""
    _write_decl(env["case"], {"state": "guard", "condition": "<=", "value": 0.0,
                              "meaning": "the guard state is exhausted", "evidence": "guard_hist.png",
                              "approved": "2026-10-30", "min_collapsed_runs": 1})
    state = _init(env)
    L.main(["propose", "--state", state])
    _ready(state)
    y = _batch_y(env, state, tmp_path / "y1.csv", override={2: dict(OBS, guard=0.0)})
    L.main(["ingest", "--state", state, "--y-batch", str(y)])
    s = _state(state)
    assert (s.get("verdict") or {}).get("rule") != "SUCCESS"
    row = s["batches"][0]["rows"][1]
    assert row["label"] == "collapsed" and row["viable"] is False and row["V"] == pytest.approx(0.0)
    assert s["config"]["viability"].endswith("viability.yaml")


def test_an_unresolved_pick_is_refused_with_its_route_and_not_counted(env, tmp_path, capsys):
    """The PI's rule: a crashed run is fixed and rerun, and trains nothing. Catches: a FAILED pick
    ingested as a non-viable result (the old status rule), the refusal without its route, and the
    refused batch counted against the budget or marked ingested."""
    state = _init(env)
    L.main(["propose", "--state", state])
    _ready(state)
    y = _batch_y(env, state, tmp_path / "y1.csv", override={2: dict(OBS)}, status={2: "FAILED"})
    capsys.readouterr()
    with pytest.raises(SystemExit):
        L.main(["ingest", "--state", state, "--y-batch", str(y)])
    err = capsys.readouterr().err
    assert "1 crash (cases batch row 2)" in err and "model-evolution" in err, err
    s = _state(state)
    assert s["batches"][0]["status"] == "watching" and s["runs_used"] == 0 and not s.get("verdict")


def test_init_without_a_viability_declaration_runs_with_no_classifier(env, capsys):
    """A case with no declaration is read as `collapse: {rule: none}` (viability.py); the loop
    starts. Against the previous code init refused with "no viability declaration"."""
    (env["case"] / "config" / "viability.yaml").unlink()
    state = _init(env)
    assert "no viability declaration" not in capsys.readouterr().err
    # `propose` hands the stored default place on to bo_loop, which must accept it as the default
    assert L.main(["propose", "--state", state]) == 0


def test_init_refuses_a_given_declaration_path_that_does_not_exist(env, capsys):
    """A misspelled --viability must not start the loop on the default. Against the previous code
    init read the missing file as `rule: none` and started."""
    with pytest.raises(SystemExit):
        _init(env, "--viability", str(env["case"] / "config" / "viabilty.yaml"))
    assert "does not exist" in capsys.readouterr().err
    assert not L.state_path(env["case"], 3).exists()


def test_budget_fires_when_the_runs_are_spent_and_stops_further_proposals(env, tmp_path):
    state = _init(env, budget=Q + 1)
    L.main(["propose", "--state", state])
    _ready(state)
    code = L.main(["ingest", "--state", state, "--y-batch", str(_batch_y(env, state, tmp_path / "y1.csv"))])
    v = _state(state)["verdict"]
    assert code == L.VERDICT_EXIT and v["rule"] == "BUDGET"
    with pytest.raises(SystemExit):
        L.main(["propose", "--state", state])


def _plateau_state(gains, pf, k=2, delta=0.01, eps=0.05):
    """A state with one ingested batch per entry of `gains`: each lowers the best V by that much."""
    s = {"config": {"budget_runs": 10 ** 6, "plateau_k": k, "plateau_delta": delta, "plateau_eps": eps},
         "base": {"V_star": 2.0, "V_star_case": 1, "V_star_binding": "T1"},
         "batches": [], "runs_used": 0, "verdict": None}
    best = 2.0
    for j, g in enumerate(gains, start=1):
        best -= g
        s["batches"].append({"k": j, "status": "ingested", "p_feasible_max_admissible": pf,
                             "rows": [{"row": 1, "role": "pick", "viable": True, "V": best,
                                       "binding": "T1", "case": 100 + j}]})
    return s


@pytest.mark.parametrize("gains,pf,fires", [
    ((0.5, 0.001, 0.001), 0.01, True),     # flat over the last 2 AND feasibility not predicted
    ((0.5, 0.001, 0.001), 0.20, False),    # flat, but the surrogate still predicts feasibility
    ((0.5, 0.300, 0.300), 0.01, False),    # feasibility not predicted, but V is still falling
    ((0.001,), 0.01, False),               # fewer batches than the window
])
def test_plateau_needs_both_of_its_conditions(gains, pf, fires):
    v = L.decide(_plateau_state(gains, pf))
    assert (v is not None and v["rule"] == "PLATEAU") is fires, v


def test_plateau_writes_the_evidence_pack(env, tmp_path):
    state = _init(env, delta=10.0, k=1, eps=1.01)         # any batch is a plateau
    L.main(["propose", "--state", state])
    _ready(state)
    y = _batch_y(env, state, tmp_path / "y1.csv")
    code = L.main(["ingest", "--state", state, "--y-batch", str(y)])
    v = _state(state)["verdict"]
    assert code == L.VERDICT_EXIT and v["rule"] == "PLATEAU"
    pack = json.loads((_loop(env) / "evidence_pack.json").read_text())
    assert pack["runs_spent"] == Q + 1 and len(pack["subspace"]) == 3
    assert set(pack["best"]["v_by_target"]) == set(OBS)
    assert pack["nearest_miss"]["distance_beyond_the_box_in_band_units"] == pytest.approx(pack["best"]["V"] - 1)


def test_steps_out_of_order_are_refused(env):
    state = _init(env)
    with pytest.raises(SystemExit):
        L.main(["ingest", "--state", state, "--y-batch", "nothing.csv"])   # no batch yet
    L.main(["propose", "--state", state])
    with pytest.raises(SystemExit):
        L.main(["propose", "--state", state])                            # batch 1 not ingested
    with pytest.raises(SystemExit):
        L.main(["submit", "--state", state])                             # not staged
    with pytest.raises(SystemExit):
        L.main(["ingest", "--state", state, "--y-batch", "nothing.csv"])  # not submitted


def test_a_batch_ledgered_on_another_binary_is_refused(env, capsys):
    """The refusal must be the binary's, not a later failure: with the check removed, ingest
    still exits when extraction finds no run root, which an exit-only test would accept."""
    from tools import record_run_status as rrs
    state = _init(env)
    L.main(["propose", "--state", state])
    _ready(state)
    data = rrs.load(str(env["case"]), 3)
    rrs.upsert(data, 3, "BOloop_r03_b01", status="completed", job_id="1", binary="synth_v2/model.x md5:00000000")
    rrs.save(str(env["case"]), 3, data)
    capsys.readouterr()
    with pytest.raises(SystemExit):
        L.main(["ingest", "--state", state])
    assert "not the training binary synth_v1" in capsys.readouterr().err


# --- the submission path: stage, submit, watch -------------------------------------------------

HOOK = REPO / ".claude" / "hooks" / "require-run-skill-before-submit.py"


def _fake_stage(monkeypatch, *, namelist=True):
    """Stand in for the model's materialiser and validator: write case dirs the way they would."""
    def fake_run(cmd, log):
        if not cmd[1].endswith("materialize_adapter_ensemble.py"):
            return
        o = lambda f: cmd[cmd.index(f) + 1]
        s = json.loads(Path(L.state_path(Path(o("--param-list")).parent / "use_cases" / "Synth_Case", 3)).read_text())
        for i in range(1, int(o("--end")) + 1):
            c = Path(o("--run-root")) / o("--case-pattern").replace("{N}", str(i))
            c.mkdir(parents=True)
            (c / "submit.sh").write_text("#!/bin/bash\nsrun " + s["config"]["binary_archived_path"] + "\n")
            if namelist:
                (c / "runfile.nml").write_text("&ecosys\n case_name='%s'\n/\n" % c.name)
    monkeypatch.setattr(L, "_run", fake_run)
    monkeypatch.setenv("A2MC_OUTPUT_DIR", "unused")
    monkeypatch.setenv("A2MC_CASE_NAME_PATTERN", "Synth_case{N}")


def _staged(env, monkeypatch, tmp_path, **kw):
    state = _init(env)
    L.main(["propose", "--state", state])
    _fake_stage(monkeypatch, **kw)
    L.main(["stage", "--state", state, "--run-root", str(tmp_path / "runroot")])
    return state


def _gate(env, cmd):
    """Run the real run-gate hook on `cmd` with this test's tree as the project; returns its stdout."""
    import os
    import subprocess
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}})
    p = subprocess.run([sys.executable, str(HOOK)], input=payload, capture_output=True, text=True,
                       env={**os.environ, "CLAUDE_PROJECT_DIR": str(env["d"])})
    assert p.returncode == 0, p.stderr
    return p.stdout


def test_the_namelist_pattern_is_the_run_gates_own():
    """Exact strings are contracts: stage archives what the gate looks for, so the two must agree."""
    import re
    src = HOOK.read_text()
    assert re.search(r"RUN_FILE = re\.compile\(r\"(.+?)\"\)", src).group(1) == L.RUN_FILE.pattern


def test_the_submit_command_is_one_the_run_gate_reads_and_passes(env, monkeypatch, tmp_path):
    """The gate reads the command line, so the batch must be submitted by a command with
    tools/submit_run.py on it. Proved both ways: it passes with the archive stage wrote, and the
    same command is HELD once that archive's namelist is removed, which a script wrapper (whose
    command line carries no submit_run.py) would let through."""
    state = _staged(env, monkeypatch, tmp_path)
    L.main(["submit", "--state", state])
    cmd = Path(_state(state)["batches"][-1]["submit_command"]).read_text().strip()
    assert _gate(env, cmd) == ""
    sub = _loop(env) / "submit_scripts"
    assert (sub / "launcher.sh").read_bytes() == (env["d"] / "launcher.sh").read_bytes()
    for f in sub.glob("*.nml"):
        f.unlink()
    out = _gate(env, cmd)
    assert '"deny"' in out and "representative run file" in out


def test_stage_refuses_a_case_with_no_namelist(env, monkeypatch, tmp_path, capsys):
    with pytest.raises(SystemExit):
        _staged(env, monkeypatch, tmp_path, namelist=False)
    assert "no namelist or deck" in capsys.readouterr().err


def test_watch_gives_the_watcher_the_task_logs_and_the_settle_hook(env, monkeypatch, tmp_path):
    state = _staged(env, monkeypatch, tmp_path)
    L.main(["submit", "--state", state])
    with pytest.raises(SystemExit):
        L.main(["watch", "--state", state, "--job-id", "abc"])
    seen = {}

    class FakePopen:
        def __init__(self, argv, **kw):
            seen["argv"], self.pid = argv, 4242
    monkeypatch.setattr(L.subprocess, "Popen", FakePopen)
    assert L.main(["watch", "--state", state, "--job-id", "123"]) == 0
    argv = seen["argv"]
    assert argv[argv.index("-j") + 1] == "123"
    assert argv[argv.index("-l") + 1] == str(tmp_path / "runroot" / "logs")
    hook = argv[argv.index("-X") + 1]
    assert "record_run_status.py settle" in hook and "--round 3" in hook and hook.endswith("--job-id 123")
    b = _state(state)["batches"][-1]
    assert b["status"] == "watching" and b["job_id"] == "123"


def test_ingest_refuses_a_ledger_record_under_another_job(env, capsys):
    from tools import record_run_status as rrs
    state = _init(env)
    L.main(["propose", "--state", state])
    _ready(state)
    data = rrs.load(str(env["case"]), 3)
    rrs.upsert(data, 3, "BOloop_r03_b01", status="completed", job_id="2", binary="synth_v1/model.x md5:00000000")
    rrs.save(str(env["case"]), 3, data)
    capsys.readouterr()
    with pytest.raises(SystemExit):
        L.main(["ingest", "--state", state])
    assert "on the wrong job" in capsys.readouterr().err


def test_init_refuses_a_loop_dir_the_run_gate_cannot_find(env, capsys):
    d = env["d"]
    with pytest.raises(SystemExit):
        L.main(["init", "--case-dir", str(env["case"]), "--round", "3", "--loop-dir", str(d / "loop"),
                "--x-matrix", str(d / "X.txt"), "--y-matrix", str(d / "Y.csv"),
                "--param-list", str(d / "params.csv"), "--targets", str(d / "targets.yaml"),
                "--round-config", str(d / "round.sh"), "--training-binary", "synth_v1",
                "--binary-manifest", str(d / "manifest.json"), "--launcher", str(d / "launcher.sh"),
                "--only", "T1,T2,T3", "--budget-runs", "50", "--plateau-delta", "0.01",
                "--plateau-k", "2", "--plateau-eps", "0.05"])
    assert "phase_results" in capsys.readouterr().err
