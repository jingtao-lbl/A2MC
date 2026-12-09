#!/usr/bin/env python3
"""Compare a PFLOTRAN run with its case's validation data, month by month, through the shared validation driver.
visibility: public

PFLOTRAN's mass-balance output (`*-mas.dat`) carries `Time [h]`, hours since the model's time zero. The
date of time zero is the case's and is not in the output; a deck that spins up before its experiment has a
model clock offset from the observation clock (`pflotran-run-workflow`). So the date is required, as
`--model-start`, the calendar date of model time zero.
Usage (the rest of the options are the shared driver's, `tools/validate_against_observations.py`):
    python tools/pflotran_validate_against_observations.py --case use_cases/PFLOTRAN_<Case> \\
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

MODEL = "pflotran"

TIME_COLUMN = "Time [h]"


def main(argv=None):
    import argparse
    pre = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    args = sys.argv[1:] if argv is None else argv
    pre.add_argument("--model-start", required=not {"-h", "--help"} & set(args),
                     help="calendar date of model time zero, YYYY-MM-DD")
    known, rest = pre.parse_known_args(args)

    def record_months(run_dir, extracted, n):
        if TIME_COLUMN not in extracted:
            raise KeyError("no %r column in the run's mass-balance output" % TIME_COLUMN)
        return months_from_offsets(extracted[TIME_COLUMN], 3600.0, known.model_start)
    return run(rest, MODEL, record_months)


if __name__ == "__main__":
    sys.exit(main())
