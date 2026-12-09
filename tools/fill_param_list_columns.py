#!/usr/bin/env python3
"""Fill a parameter list's `default` column from the model checkout's parameter files and its `baseline` column from the case's base files.

visibility: public

THE TWO COLUMNS. A parameter list carries two values per row, and they are different things:

  * ``default``: the value the MODEL CHECKOUT carries, in the model's own default parameter
    files. The same at every site; for reference. It may lie outside the bounds.
  * ``baseline``: the value this case's calibration starts from, the value its base parameter
    files hold. It may equal the default, or differ from it: a parameter prescribed from a
    measurement at the site, or taken from the literature for similar sites, is a baseline that
    differs. The bounds are centred on the baseline.

Both are read the way everything else reads a list row: one row's canonical id (``name`` plus its
axis cell, as the adapter sampler builds it) asked of the model's backend
(``ModelBackend.read_list_value``) in the parameter file of the row's surface, routed as the
materializer routes it (``tools/check_param_list_against_base.py::route``). This tool parses no
model file itself.

WHAT IT DOES. Without ``--write`` it only reports, per column: how many rows are filled, how many
of the filled ones agree with the file the column should come from, and every disagreement. With
``--write`` it writes both columns, adding ``baseline`` after ``default`` (and ``default`` before
the lower bound) when the list lacks one, and leaves every other line of the file, comments
included, exactly as it was. A row in ``multiplier`` mode samples a factor on a whole array, so
neither column holds a file value for it: it is reported and left alone.

``--keep-baseline`` writes ``default`` only and leaves the list's own ``baseline`` cells as they
are. Use it for a list whose baseline was set by hand, from a measurement or the literature,
before the base files were written from it.

WHAT MAKES IT FAIL (exit 2): a row that resolves to nothing, or to several differing values, in
the checkout's files or the base files it was asked to read; a list with no rows; a file that
does not exist. With ``--write`` nothing is written when any row fails. Exit 1: the report found
cells that disagree with their files (only without ``--write``, where they are the finding).

Usage:
    python3 tools/fill_param_list_columns.py <list.csv> --model <model> \\
        --default-param <the checkout's primary parameter file or folder> \\
        [--default-secondary F] [--default-tertiary F] [--default-quaternary F] \\
        [--base-param F] [--secondary-param F] [--tertiary-base F] [--quaternary-base F] \\
        [--keep-baseline] [--write]
The base files default to the site config's ($A2MC_BASE_PARAM_FILE and its siblings), so with
the case's site config sourced only the list, the model and the checkout's files are needed.

Author: Jing Tao with Claude Code
"""
import argparse
import importlib
import io
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

RTOL = 1e-6
SURFACES = ("primary", "secondary", "tertiary", "quaternary")


def _number(cell):
    try:
        return float(str(cell).strip())
    except (TypeError, ValueError):
        return None


def _close(a, b, rtol=RTOL):
    return abs(a - b) <= rtol * max(abs(a), abs(b), 1e-300)


def _fmt(v):
    return "%.10g" % v


def read_values(ids, routing, backend, files, label):
    """{id: value} read from `files` for every id whose surface has a file, and the failures."""
    values, failures = {}, []
    for cid in ids:
        surface = routing.get(cid, "primary")
        if surface not in files:
            failures.append(f"{cid}: needs the {surface} surface and no {label} file was given for it")
            continue
        try:
            values[cid] = backend.read_list_value(files[surface], cid, surface)
        except (KeyError, ValueError) as e:
            failures.append(f"{cid}: does not resolve to one value in the {label} file "
                            f"{Path(files[surface]).name} ({surface}): {e}")
    return values, failures


def compare(rows, ids, column, values, skip):
    """(filled, agreeing, disagreements) for one column against the values read for it."""
    filled = agreeing = 0
    bad = []
    for row, cid in zip(rows, ids):
        if cid in skip:
            continue
        cell = _number(row.get(column))
        if cell is None:
            continue
        filled += 1
        if cid in values and _close(cell, values[cid]):
            agreeing += 1
        elif cid in values:
            bad.append(f"{cid}: the list's {column} is {cell:g} and the file holds {_fmt(values[cid])}")
    return filled, agreeing, bad


def rewrite(text, defaults, baselines, keep_baseline, row_ids):
    """The list's text with both columns written; every other line kept byte for byte."""
    import csv
    lines = text.splitlines(keepends=True)
    out, header, i_row = [], None, 0
    for line in lines:
        stripped = line.strip()
        eol = line[len(line.rstrip("\r\n")):]          # each line keeps its own ending (CRLF or LF)
        if header is None:
            if stripped and not stripped.startswith("#") and stripped.split(",")[0].strip() == "name":
                header = [c.strip() for c in next(csv.reader([stripped]))]
                if "default" not in header:
                    at = header.index("lower_bound") if "lower_bound" in header else len(header)
                    header.insert(at, "default")
                if "baseline" not in header:
                    header.insert(header.index("default") + 1, "baseline")
                out.append(",".join(header) + eol)
                old = [c.strip() for c in next(csv.reader([stripped]))]
                continue
            out.append(line)
            continue
        if not stripped or stripped.startswith("#"):
            out.append(line)
            continue
        cells = next(csv.reader([line.rstrip("\r\n")]))
        cell = dict(zip(old, cells))
        cid = row_ids[i_row]
        i_row += 1
        if cid in defaults:
            cell["default"] = _fmt(defaults[cid])
        if cid in baselines and not keep_baseline:
            cell["baseline"] = _fmt(baselines[cid])
        buf = io.StringIO()
        csv.writer(buf, lineterminator="").writerow([cell.get(c, "") for c in header])
        out.append(buf.getvalue() + eol)
    if header is None:
        raise ValueError("no header row starting with `name`")
    return "".join(out)


