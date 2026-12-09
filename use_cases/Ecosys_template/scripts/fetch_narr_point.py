#!/usr/bin/env python3
"""Fetch 3-hourly NARR surface fields at a point (a 3x3 block of grid cells around it) over a range of years.

Reads NOAA PSL's public OPeNDAP server, subsetting each yearly file to the block, so no global file is
downloaded. Writes one NetCDF per variable, time-concatenated, plus a JSON summary of the grid point
(its index, coordinates and distance from the site) for the case log to cite. Each variable-year is
cached in <out>/parts/ as it arrives, and a server error retries that year, so a rerun resumes.

NARR runs from 1979; the server rate-limits (HTTP 429), so fetch a few variables in parallel at most, one
process per variable, never two processes on the same variable. Near a coast, check the block's land
mask before trusting the centre cell.

`--via download` reads the same yearly files from PSL's plain download host instead, for when the OPeNDAP
server is down (it answers "502 Proxy Error" or "DAP server error"): each yearly file, about 270 MB, is
downloaded whole into `--download-dir` on project space, the block is read from it, and the file is deleted
before the next. It writes the same cache files, so a run started one way resumes the other way.
First written for use_cases/Ecosys_Kougarok (memory/phase_results/20261127b_NARR_Forcing_At_The_Kougarok_Hillslope_For_The_Published_Run/).
Usage:
    python fetch_narr_point.py --lat <site latitude> --lon <site longitude, negative west> --years 1979 <last> \
        --out <directory on project space> --summary narr_point_summary.json [--vars air.2m apcp ...] \
        [--via opendap|download] [--download-dir <directory on project space>]
Author: Jing Tao with Claude Code
"""
import argparse
import json
import math
import os
import time
from pathlib import Path

import netCDF4
import numpy as np

URL = "https://psl.noaa.gov/thredds/dodsC/Datasets/NARR/monolevel/{var}.{year}.nc"
DOWNLOAD_URL = "https://downloads.psl.noaa.gov/Datasets/NARR/monolevel/{var}.{year}.nc"
VIA = {}                                                   # main() sets VIA["download"] to the download directory
# NARR file name -> the 3-D variable inside it
VARS = {
    "air.2m": "air", "rhum.2m": "rhum", "shum.2m": "shum", "uwnd.10m": "uwnd", "vwnd.10m": "vwnd",
    "apcp": "apcp", "dswrf": "dswrf", "dlwrf": "dlwrf", "pres.sfc": "pres",
}


def nearest(lat2d, lon2d, lat, lon):
    d = (lat2d - lat) ** 2 + ((lon2d - lon) * math.cos(math.radians(lat))) ** 2
    j, i = np.unravel_index(np.argmin(d), d.shape)
    return int(j), int(i)


def km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(a))


def download(url, dest: Path, tries=5):
    """Download `url` to `dest` whole (written to a .part file, then renamed); retry with backoff."""
    import shutil
    import urllib.request
    for k in range(tries):
        try:
            tmp = dest.with_name(dest.name + ".part")
            with urllib.request.urlopen(url, timeout=300) as r, open(tmp, "wb") as fh:
                shutil.copyfileobj(r, fh, length=8 << 20)
            os.replace(tmp, dest)
            return dest
        except OSError:
            if k == tries - 1:
                raise
            time.sleep(10 * (k + 1))


def local_name(url):
    """`<var>.<year>.nc` of a yearly file's URL, the name it is downloaded under."""
    return url.rsplit("/", 1)[1]


def open_retry(url, tries=5):
    """The yearly file as a Dataset: through OPeNDAP, or downloaded first with `--via download`."""
    if "download" in VIA:
        dest = VIA["download"] / local_name(url)
        if not dest.is_file():
            var, year = local_name(url)[:-3].rsplit(".", 1)
            download(DOWNLOAD_URL.format(var=var, year=year), dest)
        return netCDF4.Dataset(dest)
    for k in range(tries):
        try:
            return netCDF4.Dataset(url)
        except OSError:
            if k == tries - 1:
                raise
            time.sleep(5 * (k + 1))


def discard(url):
    """Delete a downloaded yearly file once its block is cached (`--via download` only)."""
    if "download" in VIA:
        (VIA["download"] / local_name(url)).unlink(missing_ok=True)


