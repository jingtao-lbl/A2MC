"""A case config's own model checkout wins over one set before it was sourced.

visibility: public

The configs are layered: the machine config loads first and the case config overrides it. For the
model path that override must be a plain `export A2MC_MODEL_PATH=...`. The fallback form
`${A2MC_MODEL_PATH:-...}`, or an `if [ -z "${A2MC_MODEL_PATH:-}" ]` guard, keeps whatever was set
earlier: the machine config's path while a model is being onboarded, or another case's path when two
cases are sourced in one shell. An ATS case sourced after an EcoSIM case then pointed at the EcoSIM
checkout with no message.

Each non-CIME case config, round config and template that sets the model path is sourced in a clean
shell whose model path is already set to a sentinel; the test fails if the sentinel survives. The
ELM-FATES configs are excluded: their machine config, a2mc_config.sh, sets a default model path
that the case replaces through its own flag, a separate design left as it is.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_site_config_owns_model_path.py -v

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SENTINEL = "/set/earlier/by/another/config"


def _configs_that_set_the_model_path():
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "use_cases/*/config/*.sh"],
        capture_output=True, text=True, cwd=ROOT, check=True).stdout.split()
    keep = []
    for rel in sorted(out):
        if rel.startswith("use_cases/ELM-FATES_"):
            continue
        if "A2MC_MODEL_PATH=" in (ROOT / rel).read_text(errors="ignore"):
            keep.append(rel)
    return keep


CONFIGS = _configs_that_set_the_model_path()


def test_the_configs_are_found():
    """The sweep below must have something to sweep: an empty list would pass vacuously."""
    assert any("/ATS_" in c for c in CONFIGS) and any("/EcoSIM_" in c for c in CONFIGS)
    assert any("/PFLOTRAN_" in c for c in CONFIGS)


@pytest.mark.parametrize("config", CONFIGS)
def test_the_case_model_path_wins_over_one_set_earlier(config):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("A2MC_", "_A2MC_"))}
    env["A2MC_MODEL_PATH"] = SENTINEL
    r = subprocess.run(["bash", "-c", f'source "{config}" >/dev/null 2>&1; printf %s "$A2MC_MODEL_PATH"'],
                       capture_output=True, text=True, cwd=ROOT, env=env, timeout=120)
    assert r.stdout and r.stdout != SENTINEL, (
        f"{config} kept a model path set before it was sourced ({r.stdout!r}): set it with a plain "
        "`export A2MC_MODEL_PATH=...`, not ${A2MC_MODEL_PATH:-...} or an if-unset guard")