def fill(list_path, backend, default_files, base_files, keep_baseline=False, write=False):
    """(report lines, exit code). The work, separated from the command line so it can be tested."""
    from create_adapter_parameter_sample import canonical_pft_id, parse_param_modes
    from tools.check_bound_source import read_rows
    from tools.check_param_list_against_base import route

    rows, cols, _ = read_rows(Path(list_path))
    if not rows:
        return [f"ERROR {list_path}: no data rows"], 2
    ids = [canonical_pft_id(r.get("name", ""), r.get("pft", "")) for r in rows]
    modes = parse_param_modes(list_path) if "mode" in cols else {}
    skip = {cid for cid in ids if modes.get(cid, "absolute") == "multiplier"}
    wanted = [cid for cid in ids if cid not in skip]

    report, failures = [], []
    routing, problems = route(wanted, backend, default_files)
    failures += [f"routing in the checkout's files: {p}" for p in problems]
    defaults, f = read_values(wanted, routing, backend, default_files, "checkout")
    failures += f
    baselines = {}
    if base_files:
        routing_b, problems = route(wanted, backend, base_files)
        failures += [f"routing in the base files: {p}" for p in problems]
        baselines, f = read_values(wanted, routing_b, backend, base_files, "base")
        failures += f

    n = len(rows)
    for column, values, source in (("default", defaults, "the checkout"),
                                   ("baseline", baselines, "the base files")):
        if column not in cols:
            report.append(f"{column}: no such column")
            continue
        filled, agreeing, bad = compare(rows, ids, column, values, skip)
        report.append(f"{column}: {filled} of {n} rows filled; "
                      + (f"{agreeing} of them agree with {source}" if values else f"{source} not read"))
        report += [f"  {b}" for b in bad]
    if defaults and baselines:
        same = sum(1 for cid in wanted if cid in defaults and cid in baselines
                   and _close(defaults[cid], baselines[cid]))
        report.append(f"checkout against base: {same} of {len(wanted)} rows hold the same value")
    if skip:
        report.append(f"multiplier rows left alone: {len(skip)}")
    for msg in failures:
        report.append(f"ERROR {msg}")
    if failures:
        return report, 2
    if write:
        with open(list_path, newline="") as fh:       # newline="": read CRLF as CRLF, write it back so
            text = fh.read()
        with open(list_path, "w", newline="") as fh:
            fh.write(rewrite(text, defaults, baselines, keep_baseline, ids))
        report.append(f"written: {list_path} (default from the checkout"
                      + ("" if keep_baseline or not baselines else ", baseline from the base files") + ")")
        return report, 0
    disagree = any(line.startswith("  ") for line in report)
    return report, 1 if disagree else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("param_list")
    ap.add_argument("--model", default=os.environ.get("A2MC_MODEL"))
    ap.add_argument("--default-param", required=True,
                    help="the model checkout's primary parameter file or folder")
    ap.add_argument("--default-secondary")
    ap.add_argument("--default-tertiary")
    ap.add_argument("--default-quaternary")
    ap.add_argument("--base-param", default=os.environ.get("A2MC_BASE_PARAM_FILE"))
    ap.add_argument("--secondary-param", default=os.environ.get("A2MC_SECONDARY_PARAM_FILE"))
    ap.add_argument("--tertiary-base", default=os.environ.get("A2MC_BASE_PARAM_FILE_3"))
    ap.add_argument("--quaternary-base", default=os.environ.get("A2MC_BASE_PARAM_FILE_4"))
    ap.add_argument("--no-base", action="store_true", help="read no base files; fill `default` only")
    ap.add_argument("--keep-baseline", action="store_true",
                    help="write `default` only; keep the list's own baseline cells")
    ap.add_argument("--write", action="store_true", help="write the columns (default: report only)")
    a = ap.parse_args(argv)
    if not a.model:
        print("ERROR: give --model, or source the case's site config", file=sys.stderr)
        return 2
    try:
        importlib.import_module(f"models.{a.model}")
        from models import registry
        backend = registry.get_model(a.model)
    except Exception as e:
        print(f"ERROR: model '{a.model}' is not onboarded: {e}", file=sys.stderr)
        return 2
    default_files = {s: Path(p) for s, p in zip(SURFACES, (a.default_param, a.default_secondary,
                                                           a.default_tertiary, a.default_quaternary)) if p}
    base_files = {} if a.no_base else {
        s: Path(p) for s, p in zip(SURFACES, (a.base_param, a.secondary_param,
                                              a.tertiary_base, a.quaternary_base)) if p}
    for label, path in [("list", Path(a.param_list))] + list(default_files.items()) + list(base_files.items()):
        if not path.exists():
            print(f"ERROR: {label} file not found: {path}", file=sys.stderr)
            return 2
    report, code = fill(a.param_list, backend, default_files, base_files,
                        keep_baseline=a.keep_baseline, write=a.write)
    print(f"{a.param_list} ({a.model}): checkout "
          + ", ".join(f"{s}={p}" for s, p in default_files.items())
          + ("; base " + ", ".join(f"{s}={p}" for s, p in base_files.items()) if base_files else "; no base files"))
    for line in report:
        print("  " + line if not line.startswith("  ") else line)
    return code


if __name__ == "__main__":
    sys.exit(main())
