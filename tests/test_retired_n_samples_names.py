"""The sample count has one name, `A2MC_N_SAMPLES`; its two retired spellings are refused.

visibility: public

`A2MC_SOBOL_N_SAMPLES` and `A2MC_N_SOBOL_SAMPLES` are retired. The three adapter scripts that
size or draw a sample (the sampler, the round registry and its checker) refuse to run while
either is set, with a message naming `A2MC_N_SAMPLES`, rather than ignoring it: a value exported
under an old name would otherwise be dropped without a word, and the registry would size a
round from an unset N.

What would make these FAIL:
  * a script that still reads an old name as a fallback (it would run, not refuse);
  * a refusal that also fires when only `A2MC_N_SAMPLES` is set, or on an empty old name;
  * the sampler no longer drawing N from `A2MC_N_SAMPLES` after the change.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

SCRIPTS = ["scripts/create_adapter_parameter_sample.py",
           "scripts/check_adapter_calibration_rounds.py",
           "scripts/generate_adapter_calibration_rounds.py"]
RETIRED = ["A2MC_SOBOL_N_SAMPLES", "A2MC_N_SOBOL_SAMPLES"]


def _env(**extra):
    """The test's environment with every A2MC_* variable removed, plus `extra`."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("A2MC_")}
    env.update(extra)
    return env


def _run(script, env, *args):
    return subprocess.run([sys.executable, script, *args], cwd=REPO, env=env,
                          capture_output=True, text=True, timeout=300)


@pytest.mark.parametrize("old", RETIRED)
@pytest.mark.parametrize("script", SCRIPTS)
def test_a_retired_name_is_refused(script, old):
    r = _run(script, _env(**{old: "256"}))
    assert r.returncode != 0, f"{script} ran with {old} set"
    assert "retired" in r.stderr and "A2MC_N_SAMPLES" in r.stderr, r.stderr


@pytest.mark.parametrize("script", SCRIPTS)
def test_the_refusal_does_not_fire_on_the_current_name(script):
    """Negative control: with only A2MC_N_SAMPLES set, each script fails for its own reason
    (no config is sourced here), never for a retired name."""
    r = _run(script, _env(A2MC_N_SAMPLES="256"))
    assert "retired" not in r.stdout + r.stderr, r.stderr


def test_the_refusal_names_both_and_ignores_empty_values():
    from tools.retired_names import refuse_retired
    refuse_retired({"A2MC_N_SAMPLES": "256"})
    refuse_retired({"A2MC_SOBOL_N_SAMPLES": "", "A2MC_N_SOBOL_SAMPLES": "  "})
    with pytest.raises(SystemExit) as e:
        refuse_retired({"A2MC_SOBOL_N_SAMPLES": "1", "A2MC_N_SOBOL_SAMPLES": "2"})
    assert "A2MC_SOBOL_N_SAMPLES is retired" in str(e.value)
    assert "A2MC_N_SOBOL_SAMPLES is retired" in str(e.value)


def test_no_script_reads_a_retired_name():
    """No line in the three scripts names an old spelling; the table is tools/retired_names.py."""
    from tools.retired_names import RETIRED as TABLE
    assert all(old in TABLE for old in RETIRED)
    for s in SCRIPTS:
        for i, line in enumerate((REPO / s).read_text().splitlines(), 1):
            for old in RETIRED:
                assert old not in line, f"{s}:{i} names {old}"


def test_the_sampler_still_draws_n_from_a2mc_n_samples(tmp_path):
    """Positive control: a Saltelli design of P=2 parameters with A2MC_N_SAMPLES=8 and second
    order on has 8*(2*2+2) = 48 rows."""
    plist = tmp_path / "params.csv"
    plist.write_text("name,pft,surface,default,lower_bound,upper_bound,bound_source\n"
                     "ALPHA,1,primary,0.5,0.1,0.9,fixture\n"
                     "GAMMA,1,primary,0.0,-2.0,2.0,fixture\n")
    mat, prob = tmp_path / "matrix.txt", tmp_path / "problem.txt"
    r = _run(SCRIPTS[0], _env(A2MC_N_SAMPLES="8"), "--method", "sobol",
             "--param-list-file", str(plist), "--output-matrix", str(mat),
             "--output-problem", str(prob), "--seed", "123")
    assert r.returncode == 0, r.stderr
    assert np.loadtxt(mat).shape == (48, 2)
