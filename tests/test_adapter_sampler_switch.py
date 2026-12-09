"""The adapter sampler's `switch` mode: a two-level setting sampled on its lower or upper bound.

visibility: public

What these hold the sampler to:
  * a `switch` column holds only its two bounds, each at about half the cases;
  * in a Morris design every step still changes exactly one column, and every step of the switch
    column flips it, so the elementary effect of the switch is computed on every trajectory;
  * the other columns are byte-identical to the same list sampled without the mode;
  * an odd number of Morris levels is refused, because a step could then fail to cross the
    midpoint.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "create_adapter_parameter_sample.py"
HEADER = "name,pft,surface,mode,default,lower_bound,upper_bound,bound_source"


def _list(tmp_path, switch_mode="switch", name="params.csv"):
    rows = ["ALPHA,1,primary,absolute,0.5,0.1,0.9,fixture",
            f"FLAG,2,primary,{switch_mode},0,0,1,fixture",
            "GAMMA,1,primary,absolute,0.0,-2.0,2.0,fixture"]
    p = tmp_path / name
    p.write_text("\n".join([HEADER] + rows) + "\n")
    return p


def _run(tmp_path, plist, tag, levels="8"):
    env = dict(os.environ)
    for k in ("A2MC_SOBOL_SEQ_VALID_SAMPLES", "A2MC_SOBOL_SEQ_VALID_SEED", "A2MC_VALID_MATRIX_FILE",
              "A2MC_N_SAMPLES", "A2MC_SAMPLING_SCHEME"):
        env.pop(k, None)
    mat, prob = tmp_path / f"matrix_{tag}.txt", tmp_path / f"problem_{tag}.txt"
    cmd = [sys.executable, str(SCRIPT), "--method", "morris", "--param-list-file", str(plist),
           "--output-matrix", str(mat), "--output-problem", str(prob), "--seed", "123",
           "--trajectories", "20", "--num-levels", levels]
    return subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=REPO), mat


def test_a_switch_column_holds_only_its_bounds_and_flips_on_every_step(tmp_path):
    r, mat = _run(tmp_path, _list(tmp_path), "switch")
    assert r.returncode == 0, r.stdout + r.stderr
    X = np.loadtxt(mat)
    assert set(np.unique(X[:, 1])) == {0.0, 1.0}, np.unique(X[:, 1])
    assert 0.3 < X[:, 1].mean() < 0.7, X[:, 1].mean()
    k = X.shape[1]
    for t in range(X.shape[0] // (k + 1)):
        traj = X[t * (k + 1):(t + 1) * (k + 1)]
        for a, b in zip(traj[:-1], traj[1:]):
            moved = np.flatnonzero(a != b)
            assert len(moved) == 1, (t, a, b)
        steps_on_flag = [(a, b) for a, b in zip(traj[:-1], traj[1:]) if a[1] != b[1]]
        assert len(steps_on_flag) == 1, f"trajectory {t}: the switch never changed"


def test_the_other_columns_are_unchanged_by_the_mode(tmp_path):
    r0, m0 = _run(tmp_path, _list(tmp_path, "absolute", "plain.csv"), "plain")
    r1, m1 = _run(tmp_path, _list(tmp_path), "switch")
    assert r0.returncode == 0 and r1.returncode == 0, r0.stderr + r1.stderr
    X0, X1 = np.loadtxt(m0), np.loadtxt(m1)
    assert np.array_equal(X0[:, [0, 2]], X1[:, [0, 2]])


def test_an_odd_number_of_levels_is_refused(tmp_path):
    r, mat = _run(tmp_path, _list(tmp_path), "odd", levels="5")
    assert r.returncode == 1 and "even --num-levels" in r.stderr, r.stdout + r.stderr
    assert not mat.exists()
