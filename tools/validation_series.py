"""Read and check a case's validation spec: the observations a round compares with but never scores.
visibility: public

A case's `validation/validation_series.yaml` lists its validation data, one series per key. Each series
gives its kind, its observation file and reader, the window it covers and the metrics to report. The
keys use the target vocabulary (`ECO_<var>`, `SOIL_<var>_<depth>cm`, `PFT<id>_<var>`),
so the extractors that read targets read these too. Nothing here is scored: no cost function and no
`tools/evaluate_case.py` path reads this file.

TWO KINDS, and when each may be read:
    process  a different physical quantity from every calibration target, such as the soil temperature
             and moisture a biomass-calibrated case grows in. Diagnosis may read it, to ask whether the
             simulated conditions explain a target the model misses; it never ranks members or selects
             parameter values. Read again in Phase 7.
    split    the same quantity as a calibration target, over a period or place the calibration leaves
             out (a split sample). Read only in Phase 7: reading it earlier, even to diagnose, lets the
             test data steer the calibration it is meant to test. It names the target it splits.

WHAT `check_spec` REFUSES (each an error):
    a series with no kind, or a kind other than `process` or `split`;
    a `process` series whose key is a calibration target's (the same quantity: a split, read only in Phase 7);
    a `split` series that names no calibration target, or one the targets file does not hold;
    a key no model variable resolves to, through the registries the extractors use;
    an observation file that does not exist, an unknown reader, or a column or target the file lacks;
    a window that is malformed, or holds no observation;
    an unknown metric, or a seasonal metric whose season the spec does not define;
    an acceptance criterion naming a series or a metric the spec does not list.

    from tools.validation_series import load_spec, check_spec, read_observations
    findings = check_spec(load_spec(path), case_dir)       # [] when clean

Design: memory/dev_logs/20261125d_Plan_A_Validation_Step_For_The_Offline_Agent.md (section 2).
Author: Jing Tao with Claude on Perlmutter
"""
import csv
import math
from pathlib import Path

import yaml

SPEC_NAME = "validation_series.yaml"

#: reader -> the field of a series' `observations` that selects its values in the file
READERS = {
    "modis_monthly": "column",   # year,month,day_mid,<column>
    "soil_monthly": "target",    # target,year,month,mean,std_across_sites,n_sites,sites,units
}
METRICS = {"nse", "kge", "rmse", "bias", "correlation", "peak_month", "amplitude"}
KINDS = ("process", "split")


def readable_in_diagnosis(series):
    """May diagnosis read this series before Phase 7? Only a `process` series may."""
    return isinstance(series, dict) and series.get("kind") == "process"
SEASONAL = {"bias_": "bias", "rmse_": "rmse"}   # bias_<season>, rmse_<season>


def default_spec_path(case_dir):
    """The case's validation spec, `validation/validation_series.yaml`."""
    return Path(case_dir) / "validation" / SPEC_NAME


def load_spec(path):
    """The spec as a mapping; raises ValueError when it is not one."""
    doc = yaml.safe_load(Path(path).read_text())
    if not isinstance(doc, dict):
        raise ValueError("%s is not a YAML mapping" % path)
    return doc


def _resolves(key, series=None):
    """The model variables a validation key resolves to: those a series declares under `model:` (an
    adapter model, read by its own script), else those the FATES and ELM extractors' registries give."""
    declared = ((series or {}).get("model") or {}).get("variable")
    if declared:
        return [declared] if isinstance(declared, str) else [v for v in declared if v]
    if key.startswith("ECO_"):
        from tools.extract_ecosystem_series import eco_candidate_variables
        return eco_candidate_variables(key)
    if key.startswith(("SOIL_", "SNOW_")):
        from tools.land_output_variables import parse_land_target_key, resolve_land_var
        parsed = parse_land_target_key(key)
        if not parsed:
            return []
        try:
            return [resolve_land_var(parsed[0])[0]]
        except KeyError:
            return []
    if key.startswith("PFT"):
        from tools.fates_output_variables import get_fates_variable
        try:
            var = get_fates_variable(key.split("_", 1)[1])
        except (KeyError, IndexError):
            return []
        return [var] if var else []
    return []


def _scored_keys(case_dir, targets_file=None):
    """The calibration-target keys of the case (its targets file, or the one a round names)."""
    from tools.targets_loader import parse_targets_yaml
    path = Path(targets_file) if targets_file else Path(case_dir) / "validation" / "targets.yaml"
    if not path.is_file():
        return set()
    return set(parse_targets_yaml(path))


def _obs_path(series, case_dir):
    f = (series.get("observations") or {}).get("file")
    if not f:
        return None
    p = Path(f)
    return p if p.is_absolute() else Path(case_dir) / p


