#!/usr/bin/env python3
"""Build a one-pixel DVM-DOS-TEM input dataset (monthly climate, CO2, soil, topography, drainage, fire, vegetation, run mask) from an E3SM DATM sub-daily forcing product at one site.

Site-agnostic: the site, the years, the forcing product and every non-climate value come from the
command line (the site's latitude and longitude default to the case's site config). The output is a
dataset folder in the layout the model's own `pyddt-swd --input-data-path` reads (its file-name
tokens: historic/climate, co2, vegetation, drainage, soil-texture, topo, fri-fire,
historic-explicit-fire, run-mask), so the case's `case_template/make_base_dir.sh` takes it as DATASET.

What each file holds, and why
  historic-climate.nc   tair (degC, monthly mean), precip (mm per month, total), nirr (W m-2,
                        monthly mean downward shortwave), vapor_press (hPa, monthly mean), on
                        (time, Y, X) with lat/lon on (Y, X). The model reads these four as MONTHLY
                        series and builds daily values itself (wiki
                        01_overview_and_run_control/driving_data_and_inputs.md, sections 4 and 6).
                        vapor_press is written in hPa, the unit of the developers' Toolik dataset,
                        although the model subtracts it as given from a saturation pressure it
                        computes in pascals (src/Climate.cpp:24-55): see the note at VP_UNIT.
  historic-co2.nc       co2 on dimension `year`, cut to the climate years from a CO2 file in the
                        developers' format (--co2-from). CO2 is indexed by the stage's year index,
                        so it must start in the climate's first year (wiki section 10).
  projected-*.nc        PLACEHOLDERS for a case that runs no scenario stage (-n 0): the last
                        --proj-years of the historic series, said so in each file's `note`
                        attribute. The model reads them only at the start of the scenario stage
                        (src/TEM.cpp:909-911); they exist because the config names them.
  fri-fire.nc,          no fire. Fire runs only where a stage's `dsb` switch is on, and the shipped
  *explicit-fire.nc     config has it off in every stage (wiki section 8); the files are read at
                        pixel construction either way.
  vegetation.nc         veg_class. Runs force the community type with --force-cmt, so it is a record.
  drainage.nc, soil-texture.nc, topo.nc, run-mask.nc   one value each, from the arguments.

The forcing product (--product) names its streams, variables and file pattern in PRODUCTS. The one
entry is E3SM's GSWP3-W5E5 (`atm_forcing.GSWP3-w5e5.c211106`): 0.5 degree, 6-hourly, 1901-2019,
one file per stream and month, NO-LEAP. A month whose step count is not 4 x its no-leap day count
stops the build, as does a cell whose nearest grid point is more than half a cell away.

Run (from the repository root, the case's site config sourced for the site coordinates):
  source use_cases/DVM-DOS-TEM_<Case>/config/dvmdostem_<case>_config.sh && \\
  ~/a2mc_env/bin/python <this file> --forcing-dir <DATM product root> --y0 1901 --y1 2019 \\
      --co2-from <a developers' historic-co2.nc> --pct-sand 49.9 --pct-silt 33.7 --pct-clay 16.4 \\
      --elevation 200 --slope 0 --aspect 0 --drainage-class 0 --veg-class 5 --out <dataset folder>
  Add --check-only to read and summarise the forcing without writing.

Author: Jing Tao with Claude on Perlmutter
"""
import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import netCDF4

DAYS_IN_MONTH = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]   # the model's no-leap year (include/timeconst.h:4-6)

# A forcing product: its streams (folder, file tag), the variables each holds, the file pattern and
# the steps per day. Add a product by adding an entry; nothing else in the script names one.
PRODUCTS = {
    "gswp3-w5e5": {
        "pattern": "{stream}/gswp_w5e5.{tag}.{year}-{month:02d}.nc",
        "steps_per_day": 4,
        "years": (1901, 2019),
        "lat": "LATIXY", "lon": "LONGXY",
        "vars": {"PRECTmms": ("Precip6Hrly", "Prec"), "FSDS": ("Solar6Hrly", "Solr"),
                 "TBOT": ("TPHWL6Hrly", "TPQWL"), "QBOT": ("TPHWL6Hrly", "TPQWL"),
                 "PSRF": ("TPHWL6Hrly", "TPQWL")},
    },
}