def read_year(fname, vname, year, js, is_, tries=8, chunk=730):
    """One year's block, read in time chunks; a server error re-opens and retries that year."""
    for k in range(tries):
        try:
            d = open_retry(URL.format(var=fname, year=year))
            v = d.variables[vname]
            n = v.shape[0]
            data = np.concatenate([np.asarray(v[s:min(s + chunk, n), js, is_], dtype="float32")
                                   for s in range(0, n, chunk)])
            t = np.asarray(d.variables["time"][:], dtype="float64")
            out = data, t, getattr(v, "units", ""), d.variables["time"].units
            d.close()
            return out
        except (OSError, RuntimeError, AttributeError, KeyError) as e:
            # a proxy error returns an HTML page in place of the data, which surfaces as any of these:
            # a DAP error on the read, or a missing attribute or variable on the next access
            if k == tries - 1:
                raise
            print(f"  retry {k + 1} for {fname} {year}: {type(e).__name__}: {e}", flush=True)
            discard(URL.format(var=fname, year=year))      # a damaged download is fetched again
            time.sleep(10 * (k + 1))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True, help="degrees east, negative west")
    ap.add_argument("--years", type=int, nargs=2, required=True, metavar=("FIRST", "LAST"))
    ap.add_argument("--out", type=Path, required=True, help="directory for the NetCDF files")
    ap.add_argument("--summary", type=Path, required=True, help="JSON summary to write")
    ap.add_argument("--vars", nargs="+", choices=sorted(VARS), default=sorted(VARS),
                    help="NARR files to fetch (default all); run one process per variable to fetch in parallel")
    ap.add_argument("--via", choices=("opendap", "download"), default="opendap",
                    help="opendap: subset on PSL's OPeNDAP server; download: whole yearly files from its download host")
    ap.add_argument("--download-dir", type=Path, default=None,
                    help="with --via download, where yearly files are held while read (default <out>/download)")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    if a.via == "download":
        VIA["download"] = a.download_dir or (a.out / "download")
        VIA["download"].mkdir(parents=True, exist_ok=True)

    first = open_retry(URL.format(var="air.2m", year=a.years[0]))
    lat2d, lon2d = first.variables["lat"][:], first.variables["lon"][:]
    j, i = nearest(lat2d, lon2d, a.lat, a.lon)
    js, is_ = slice(j - 1, j + 2), slice(i - 1, i + 2)
    block_lat, block_lon = np.asarray(lat2d[js, is_]), np.asarray(lon2d[js, is_])
    first.close()
    discard(URL.format(var="air.2m", year=a.years[0]))

    counts = {}
    parts = a.out / "parts"
    parts.mkdir(exist_ok=True)
    for fname in a.vars:
        vname = VARS[fname]
        series, times, units, tunits = [], [], None, None
        for year in range(a.years[0], a.years[1] + 1):
            part = parts / f"{fname}.{year}.npz"
            if not part.is_file():          # resume: a year already fetched is not fetched again
                data, t, u, tu = read_year(fname, vname, year, js, is_)
                tmp = parts / f"{fname}.{year}.partial.npz"    # written whole, then renamed, so a
                np.savez(tmp, data=data, time=t, units=u, tunits=tu)   # second process never reads half a file
                os.replace(tmp, part)
                discard(URL.format(var=fname, year=year))
            z = np.load(part)
            series.append(z["data"])
            times.append(z["time"])
            units, tunits = str(z["units"]), str(z["tunits"])
        data, t = np.concatenate(series), np.concatenate(times)
        counts[fname] = int(t.size)
        with netCDF4.Dataset(a.out / f"narr_{fname}_{a.years[0]}_{a.years[1]}.nc", "w") as o:
            o.createDimension("time", t.size)
            o.createDimension("y", 3)
            o.createDimension("x", 3)
            tv = o.createVariable("time", "f8", ("time",))
            tv[:], tv.units = t, tunits
            o.createVariable("lat", "f4", ("y", "x"))[:] = block_lat
            o.createVariable("lon", "f4", ("y", "x"))[:] = block_lon
            dv = o.createVariable(vname, "f4", ("time", "y", "x"), zlib=True)
            dv[:], dv.units = data, units
            o.source = (DOWNLOAD_URL if "download" in VIA else URL).format(var=fname, year="YYYY")
            o.center_index_yx = f"{j},{i} (block center is [1,1])"
        print(f"{fname}: {t.size} records", flush=True)

    summary = {
        "site_lat": a.lat, "site_lon": a.lon,
        "narr_center_index_yx": [j, i],
        "narr_center_lat": float(block_lat[1, 1]), "narr_center_lon": float(block_lon[1, 1]),
        "distance_km_site_to_center": round(km(a.lat, a.lon, float(block_lat[1, 1]), float(block_lon[1, 1])), 2),
        "years": a.years, "records_per_variable": counts, "out_dir": str(a.out),
    }
    a.summary.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
