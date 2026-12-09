"""Where the cases run is a fact about the machine: the machine config sets it, a template never does.

visibility: public

`A2MC_EXEC_MODE` is `hpc` on a machine with a batch scheduler and `local` on a workstation with no
scheduler, such as a Mac. The agent asks the user at setup and writes the answer into
`a2mc_noncime_config.sh`; the backends refuse it unset rather than guess (`models.base.exec_mode`).
A case's site config may override it for that case, but a TEMPLATE must not set it: every new case
is made from a template, so a value there would override every user's answer.

Each test fails if its rule is removed. The machine config is sourced in a clean shell and must set
the mode with a plain export. Each non-CIME template is sourced after the machine config with the
mode set to `local`, as a Mac user's machine config would have it, and `local` must survive. A
site config sourced alone, which loads the machine config itself, must end with the mode set.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_machine_config_owns_exec_mode.py -v

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MACHINE = "a2mc_noncime_config.sh"


def _clean_env():
    return {k: v for k, v in os.environ.items() if not k.startswith(("A2MC_", "_A2MC_"))}


def _shell(script: str) -> str:
    r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, cwd=ROOT,
                       env=_clean_env(), timeout=120)
    return r.stdout


def _non_cime_templates():
    out = subprocess.run(
        ["git", "ls-files", "use_cases/TEMPLATE/config/*.sh", "use_cases/*_template/config/*.sh"],
        capture_output=True, text=True, cwd=ROOT, check=True).stdout.split()
    return sorted(t for t in out if "fates" not in t.lower() and "elm" not in t.lower())


TEMPLATES = _non_cime_templates()


def test_the_templates_are_found():
    """The sweep must have something to sweep: an empty list would pass vacuously."""
    names = " ".join(TEMPLATES)
    assert "ats_template" in names and "ecosim_template" in names and "pflotran_template" in names


def test_the_machine_config_sets_the_mode_with_a_plain_export():
    """A value set earlier in the shell must not survive: the machine config holds the user's answer."""
    out = _shell(f'export A2MC_EXEC_MODE=set_earlier; source {MACHINE} >/dev/null 2>&1; '
                 'printf %s "$A2MC_EXEC_MODE"')
    assert out in ("hpc", "local"), f"{MACHINE} left A2MC_EXEC_MODE={out!r}"


@pytest.mark.parametrize("template", TEMPLATES)
def test_a_template_never_overrides_the_machine_answer(template):
    out = _shell(f'source {MACHINE} >/dev/null 2>&1; export A2MC_EXEC_MODE=local; '
                 f'source "{template}" >/dev/null 2>&1; printf %s "$A2MC_EXEC_MODE"')
    assert out == "local", (
        f"{template} changed the machine config's A2MC_EXEC_MODE from 'local' to {out!r}: a "
        "template must not set it, since every new case is made from it")


def test_a_site_config_sourced_alone_ends_with_the_mode_set():
    """The site config loads the machine config itself, and with it the mode."""
    out = _shell('source use_cases/ATS_HBEF/config/ats_hbef_config.sh >/dev/null 2>&1; '
                 'printf %s "$A2MC_EXEC_MODE"')
    assert out in ("hpc", "local"), f"sourcing the ATS_HBEF site config left A2MC_EXEC_MODE={out!r}"
