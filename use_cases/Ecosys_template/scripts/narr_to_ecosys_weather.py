#!/usr/bin/env python3
"""Write one ecosys 3-hourly weather file per year from NARR point series, in local solar time.

Reads the per-variable NetCDF files `fetch_narr_point.py` writes (a 3x3 block of NARR cells; the
centre cell is the one nearest the site) and writes, for each year, a file the ecosys weather reader
takes (`docs/ecosys-knowledge-base/ecosys-codebase-wiki-8e15619/02_inputs_and_initialization/
weather_and_options_files.md`):

    3J0305XDHTHWPR          3-hourly, day of year; time codes X (ignored) D H; T H W P R
    KRSMW                   Kelvin, relative humidity %, wind m s-1, precipitation mm, radiation W m-2
    10.00,0.00,<noon>       wind height 10 m, height flag 0, solar noon in the file's hours
    <12 precipitation chemistry values>
    YYYY.00,DOY.00,J.00,T,RH,WIND,PRECIP,SWDOWN      J = 3, 6, ..., 24

THE TIME BASE is UTC minus `--offset-hours` (a multiple of 3, near -longitude/15), so NARR's 00..21 UTC records fall on
hours that are multiples of 3 and a model day starts near local solar midnight; hour 0 is written as
hour 24 of the day before. Temperature, humidity and wind are NARR's values at the record's time.
NARR's precipitation (`apcp`) and shortwave (`dswrf`) are accumulations and means over the three
hours AFTER their time stamp: a record's precipitation is the total over the three hours ending at
its hour, and its shortwave the mean of the two intervals either side of its hour, the point value
the reader interpolates between. Records past the end of the fetched data repeat the last one.

First written for use_cases/Ecosys_Kougarok (memory/phase_results/20261127b_NARR_Forcing_At_The_Kougarok_Hillslope_For_The_Published_Run/).
Usage:
    python narr_to_ecosys_weather.py --narr-dir <dir of narr_*.nc> --years 1979 <last> --suffix <name> \
        --out <dir> --summary weather_summary.json --lon <site longitude> --offset-hours <multiple of 3>
Author: Jing Tao with Claude Code
"""
import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path

import netCDF4
import numpy as np

CHEM = "7.00,0.02,0.07,0.00,0.00,0.00,0.00,0.00,0.00,0.00,0.00,0.00,0.00"   # the shipped sample's record 4
FILES = {"T": ("air.2m", "air"), "RH": ("rhum.2m", "rhum"), "U": ("uwnd.10m", "uwnd"), "V": ("vwnd.10m", "vwnd"),
         "P": ("apcp", "apcp"), "R": ("dswrf", "dswrf")}


def load(narr_dir: Path, years):
    """{key: series at the centre cell}, all on one time axis (datetimes, UTC)."""
    out, times = {}, None
    for key, (fname, var) in FILES.items():
        with netCDF4.Dataset(narr_dir / f"narr_{fname}_{years[0]}_{years[1]}.nc") as d:
            t = netCDF4.num2date(d.variables["time"][:], d.variables["time"].units,
                                 only_use_cftime_datetimes=False, only_use_python_datetimes=True)
            s = np.asarray(d.variables[var][:, 1, 1], dtype=float)
        if times is None:
            times = list(t)
        elif list(t) != times:
            raise ValueError(f"{fname}: its time axis differs from {FILES['T'][0]}'s")
        out[key] = s
    return times, out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--narr-dir", type=Path, required=True)
    ap.add_argument("--years", type=int, nargs=2, required=True)
    ap.add_argument("--suffix", required=True, help="file names are w<YYYY><suffix>, at most 16 characters")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--summary", type=Path, required=True)
    ap.add_argument("--lon", type=float, required=True, help="site longitude, degrees east")
    ap.add_argument("--offset-hours", type=int, required=True,
                    help="the file's hours are UTC minus this; a multiple of 3, near -longitude/15")
    a = ap.parse_args()
    if a.offset_hours % 3:
        raise SystemExit("--offset-hours must be a multiple of 3, so NARR's records fall on the file's hours")
    if len(f"w{a.years[1]}{a.suffix}") > 16:
        raise SystemExit("the file name would exceed the reader's 16 characters")
    a.out.mkdir(parents=True, exist_ok=True)
    times, s = load(a.narr_dir, a.years)
    n = len(times)
    idx = {t: i for i, t in enumerate(times)}
    wind = np.hypot(s["U"], s["V"])
    noon = (12.0 - a.lon / 15.0 - a.offset_hours) % 24.0
    per_year = {}
    for year in range(a.years[0], a.years[1] + 1):
        days = 366 if year % 4 == 0 else 365
        lines = ["3J0305XDHTHWPR", "KRSMW", f"10.00,0.00,{noon:.2f}", CHEM]
        filled = 0
        for doy in range(1, days + 1):
            for J in range(3, 25, 3):
                local = datetime(year, 1, 1) + timedelta(days=doy - 1, hours=J)
                utc = local + timedelta(hours=a.offset_hours)
                i = idx.get(utc)
                if i is None:
                    i = n - 1
                    filled += 1
                ip = max(i - 1, 0)                       # the interval [t-3h, t]
                precip = max(s["P"][ip], 0.0)
                rad = max(0.5 * (s["R"][ip] + s["R"][i]), 0.0)
                lines.append(f"{year}.00,{doy}.00,{J}.00,{s['T'][i]:.2f},{min(max(s['RH'][i], 0.0), 100.0):.2f},"
                             f"{wind[i]:.2f},{precip:.3f},{rad:.2f}")
        (a.out / f"w{year}{a.suffix}").write_text("\n".join(lines) + "\n")
        sl = [l.split(",") for l in lines[4:]]
        per_year[year] = {"records": len(sl), "filled_past_data_end": filled,
                          "mean_T_C": round(float(np.mean([float(x[3]) for x in sl])) - 273.15, 2),
                          "precip_mm": round(float(np.sum([float(x[6]) for x in sl])), 1)}
    temps = [v["mean_T_C"] for v in per_year.values()]
    summary = {"years": a.years, "offset_hours_from_utc": a.offset_hours, "solar_noon_hour": round(noon, 2),
               "files": len(per_year), "mean_annual_T_C": round(float(np.mean(temps)), 2),
               "mean_annual_precip_mm": round(float(np.mean([v["precip_mm"] for v in per_year.values()])), 1),
               "per_year": per_year, "out_dir": str(a.out)}
    a.summary.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "per_year"}, indent=2))


if __name__ == "__main__":
    main()
