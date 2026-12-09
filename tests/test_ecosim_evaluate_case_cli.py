"""Tests for `tools/ecosim_evaluate_case.py` run from the command line.

visibility: public

`ecosim-run-workflow` names this script for scoring one EcoSIM case from the command line. Run as a
script it failed at import (`No module named 'tools'`), because nothing put the repository on the
path, and it read only a JSON list of targets while every case keeps a `targets.yaml`. It now sets
the path as its ATS and DVM-DOS-TEM siblings do and reads a targets.yaml with its cost settings.

Each rule has a case that must FAIL: the script not starting as a script, a target without a
variable kept, a target without its own start year left without the file's, and a target that
subtracts a variable left unscored on a real finished case.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_ecosim_evaluate_case_cli.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "tools" / "ecosim_evaluate_case.py"
sys.path.insert(0, str(REPO))

# A finished 77-year case of EcoSIM_Kougarok's round-1 smoke run (log 20261124f), with the case's
# own targets file, which carries a target that subtracts a variable.
REF_CASE = Path("/global/cfs/cdirs/m5199/jingtao/EcoSIM_Kougarok_32f5f8c9/smoke_r01_corners46lit_20261124/smoke_case1")
REF_TARGETS = REPO / "use_cases/EcoSIM_Kougarok/validation/targets.yaml"


def test_it_starts_as_a_script_from_any_directory(tmp_path):
    r = subprocess.run([sys.executable, str(SCRIPT), "--help"], cwd=tmp_path,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "targets.yaml" in r.stdout


def test_a_targets_file_gives_every_scorable_target_with_the_files_start_year(tmp_path):
    from tools.ecosim_evaluate_case import targets_from_yaml
    p = tmp_path / "targets.yaml"
    p.write_text("start_year: 1940\ntargets:\n"
                 "  leaf: {variable: LEAF_C_pft, pfts: [1], reduce: sum_pft_peak, observed: 1.0}\n"
                 "  own: {variable: Root_C_pft, start_year: 2000, observed: 2.0}\n"
                 "  recorded_only: {observed: 3.0}\n")
    got = {t["name"]: t for t in targets_from_yaml(p)}
    assert set(got) == {"leaf", "own"}
    assert got["leaf"]["start_year"] == 1940 and got["own"]["start_year"] == 2000
    assert got["leaf"]["pfts"] == [1]


@pytest.mark.skipif(not (REF_CASE.is_dir() and REF_TARGETS.is_file()),
                    reason="the finished reference case is not on this machine")
def test_a_finished_case_is_scored_with_its_subtracting_target():
    r = subprocess.run([sys.executable, str(SCRIPT), str(REF_CASE), "--targets", str(REF_TARGETS)],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr
    assert "fineroot_community" in r.stdout and "evergreen_shrub_leaf" in r.stdout
