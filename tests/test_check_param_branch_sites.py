"""The branch-sites check names every routine that reads a parameter, and says when the model is not EcoSIM.

visibility: public

WHAT IS UNDER TEST: tools/check_param_branch_sites.py, on small fixture git repositories rather than a
real model checkout. It resolves a parameter through EcoSIM's plant-parameter reader
(`ncd_getvar(pft_nfid, '<NAME>', ...)`) and then lists every routine that reads the Fortran variable.

  exit 0  one routine reads it: a one-line citation is safe
  exit 1  MULTIPLE routines read it: a one-line citation is a coin flip until the type flag is known
  exit 2  the parameter is not read
  exit 3  could not answer: no checkout, or not an EcoSIM checkout ("unsupported model")

The last is the point of the change under test: a non-EcoSIM checkout used to get "not read by any
ncd_getvar call", exit 2, which reads as a finding about the parameter. Every rule has a case that
must FAIL beside the one that passes (feedback_a_check_that_cannot_fail).

Run:  ~/a2mc_env/bin/python -m pytest tests/test_check_param_branch_sites.py -p no:cacheprovider --basetemp=tmp/pytest_branch_sites
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOL = REPO / "tools/check_param_branch_sites.py"

READER = """module PlantInfoMod
contains
  subroutine readplantinfo()
    call ncd_getvar(pft_nfid, 'CHL', loc, LeafChl_pft(1))
    call ncd_getvar(pft_nfid, 'VCMX', loc, VcMax_pft(1))
    call ncd_getvar(pft_nfid, 'XTRA', loc, Xtra_pft(1))
  end subroutine readplantinfo
end module PlantInfoMod
"""
PHOTO = """module StomatesMod
contains
  subroutine C3Photosynthesis()
    x = LeafChl_pft(1) * 2.0
    v = VcMax_pft(1)
  end subroutine C3Photosynthesis
  subroutine C4Photosynthesis()
    y = LeafChl_pft(1) * fCHLMESO
  end subroutine C4Photosynthesis
end module StomatesMod
"""


def git_repo(root: Path, files: dict) -> Path:
    root.mkdir(parents=True)
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    for cmd in (["init", "-q"], ["add", "-A"],
                ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "fixture"]):
        subprocess.run(["git", "-C", str(root), *cmd], check=True, capture_output=True)
    return root


def run(param, model_path=None):
    env = {k: v for k, v in os.environ.items() if k != "A2MC_MODEL_PATH"}
    args = [sys.executable, str(TOOL), param] + (["--model-path", str(model_path)] if model_path else [])
    return subprocess.run(args, capture_output=True, text=True, env=env, timeout=60)


def ecosim(tmp):
    return git_repo(tmp / "ecosim", {"f90src/IOutils/PlantInfoMod.F90": READER,
                                     "f90src/Plant/StomatesMod.F90": PHOTO})


def test_a_parameter_read_by_two_branches_is_a_coin_flip(tmp_path):
    """The reader routine counts as a site too (the tool's present contract), so CHL lists three."""
    r = run("CHL", ecosim(tmp_path))
    assert r.returncode == 1, r.stdout + r.stderr
    assert "C3Photosynthesis" in r.stdout and "C4Photosynthesis" in r.stdout and "MULTIPLE (3)" in r.stdout


def test_a_parameter_only_one_routine_touches_is_safe_to_cite(tmp_path):
    r = run("XTRA", ecosim(tmp_path))
    assert r.returncode == 0 and "single site" in r.stdout, r.stdout + r.stderr


def test_a_parameter_nothing_reads_is_not_found(tmp_path):
    r = run("NOPE", ecosim(tmp_path))
    assert r.returncode == 2 and "is not read" in r.stdout


def test_another_models_checkout_is_an_unsupported_model_not_a_missing_parameter(tmp_path):
    other = git_repo(tmp_path / "pflotran", {"src/pflotran/reaction_mineral.F90":
                                             "module m\ncontains\n  subroutine s()\n    k = rate\n  end subroutine s\nend module m\n"})
    r = run("CHL", other)
    assert r.returncode == 3 and "unsupported model" in r.stderr, (r.returncode, r.stdout, r.stderr)
    assert "is not read" not in r.stdout


def test_a_folder_that_is_not_a_checkout_is_unsupported(tmp_path):
    (tmp_path / "plain").mkdir()
    r = run("CHL", tmp_path / "plain")
    assert r.returncode == 3 and "unsupported model" in r.stderr


def test_no_checkout_given_could_not_run_and_is_not_the_multiple_code(tmp_path):
    r = run("CHL")
    assert r.returncode == 3 and "could not run" in r.stderr, (r.returncode, r.stderr)
