#!/usr/bin/env python3
"""Compare an ATS run with its case's validation data, month by month, through the shared validation driver.
visibility: public

ATS's observation output carries a time column, seconds since the simulation's start (`time [s]`, read
by the backend as `time`). The calendar date of that start is the case's and is not in the output, so it is
required, as `--model-start`. Output indexed only by cycle cannot be placed in months and is refused.
Usage (the rest of the options are the shared driver's, `tools/validate_against_observations.py`):
    python tools/ats_validate_against_observations.py --case use_cases/ATS_<Case> \\
        --run baseline=<case directory> [--run final=<case directory>] --model-start YYYY-MM-DD \\
        --out <phase_results/{stem}>/validation --mode diagnostic|validation [--round R] ...

Author: Jing Tao with Claude on Perlmutter
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.model_validate_against_observations import months_from_offsets, run  # noqa: E402,F401

MODEL = "ats"


def main(argv=None):
    import argparse
    pre = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    args = sys.argv[1:] if argv is None else argv
    pre.add_argument("--model-start", required=not {"-h", "--help"} & set(args),
                     help="calendar date of simulation time zero, YYYY-MM-DD")
    known, rest = pre.parse_known_args(args)

    def record_months(run_dir, extracted, n):
        if "time" not in extracted:
            raise KeyError("the run's observation output has no time column (seconds)")
        return months_from_offsets(extracted["time"], 1.0, known.model_start)
    return run(rest, MODEL, record_months)


if __name__ == "__main__":
    sys.exit(main())
