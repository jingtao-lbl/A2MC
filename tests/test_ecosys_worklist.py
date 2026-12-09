"""Tests for the ecosys worklist: which cases of an ensemble still need to run.

visibility: public

Case directories hold a one-scene runscript and, for a finished case, the last scene's first-cell
soil file. A case marked complete whose soil file holds the whole year is complete; each other
state is to run, with its reason: never started, interrupted, failed, marked complete with a short
soil file (exit 0 is not the verdict), and marked complete with no soil file at all. A wrong
prefix or run root is an input error, so it cannot read as a finished ensemble.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_ecosys_worklist.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from scripts import ecosys_worklist as wl  # noqa: E402

RUNSCRIPT = "\n".join(["1 1 1 1 0", "site", "topo", "1 1", "1 1", "w1952", "o1952", "NO", "NO"]
                      + ["NO"] * 5 + ["dc"] + ["NO"] * 4 + ["0 0", ""])


def case(runs: Path, name: str, markers=(), days=None):
    d = runs / name
    (d / "outputs").mkdir(parents=True)
    (d / "runscript").write_text(RUNSCRIPT)
    (d / "ecosys_runscript.txt").write_text("runscript\n")
    (d / "o1952").write_text("01011952 31121952\n")                    # 1952 is a leap year: 366 days
    for m in markers:
        (d / m).write_text("")
    if days is not None:
        rows = "".join(f"{k:8.3f}    {'01011952':8s}{1.0:16.8E}\n" for k in range(1, days + 1))
        (d / "outputs" / "010101952dc.txt").write_text("    DOY     DATE    RESIDUE_C       \n" + rows)
    return d


def test_each_state_is_reported_with_its_reason(tmp_path, capsys):
    runs = tmp_path / "runs"
    case(runs, "c_1", ("A2MC_STARTED", "A2MC_COMPLETED"), days=366)        # complete
    case(runs, "c_2")                                                       # never started
    case(runs, "c_3", ("A2MC_STARTED",))                                    # interrupted
    case(runs, "c_4", ("A2MC_STARTED", "A2MC_FAILED"))                      # failed
    case(runs, "c_5", ("A2MC_STARTED", "A2MC_COMPLETED"), days=365)         # short by the leap day
    case(runs, "c_6", ("A2MC_STARTED", "A2MC_COMPLETED"))                   # complete marker, no soil file
    assert wl.main(["--run-root", str(runs), "--prefix", "c_", "--reasons"]) == 0
    cap = capsys.readouterr()
    assert [Path(p).name for p in cap.out.split()] == ["c_2", "c_3", "c_4", "c_5", "c_6"]
    for name, why in (("c_2", "never started"), ("c_3", "interrupted"), ("c_4", "failed"),
                      ("c_5", "does not hold the whole year"), ("c_6", "does not hold the whole year")):
        assert why in cap.err.split(f"{name}: ")[1].split("\n")[0]
    assert "1 complete, 5 to run" in cap.err


def test_a_finished_ensemble_writes_an_empty_list(tmp_path, capsys):
    runs = tmp_path / "runs"
    for n in (1, 2):
        case(runs, f"c_{n}", ("A2MC_STARTED", "A2MC_COMPLETED"), days=366)
    out = tmp_path / "todo.txt"
    assert wl.main(["--run-root", str(runs), "--prefix", "c_", "--out", str(out)]) == 0
    assert out.read_text() == "" and "2 complete, 0 to run" in capsys.readouterr().err


def test_a_wrong_prefix_or_run_root_is_not_a_finished_ensemble(tmp_path, monkeypatch):
    runs = tmp_path / "runs"
    case(runs, "c_1", ("A2MC_STARTED", "A2MC_COMPLETED"), days=366)
    assert wl.main(["--run-root", str(runs), "--prefix", "wrong_"]) == 2
    assert wl.main(["--run-root", str(runs / "nowhere"), "--prefix", "c_"]) == 2
    monkeypatch.delenv("A2MC_CASE_NAME_PATTERN", raising=False)
    assert wl.main(["--run-root", str(runs)]) == 2
    monkeypatch.setenv("A2MC_CASE_NAME_PATTERN", "c_{N}")
    assert wl.main(["--run-root", str(runs)]) == 0
