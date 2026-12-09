#!/usr/bin/env python
"""Stage and submit a two-case Ecosys smoke run: every listed parameter at its lower bound, and every one at its upper.

visibility: public

The Ecosys member of the per-model smoke runs (`scripts/run_pflotran_smoke_ensemble.py`,
`scripts/run_ats_smoke_ensemble.py`). It is the cheap test, before a round is spent, that the two
inputs the sampler can reach furthest from the base are inputs the model reads, starts from and
writes output for. The cases are written by the materializer every adapter model shares, read back
by this model's own validator, `scripts/validate_ecosys_ensemble.py` (a case is a deck, a directory
of files read by position, which the validator the file-based models share cannot read back), and
submitted by the backend; the sequence is the shared `run_corner_smoke` in
`scripts/run_smoke_ensemble.py`.

RUN LENGTH. As scaffolded the two runs are full length, and `--run-length` is refused. To shorten
them, write `shorten(case_dir, base_file_name, value)` here, which edits the run-length setting in
the file the case RUNS and returns (that file, what was done), and pass it below. Edit the file
the submit script names: for a model whose case runs a renamed copy, the copy under the base
file's name is not it.

FOR AN AGENT. Stage with `--dry-run`, archive each case's `submit.sh` and run file in the stem
folder's `submit_scripts/`, and submit each case with `tools/submit_run.py`, which registers the run
in the case's run ledger. Without `--dry-run` this script submits through the backend, which the
ledger does not see.

Usage (source the case's site config first, from the repository root):
    python scripts/run_ecosys_smoke_ensemble.py --run-root DIR [--dry-run]
        [--param-list LIST] [--base-param FILE]

Author: Jing Tao with Claude
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.run_smoke_ensemble import run_corner_smoke  # noqa: E402


def _validator_argv(param_list, matrix, run_root, base, case_pattern):
    """The arguments of this model's own validator: a case is a deck, which the validator the
    file-based models share cannot read back."""
    argv = ["--param-list", param_list, "--matrix", matrix, "--run-root", run_root,
            "--base-param", base, "--case-pattern", case_pattern]
    if os.environ.get("A2MC_VALIDATION_TARGETS"):
        argv += ["--targets-file", os.environ["A2MC_VALIDATION_TARGETS"]]     # the output switches the targets need
    return argv


def main(argv=None) -> int:
    return run_corner_smoke("ecosys", None, "", argv,
                            validator="validate_ecosys_ensemble.py", validator_argv=_validator_argv)


if __name__ == "__main__":
    raise SystemExit(main())
