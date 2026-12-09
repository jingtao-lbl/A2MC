"""Tests for ``scripts/check_surrogate_gate.py`` — the surrogate gate's condition 2.

This script exists to stop a judgement being made after the data is seen, so the tests are mostly
about it being able to return BOTH verdicts and refusing to answer an easier question than the one
asked. A gate that can only pass is not a gate ([[feedback_a_check_that_cannot_fail]]).
"""
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from scripts.check_surrogate_gate import (GATE_CLOSED, GATE_OPEN,  # noqa: E402
                                          load_bands)

SCRIPT = REPO / "scripts" / "check_surrogate_gate.py"

TARGETS_YAML = """\
site: T
targets:
  a:
    observed: 1.0
    uncertainty: 0.10
  b:
    observed: 100.0
    uncertainty: 0.50
"""


def _yaml(tmp_path, text=TARGETS_YAML):
    p = tmp_path / "targets.yaml"
    p.write_text(text)
    return p


def _ycsv(tmp_path, rows, cols=("a", "b")):
    p = tmp_path / "y.csv"
    lines = ["case,status," + ",".join(cols)]
    for r in rows:
        lines.append(",".join(str(r[c]) for c in ("case", "status", *cols)))
    p.write_text("\n".join(lines) + "\n")
    return p


