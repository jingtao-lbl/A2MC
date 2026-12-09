#!/usr/bin/env python3
"""Compare a DVM-DOS-TEM run with its case's validation data, month by month, through the shared validation driver.
visibility: public

DVM-DOS-TEM writes one file per variable and stage, `output/<Name>_<tape>.nc`, the tape naming the time
step and the stage (`monthly_tr`, `yearly_sc`). Only a MONTHLY tape can be compared month by month, so each
series' `model: {tape: monthly_<stage>}` must name one. Its records are consecutive months from the stage's
first month, which is the case's run configuration and is required, as `--model-start` (YYYY-MM).
Usage (the rest of the options are the shared driver's, `tools/validate_against_observations.py`):
    python tools/dvmdostem_validate_against_observations.py --case use_cases/DVM-DOS-TEM_<Case> \\
        --run baseline=<case directory> [--run final=<case directory>] --model-start YYYY-MM \\
        --out <phase_results/{stem}>/validation --mode diagnostic|validation [--round R] ...

Author: Jing Tao with Claude on Perlmutter
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.model_validate_against_observations import months_from_offsets, run  # noqa: E402,F401

MODEL = "dvmdostem"


def stage_months(model_start, n):
    """[(year, month)] of n consecutive monthly records from `model_start` (YYYY-MM)."""
    y0, m0 = (int(x) for x in str(model_start).split("-")[:2])
    return [(y0 + (m0 - 1 + i) // 12, (m0 - 1 + i) % 12 + 1) for i in range(n)]


def main(argv=None):
    import argparse
    pre = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    args = sys.argv[1:] if argv is None else argv
    pre.add_argument("--model-start", required=not {"-h", "--help"} & set(args),
                     help="first month of the stage the monthly tape covers, YYYY-MM")
    known, rest = pre.parse_known_args(args)

    def record_months(run_dir, extracted, n):
        return stage_months(known.model_start, n)
    return run(rest, MODEL, record_months)


if __name__ == "__main__":
    sys.exit(main())