# The developers' Toolik dataset (demo-data/cru-ts40_..._toolik_field_station_10x10) writes
# vapor_press in hPa, the EML dataset in kPa ("1000 pascal"); the model subtracts the value as given
# from a saturation vapour pressure in Pa. hPa matches the dataset the tussock-tundra parameters were
# calibrated on. Changing it changes the vapour pressure deficit the model sees.
VP_UNIT = "hPa"
VP_PER_PA = 0.01


def nearest_cell(path, lat_name, lon_name, lat, lon):
    with netCDF4.Dataset(path) as d:
        la = np.asarray(d[lat_name][:, 0])
        lo = np.asarray(d[lon_name][0, :])
    j = int(np.abs(la - lat).argmin())
    i = int(np.abs(((lo - lon + 180.0) % 360.0) - 180.0).argmin())
    dlat, dlon = abs(la[1] - la[0]), abs(lo[1] - lo[0])
    if abs(la[j] - lat) > dlat / 2 + 1e-6 or abs(((lo[i] - lon + 180.0) % 360.0) - 180.0) > dlon / 2 + 1e-6:
        sys.exit(f"nearest cell ({la[j]}, {lo[i]}) is more than half a cell from ({lat}, {lon})")
    return j, i, float(la[j]), float(lo[i])


def read_monthly(root, prod, y0, y1, j, i):
    """Read every variable at one cell, month by month; return {var: [n_months x steps] list}."""
    spd = prod["steps_per_day"]
    out = {v: [] for v in prod["vars"]}
    by_file = {}
    for v, (stream, tag) in prod["vars"].items():
        by_file.setdefault((stream, tag), []).append(v)
    for y in range(y0, y1 + 1):
        for m in range(1, 13):
            want = DAYS_IN_MONTH[m - 1] * spd
            for (stream, tag), names in by_file.items():
                f = root / prod["pattern"].format(stream=stream, tag=tag, year=y, month=m)
                with netCDF4.Dataset(f) as d:     # auto-scaling left on: the variables are packed
                    for v in names:
                        a = np.asarray(d[v][:, j, i], dtype="f8")
                        if a.size != want:
                            sys.exit(f"{f}: {v} has {a.size} steps, a no-leap {y}-{m:02d} has {want}")
                        out[v].append(a)
    return out


def monthly_climate(raw, spd):
    """The four monthly series the model reads, from the sub-daily ones."""
    step_s = 86400.0 / spd
    tair, prec, nirr, vp = [], [], [], []
    for t, p, s, q, ps in zip(raw["TBOT"], raw["PRECTmms"], raw["FSDS"], raw["QBOT"], raw["PSRF"]):
        tair.append(t.mean() - 273.15)
        prec.append(np.clip(p, 0.0, None).sum() * step_s)              # kg m-2 s-1 = mm s-1 -> mm per month
        nirr.append(np.clip(s, 0.0, None).mean())                       # packing leaves small negatives
        e = np.clip(q, 0.0, None) * ps / (0.622 + 0.378 * np.clip(q, 0.0, None))   # Pa
        vp.append(e.mean() * VP_PER_PA)
    return {"tair": np.array(tair), "precip": np.array(prec), "nirr": np.array(nirr),
            "vapor_press": np.array(vp)}


def grid(ds, lat, lon):
    ds.createDimension("Y", 1)
    ds.createDimension("X", 1)
    for name, val, units in (("lat", lat, "degrees_north"), ("lon", lon, "degrees_east")):
        v = ds.createVariable(name, "f4", ("Y", "X"))
        v.units = units
        v[:] = val


def scalar_file(path, lat, lon, values, note, dtype="f4"):
    with netCDF4.Dataset(path, "w", format="NETCDF4") as ds:
        grid(ds, lat, lon)
        for name, (val, units) in values.items():
            v = ds.createVariable(name, dtype if not isinstance(val, int) else "i4", ("Y", "X"))
            v.units = units
            v[:] = val
        ds.note = note