def _run(y, targets, declaration="collapse:\n  rule: none\n"):
    v = Path(y).parent / "viability.yaml"
    v.write_text(declaration)
    r = subprocess.run([sys.executable, str(SCRIPT), "--y-matrix", str(y),
                        "--targets", str(targets), "--viability", str(v)], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def test_gate_opens_when_one_case_is_inside_every_band(tmp_path):
    y = _ycsv(tmp_path, [{"case": 1, "status": "COMPLETED", "a": 1.0, "b": 100.0}])
    rc, out = _run(y, _yaml(tmp_path))
    assert rc == GATE_OPEN
    assert "GATE OPENS" in out


def test_gate_stays_closed_when_no_single_case_satisfies_all(tmp_path):
    """Each target is individually reachable but never TOGETHER — the joint miss.

    This is the case the verdict text must distinguish from an unreachable target, because the
    two route to completely different work: a trade-off between targets versus a box that cannot
    reach one at all.
    """
    y = _ycsv(tmp_path, [
        {"case": 1, "status": "COMPLETED", "a": 1.0, "b": 1000.0},   # a in, b out
        {"case": 2, "status": "COMPLETED", "a": 5.0, "b": 100.0},    # b in, a out
    ])
    rc, out = _run(y, _yaml(tmp_path))
    assert rc == GATE_CLOSED
    assert "GATE STAYS CLOSED" in out
    assert "JOINT" in out
    assert "UNREACHABLE" not in out.split("VERDICT")[1]


def test_a_target_in_band_in_zero_cases_is_reported_unreachable(tmp_path):
    y = _ycsv(tmp_path, [
        {"case": 1, "status": "COMPLETED", "a": 1.0, "b": 1e6},
        {"case": 2, "status": "COMPLETED", "a": 1.05, "b": 1e6},
    ])
    rc, out = _run(y, _yaml(tmp_path))
    assert rc == GATE_CLOSED
    assert "UNREACHABLE" in out
    assert "'b'" in out or '"b"' in out or "['b']" in out


def test_the_band_is_per_target_uncertainty_not_a_global_tolerance(tmp_path):
    """The discriminating test.

    `b` sits 40% off its observation. Under its OWN uncertainty (0.50) that is in band; under a
    global 0.25 tolerance, or under `a`'s 0.10, it would not be. If this ever fails, the script
    has started reading the wrong field and the gate has silently become a different question.
    """
    y = _ycsv(tmp_path, [{"case": 1, "status": "COMPLETED", "a": 1.0, "b": 140.0}])
    rc, out = _run(y, _yaml(tmp_path))
    assert rc == GATE_OPEN, out


def test_a_completed_run_with_a_non_finite_target_is_unresolved_and_refused(tmp_path):
    """A finished run with a missing output is a probable bug: it is fixed, not scored out of band."""
    y = _ycsv(tmp_path, [{"case": 1, "status": "COMPLETED", "a": 1.0, "b": "nan"},
                         {"case": 2, "status": "COMPLETED", "a": 1.0, "b": 100.0}])
    rc, out = _run(y, _yaml(tmp_path))
    assert rc not in (GATE_OPEN, GATE_CLOSED)
    assert "1 outside_limits (cases 1)" in out and "model-evolution" in out


def test_a_failed_run_is_refused_until_resolved_not_excluded_from_the_denominator(tmp_path):
    """The PI's rule (2026-10-30): a crash is fixed and rerun before the gate is evaluated."""
    y = _ycsv(tmp_path, [
        {"case": 1, "status": "FAILED", "a": "nan", "b": "nan"},
        {"case": 2, "status": "COMPLETED", "a": 1.0, "b": 100.0},
    ])
    rc, out = _run(y, _yaml(tmp_path))
    assert rc not in (GATE_OPEN, GATE_CLOSED)
    assert "1 crash (cases 1)" in out


def test_a_collapsed_run_is_counted_and_never_in_band(tmp_path):
    rule = ("collapse:\n  state: plant_C_end\n  condition: '<='\n  value: 0.0\n  meaning: the stand died\n"
            "  evidence: y.csv\n  approved: 2026-10-30\n  min_collapsed_runs: 1\n")
    y = _ycsv(tmp_path, [{"case": 1, "status": "COMPLETED", "a": 1.0, "b": 100.0, "plant_C_end": 0.0},
                         {"case": 2, "status": "COMPLETED", "a": 1.0, "b": 100.0, "plant_C_end": 50.0}],
              cols=("a", "b", "plant_C_end"))
    rc, out = _run(y, _yaml(tmp_path), declaration=rule)
    assert rc == GATE_OPEN and "1 valid, 1 collapsed" in out


def test_the_gate_runs_without_a_declaration_as_rule_none(tmp_path):
    """No declaration file means no collapse rule (viability.py): the gate reads every finished run as
    valid. Against the previous code it refused with "no viability declaration"."""
    y = _ycsv(tmp_path, [{"case": 1, "status": "COMPLETED", "a": 1.0, "b": 100.0}])
    (tmp_path / "config").mkdir()                       # the case's own place, with no file in it
    r = subprocess.run([sys.executable, str(SCRIPT), "--y-matrix", str(y), "--targets", str(_yaml(tmp_path)),
                        "--viability", str(tmp_path / "config" / "viability.yaml")],
                       capture_output=True, text=True)
    assert r.returncode in (GATE_OPEN, GATE_CLOSED), r.stdout + r.stderr
    assert "no viability declaration" not in r.stdout + r.stderr and "1 valid, 0 collapsed" in r.stdout


def test_the_gate_refuses_a_given_declaration_path_that_does_not_exist(tmp_path):
    """A misspelled --viability must not run as the default. Against the previous code the gate read
    the missing file as `rule: none` and answered."""
    y = _ycsv(tmp_path, [{"case": 1, "status": "COMPLETED", "a": 1.0, "b": 100.0}])
    r = subprocess.run([sys.executable, str(SCRIPT), "--y-matrix", str(y), "--targets", str(_yaml(tmp_path)),
                        "--viability", str(tmp_path / "viabilty.yaml")], capture_output=True, text=True)
    assert r.returncode not in (GATE_OPEN, GATE_CLOSED)
    assert "REFUSING" in r.stdout + r.stderr and "does not exist" in r.stdout + r.stderr


def test_refuses_a_target_missing_its_band(tmp_path):
    """A gate evaluated on a subset of targets answers an easier question."""
    bad = TARGETS_YAML.replace("    uncertainty: 0.50\n", "")
    with pytest.raises(SystemExit) as e:
        load_bands(_yaml(tmp_path, bad))
    assert "REFUSING" in str(e.value)


def test_refuses_when_the_y_matrix_lacks_a_declared_target(tmp_path):
    y = _ycsv(tmp_path, [{"case": 1, "status": "COMPLETED", "a": 1.0}], cols=("a",))
    rc, out = _run(y, _yaml(tmp_path))
    assert rc != GATE_OPEN and rc != GATE_CLOSED
    assert "REFUSING" in out


def test_refuses_an_ensemble_with_no_completed_case(tmp_path):
    y = _ycsv(tmp_path, [{"case": 1, "status": "FAILED", "a": "nan", "b": "nan"}])
    rc, out = _run(y, _yaml(tmp_path))
    assert rc not in (GATE_OPEN, GATE_CLOSED)
    assert "unresolved" in out


GUARD_YAML = TARGETS_YAML + """\
  c:
    observed: 10.0
    uncertainty: 0.05
    scored: false
"""


def test_an_unscored_guard_does_not_enter_the_gate(tmp_path):
    """`scored: false` marks a guard outside the objective, so it cannot close the gate.

    Measured on EcoSIM_Lusignan R2c (2026-10-21): the gate counted three annual guards declared
    `scored: false`, reporting 15 targets where the objective has 12.
    """
    y = _ycsv(tmp_path, [{"case": 1, "status": "COMPLETED", "a": 1.0, "b": 100.0, "c": 99.0}],
              cols=("a", "b", "c"))
    rc, out = _run(y, _yaml(tmp_path, GUARD_YAML))
    assert rc == GATE_OPEN, out
    assert "excluded from the gate: ['c']" in out
    assert "2 scored targets" in out


def test_the_same_target_without_the_flag_does_close_the_gate(tmp_path):
    """The control: drop `scored: false` and the out-of-band c must close the gate."""
    y = _ycsv(tmp_path, [{"case": 1, "status": "COMPLETED", "a": 1.0, "b": 100.0, "c": 99.0}],
              cols=("a", "b", "c"))
    rc, out = _run(y, _yaml(tmp_path, GUARD_YAML.replace("    scored: false\n", "")))
    assert rc == GATE_CLOSED, out


def test_an_unscored_guard_needs_no_band(tmp_path):
    """A guard without observed/uncertainty must not trip the missing-band refusal."""
    text = TARGETS_YAML + "  c:\n    scored: false\n"
    assert set(load_bands(_yaml(tmp_path, text))) == {"a", "b"}