def read_observations(series, case_dir):
    """[(year, month, value, uncertainty or None)] for one series, from its file and reader.

    Rows whose value is missing or not finite are dropped. The window is not applied here."""
    obs = series.get("observations") or {}
    reader, path = obs.get("reader"), _obs_path(series, case_dir)
    out = []
    with open(path, newline="") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        try:
            if reader == "modis_monthly":
                v, u = float(r[obs["column"]]), None
            elif reader == "soil_monthly":
                if r.get("target") != obs["target"]:
                    continue
                v = float(r["mean"])
                ucol = obs.get("uncertainty")
                u = float(r[ucol]) if ucol and r.get(ucol) not in (None, "") else None
            else:
                raise ValueError("unknown reader %r" % reader)
            y, m = int(float(r["year"])), int(float(r["month"]))
        except (KeyError, ValueError, TypeError):
            continue
        if math.isfinite(v):
            out.append((y, m, v, u))
    return out


def _in_window(y, m, window):
    y0, y1 = window["years"]
    return y0 <= y <= y1 and (not window.get("months") or m in window["months"])


def _window_problem(window, what):
    if not isinstance(window, dict) or "years" not in window:
        return "%s has no `years: [first, last]`" % what
    ys = window["years"]
    if not (isinstance(ys, list) and len(ys) == 2 and all(isinstance(y, int) for y in ys) and ys[0] <= ys[1]):
        return "%s's `years` must be [first, last] with first <= last, got %r" % (what, ys)
    ms = window.get("months")
    if ms is not None and not (isinstance(ms, list) and ms and all(isinstance(m, int) and 1 <= m <= 12 for m in ms)):
        return "%s's `months` must be a list of month numbers 1 to 12, got %r" % (what, ms)
    return None


def check_spec(spec, case_dir, targets_file=None):
    """Findings [(key or '-', message)] for a validation spec; empty when it is clean."""
    out = []
    series = spec.get("series")
    if not isinstance(series, dict) or not series:
        return [("-", "the spec has no `series` mapping")]
    seasons = spec.get("seasons") or {}
    for name, months in seasons.items():
        if not (isinstance(months, list) and months and all(isinstance(m, int) and 1 <= m <= 12 for m in months)):
            out.append(("-", "season %r must be a list of month numbers 1 to 12" % name))
    scored = _scored_keys(case_dir, targets_file)
    for key, s in series.items():
        if not isinstance(s, dict):
            out.append((key, "is not a mapping"))
            continue
        kind = s.get("kind")
        if kind not in KINDS:
            out.append((key, "kind %r is not `process` (a different quantity from every target) or `split` "
                             "(a target's quantity over another period or place)" % (kind,)))
        elif kind == "process" and key in scored:
            out.append((key, "is a calibration target's quantity, so it cannot be a `process` series: over "
                             "another period or place it is `kind: split`, read only in Phase 7"))
        elif kind == "split":
            target = s.get("target") or (key if key in scored else None)
            if not target:
                out.append((key, "is `kind: split` but names no calibration target (`target:`) it splits"))
            elif target not in scored:
                out.append((key, "splits calibration target %r, which the targets file does not hold" % target))
        if not _resolves(key, s):
            out.append((key, "resolves to no model variable: declare `model: {variable: ...}` for an adapter "
                             "model, or use a key the FATES and ELM extractors' registries know"))
        obs = s.get("observations") or {}
        reader = obs.get("reader")
        path = _obs_path(s, case_dir)
        if reader not in READERS:
            out.append((key, "reader %r is not one of %s" % (reader, ", ".join(sorted(READERS)))))
        elif not obs.get(READERS[reader]):
            out.append((key, "reader %s needs `observations.%s`" % (reader, READERS[reader])))
        if path is None or not path.is_file():
            out.append((key, "observation file %s does not exist" % (obs.get("file") or "(none given)")))
            continue
        problem = _window_problem(s.get("window"), "the window")
        if problem:
            out.append((key, problem))
        if reader in READERS and obs.get(READERS[reader]):
            with open(path, newline="") as fh:
                head = next(csv.reader(fh), [])
            if reader == "modis_monthly" and obs["column"] not in head:
                out.append((key, "column %r is not in %s" % (obs["column"], path.name)))
            elif not problem:
                inside = [o for o in read_observations(s, case_dir) if _in_window(o[0], o[1], s["window"])]
                if not inside:
                    out.append((key, "no observation in %s falls inside the window" % path.name))
        for metric in s.get("metrics") or []:
            base = next((b for p, b in SEASONAL.items() if str(metric).startswith(p)), None)
            if base and str(metric)[len(base) + 1:] not in seasons:
                out.append((key, "metric %r names a season the spec's `seasons` does not define" % metric))
            elif not base and metric not in METRICS:
                out.append((key, "metric %r is not one of %s" % (metric, ", ".join(sorted(METRICS)))))
    acc = spec.get("acceptance") or {}
    for rule, entries in acc.items():
        if not isinstance(entries, dict):
            out.append(("-", "acceptance rule %r must map series to a metric" % rule))
            continue
        for key, metric in entries.items():
            if key not in series:
                out.append((key, "acceptance rule %r names a series the spec does not list" % rule))
            elif metric not in (series[key].get("metrics") or []):
                out.append((key, "acceptance rule %r uses metric %r, which the series does not report"
                                 % (rule, metric)))
    return out