def climate_file(path, clim, y0, lat, lon, note):
    n = len(clim["tair"])
    with netCDF4.Dataset(path, "w", format="NETCDF4") as ds:
        ds.createDimension("time", n)
        grid(ds, lat, lon)
        t = ds.createVariable("time", "f8", ("time",))
        t.units = f"days since {y0}-01-01 00:00:00"
        t.calendar = "365_day"
        starts = np.cumsum([0] + DAYS_IN_MONTH[:-1])
        t[:] = np.array([yr * 365 + starts[m] for yr in range(n // 12) for m in range(12)], dtype="f8")
        units = {"tair": "celsius", "precip": "mm month-1", "nirr": "W m-2", "vapor_press": VP_UNIT}
        for k, a in clim.items():
            v = ds.createVariable(k, "f4", ("time", "Y", "X"))
            v.units = units[k]
            v[:] = a.reshape(n, 1, 1)
        ds.note = note


def co2_file(path, years, co2, note):
    with netCDF4.Dataset(path, "w", format="NETCDF4") as ds:
        ds.createDimension("year", len(years))
        y = ds.createVariable("year", "i4", ("year",))
        y[:] = years
        c = ds.createVariable("co2", "f4", ("year",))
        c.units = "ppm"
        c[:] = co2
        ds.note = note


def fire_files(out, n_hist, n_proj, lat, lon, fri):
    scalar_file(out / "fri-fire.nc", lat, lon,
                {"fri": (int(fri), "years"), "fri_severity": (0, ""), "fri_jday_of_burn": (0, ""),
                 "fri_area_of_burn": (0, "")},
                f"no fire: fri {fri} years with severity 0; fire runs only where a stage's dsb switch is on")
    for name, n in (("historic-explicit-fire.nc", n_hist), ("projected-explicit-fire.nc", n_proj)):
        with netCDF4.Dataset(out / name, "w", format="NETCDF4") as ds:
            ds.createDimension("time", n)
            grid(ds, lat, lon)
            t = ds.createVariable("time", "f8", ("time",))
            t[:] = np.arange(n) * 365.0
            for v in ("exp_burn_mask", "exp_fire_severity", "exp_jday_of_burn", "exp_area_of_burn"):
                x = ds.createVariable(v, "i4", ("time", "Y", "X"))
                x[:] = 0
            ds.note = "no fire: exp_burn_mask 0 in every year"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--forcing-dir", type=Path, required=True, help="root folder of the forcing product")
    ap.add_argument("--product", choices=sorted(PRODUCTS), default="gswp3-w5e5")
    ap.add_argument("--lat", type=float, default=float(os.environ["A2MC_SITE_LAT"]) if os.environ.get("A2MC_SITE_LAT") else None)
    ap.add_argument("--lon", type=float, default=float(os.environ["A2MC_SITE_LON"]) if os.environ.get("A2MC_SITE_LON") else None)
    ap.add_argument("--y0", type=int, required=True)
    ap.add_argument("--y1", type=int, required=True)
    ap.add_argument("--co2-from", type=Path, help="a CO2 file in the developers' format (co2 on `year`)")
    ap.add_argument("--pct-sand", type=float)
    ap.add_argument("--pct-silt", type=float)
    ap.add_argument("--pct-clay", type=float)
    ap.add_argument("--elevation", type=float, help="m")
    ap.add_argument("--slope", type=float, help="degrees")
    ap.add_argument("--aspect", type=float, help="degrees")
    ap.add_argument("--drainage-class", type=int, choices=(0, 1), help="the model's drainage class (0 or 1)")
    ap.add_argument("--veg-class", type=int, help="community type written into vegetation.nc (runs force it)")
    ap.add_argument("--fri", type=int, default=2000, help="fire return interval written with severity 0")
    ap.add_argument("--proj-years", type=int, default=10, help="years of the placeholder projected files")
    ap.add_argument("--out", type=Path, help="the dataset folder to write; refused if it exists")
    ap.add_argument("--check-only", action="store_true", help="read and summarise the forcing, write nothing")
    a = ap.parse_args()

    if a.lat is None or a.lon is None:
        ap.error("--lat and --lon, or A2MC_SITE_LAT and A2MC_SITE_LON from the site config")
    prod = PRODUCTS[a.product]
    if not (prod["years"][0] <= a.y0 <= a.y1 <= prod["years"][1]):
        ap.error(f"{a.product} covers {prod['years'][0]}-{prod['years'][1]}")
    if not a.check_only:
        missing = [k for k in ("co2_from", "pct_sand", "pct_silt", "pct_clay", "elevation", "slope", "aspect",
                               "drainage_class", "veg_class", "out") if getattr(a, k) is None]
        if missing:
            ap.error("needed to write a dataset: " + ", ".join("--" + m.replace("_", "-") for m in missing))
        if abs(a.pct_sand + a.pct_silt + a.pct_clay - 100.0) > 0.5:
            ap.error("sand + silt + clay must sum to 100")
        if a.out.exists():
            sys.exit(f"{a.out} exists; a dataset is written once")

    stream, tag = next(iter(prod["vars"].values()))
    first = a.forcing_dir / prod["pattern"].format(stream=stream, tag=tag, year=a.y0, month=1)
    j, i, clat, clon = nearest_cell(first, prod["lat"], prod["lon"], a.lat, a.lon)
    print(f"site ({a.lat}, {a.lon}) -> {a.product} cell lat {clat} lon {clon} (index {j}, {i})")
    raw = read_monthly(a.forcing_dir, prod, a.y0, a.y1, j, i)
    clim = monthly_climate(raw, prod["steps_per_day"])
    nyr = a.y1 - a.y0 + 1
    ann_t = clim["tair"].reshape(nyr, 12).mean(axis=1)
    ann_p = clim["precip"].reshape(nyr, 12).sum(axis=1)
    summary = {"product": a.product, "forcing_dir": str(a.forcing_dir), "years": [a.y0, a.y1],
               "site_lat": a.lat, "site_lon": a.lon, "cell_lat": clat, "cell_lon": clon,
               "mean_annual_tair_degC": round(float(ann_t.mean()), 3),
               "mean_annual_precip_mm": round(float(ann_p.mean()), 1),
               "monthly_ranges": {k: [round(float(v.min()), 4), round(float(v.max()), 4)] for k, v in clim.items()},
               "vapor_press_unit": VP_UNIT}
    print(json.dumps(summary, indent=1))
    if a.check_only:
        return

    with netCDF4.Dataset(a.co2_from) as d:
        cy, cv = np.asarray(d["year"][:]), np.asarray(d["co2"][:], dtype="f8")
    sel = (cy >= a.y0) & (cy <= a.y1)
    if sel.sum() != nyr or cy[sel][0] != a.y0:
        sys.exit(f"{a.co2_from} does not cover {a.y0}-{a.y1}")

    out = a.out
    out.mkdir(parents=True)
    src = f"{a.product} cell ({clat}, {clon}), {a.forcing_dir}"
    climate_file(out / "historic-climate.nc", clim, a.y0, a.lat, a.lon, f"monthly from {src}; {a.y0}-{a.y1}")
    np_ = min(a.proj_years, nyr)              # the placeholder climate, CO2 and fire files share one length
    tail = {k: v[-12 * np_:] for k, v in clim.items()}
    climate_file(out / "projected-climate.nc", tail, a.y1 + 1, a.lat, a.lon,
                 f"PLACEHOLDER, not a projection: the last {np_} historic years repeated, for a case that runs no scenario stage")
    co2_file(out / "historic-co2.nc", cy[sel], cv[sel], f"cut to {a.y0}-{a.y1} from {a.co2_from}")
    co2_file(out / "projected-co2.nc", np.arange(a.y1 + 1, a.y1 + 1 + np_), np.repeat(cv[sel][-1], np_),
             "PLACEHOLDER, not a projection: the last historic value held, for a case that runs no scenario stage")
    fire_files(out, nyr, np_, a.lat, a.lon, a.fri)
    scalar_file(out / "vegetation.nc", a.lat, a.lon, {"veg_class": (int(a.veg_class), "")},
                "community type of the site; runs force it with --force-cmt")
    scalar_file(out / "drainage.nc", a.lat, a.lon, {"drainage_class": (int(a.drainage_class), "")}, "drainage class")
    scalar_file(out / "soil-texture.nc", a.lat, a.lon,
                {"pct_sand": (a.pct_sand, "percent"), "pct_silt": (a.pct_silt, "percent"), "pct_clay": (a.pct_clay, "percent")},
                "one texture for every mineral layer, as the model reads it")
    scalar_file(out / "topo.nc", a.lat, a.lon,
                {"elevation": (a.elevation, "m"), "slope": (a.slope, "degrees"), "aspect": (a.aspect, "degrees")}, "topography")
    scalar_file(out / "run-mask.nc", a.lat, a.lon, {"run": (1, "")}, "the one pixel runs")
    summary["written"] = sorted(p.name for p in out.iterdir())
    (out / "dataset_summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
