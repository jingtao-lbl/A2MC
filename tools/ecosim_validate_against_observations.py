#!/usr/bin/env python3
"""Compare an EcoSIM run with its case's validation data, month by month, through the shared validation driver.
visibility: public

EcoSIM's history tape `h0` holds one record per day on the real Gregorian calendar (a leap year has 366
records) and carries no time variable of its own; its file name carries the date of its first record. So each
record's month is its tape's stamp plus its day index within that tape, which places a continued run's tapes
correctly; when a tape has no stamp or the tapes do not account for every record, the month is the start date
in the case's own `runfile.nml` plus the record's day index.
Usage (the rest of the options are the shared driver's, `tools/validate_against_observations.py`):
    python tools/ecosim_validate_against_observations.py --case use_cases/EcoSIM_<Case> \\
        --run baseline=<case directory> [--run final=<case directory>] \\
        --out <phase_results/{stem}>/validation --mode diagnostic|validation [--round R] ...

Author: Jing Tao with Claude on Perlmutter
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.model_validate_against_observations import months_from_offsets, run  # noqa: E402,F401

MODEL = "ecosim"

def _tape_starts(run_dir, n):
    """[(first date, record count)] of each daily h0 tape, from its filename stamp, when the tapes account for all n records.

    A continued run's tapes do not start at the runfile's `start_date`: it reopens the tape its restart names, and the
    run directory may hold only some of the tapes its calendar has written (a 400-year spin-up continued at 1981 holds
    `h0.1881-01-01` and `h0.1981-01-01` under a `start_date` of 1581). Each tape's name carries the date of its first
    record, so each is dated from its own stamp. None when a tape has no stamp or the counts do not add up to n.
    """
    import re
    from datetime import date
    import netCDF4
    out = []
    for tp in sorted(Path(run_dir).glob("*.ecosim.h0.*.nc")):
        m = re.search(r"\.h0\.(\d{4})-(\d{2})-(\d{2})-", tp.name)
        if not m:
            return None
        with netCDF4.Dataset(tp, "r") as ds:
            count = len(ds.dimensions["time"]) if "time" in ds.dimensions else None
        if count is None:
            return None
        out.append((date(int(m.group(1)), int(m.group(2)), int(m.group(3))), count))
    return out if out and sum(c for _d, c in out) == n else None


def record_months(run_dir, extracted, n):
    """[(year, month)] of each daily record: each tape's stamp plus the record's day index within it, or, when the tapes
    cannot be dated that way, `start_date` in the case's runfile.nml plus the record's day index."""
    import re
    from datetime import date, timedelta
    starts = _tape_starts(run_dir, n)
    if starts is not None:
        return [((d0 + timedelta(days=i)).year, (d0 + timedelta(days=i)).month) for d0, c in starts for i in range(c)]
    txt = (Path(run_dir) / "runfile.nml").read_text()
    m = re.search(r"start_date\s*=\s*'(\d{4})(\d{2})(\d{2})", txt)
    if not m:
        raise ValueError("no start_date in %s/runfile.nml" % run_dir)
    d0 = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return [((d0 + timedelta(days=i)).year, (d0 + timedelta(days=i)).month) for i in range(n)]


def main(argv=None):
    import argparse
    pre = argparse.ArgumentParser(add_help=False)
    known, rest = pre.parse_known_args(sys.argv[1:] if argv is None else argv)
    return run(rest, MODEL, record_months)


if __name__ == "__main__":
    sys.exit(main())
