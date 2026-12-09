"""Retired A2MC_* names are refused, everywhere, from one table (`tools/retired_names.py`).

visibility: public

What would make these FAIL:
  * a retired name that is set but not refused (by the table, or by the backends' shared entry
    points `case_output_dir()` and `exec_mode()`);
  * a refusal that fires on an empty value, or names no successor;
  * a live code or config line, outside the table itself, that still sets or reads a retired name;
  * PFLOTRAN code still reading its old base-input name instead of `A2MC_BASE_INPUT_DIR`.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from tools import retired_names as rn  # noqa: E402


def test_every_retired_name_is_refused_with_its_successor():
    for old, new in rn.RETIRED.items():
        with pytest.raises(SystemExit) as e:
            rn.refuse_retired({old: "x"})
        assert old in str(e.value) and new in str(e.value), (old, new)
        with pytest.raises(rn.RetiredNameError):
            rn.check_retired({old: "x"})


def test_empty_values_and_successors_are_not_refused():
    """Negative control: an empty old name, or only the successors set, passes."""
    rn.refuse_retired({old: "  " for old in rn.RETIRED})
    rn.refuse_retired({new: "x" for new in rn.RETIRED.values()})
    rn.check_retired({})


def test_the_backends_shared_entry_points_refuse():
    from models.base import case_output_dir, exec_mode
    for old in rn.RETIRED:
        with pytest.raises(rn.RetiredNameError):
            case_output_dir({"A2MC_OUTPUT_DIR": "/nowhere", old: "x"}, "case0")
        with pytest.raises(rn.RetiredNameError):
            exec_mode({"A2MC_EXEC_MODE": "hpc", old: "x"})
    # positive control: without a retired name the same calls get past the check
    assert case_output_dir({"A2MC_OUTPUT_DIR": "/nowhere"}, "case0") == Path("/nowhere/case0")


def _live_lines(name: str):
    """Non-comment lines naming `name` in tracked code and configs (records and tests excluded)."""
    out = subprocess.run(
        ["git", "grep", "-n", "-w", name, "--", ".",
         ":(exclude)memory/**", ":(exclude)docs/**", ":(exclude)tests/**", ":(exclude)*.md",
         ":(exclude)use_cases/*/memory/**", ":(exclude)use_cases/*/reports/**",
         ":(exclude)tools/retired_names.py"],
        cwd=REPO, capture_output=True, text=True).stdout.splitlines()
    live = []
    for ln in out:
        path, _, text = ln.split(":", 2)
        if text.strip().startswith("#"):
            continue
        live.append(ln)
    return live


@pytest.mark.parametrize("old", sorted(rn.RETIRED))
def test_no_live_line_uses_a_retired_name(old):
    assert _live_lines(old) == [], f"{old} is still used: {_live_lines(old)}"


def test_the_live_line_search_finds_a_live_name():
    """Positive control for the search above: a name in use is found."""
    assert _live_lines("A2MC_BASE_INPUT_DIR"), "the search found nothing for a name that is in use"


def test_pflotran_reads_the_base_input_dir(tmp_path):
    """models/pflotran/datasets.py takes the bundle from A2MC_BASE_INPUT_DIR."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("A2MC_")}
    env["A2MC_BASE_INPUT_DIR"] = str(tmp_path)
    r = subprocess.run([sys.executable, "-c",
                        "import models.pflotran.datasets as d; print(d._DEFAULT_CASE_DIR)"],
                       cwd=REPO, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == str(tmp_path)


def test_the_pflotran_citation_checker_reads_the_base_input_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("A2MC_BASE_INPUT_DIR", str(tmp_path))
    sys.path.insert(0, str(REPO / "tools"))
    import check_pflotran_seed_citations as c
    assert c.case_dir_candidates("no-such-profile")[0] == tmp_path


@pytest.mark.parametrize("old", sorted(rn.RETIRED))
def test_the_round_registry_refuses_every_retired_name(old):
    """End to end, not only the table: a script run with a retired name set exits naming its successor."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("A2MC_")}
    env[old] = "x"
    r = subprocess.run([sys.executable, "scripts/generate_adapter_calibration_rounds.py", "--round", "1"],
                       cwd=REPO, env=env, capture_output=True, text=True, timeout=300)
    assert r.returncode != 0 and f"{old} is retired" in r.stderr and rn.RETIRED[old] in r.stderr, r.stderr
