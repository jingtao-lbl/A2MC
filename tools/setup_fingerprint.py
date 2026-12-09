#!/usr/bin/env python3
"""Record, or check against the current files, the fingerprint of a case's setup: every input its model declares as setup, hashed from the case's sourced config.

visibility: public

WHAT IT IS FOR. A case's model setup report (`templates/reports/model_setup_report_template.md`)
describes the setup a round runs. A setup changed after the report was written (a new base deck, a
boundary moved, a forcing file swapped) leaves the report describing a setup no run uses, and nothing
in the report shows it. The fingerprint, written beside the report, is what makes that visible:
`tools/check_setup_report.py` runs `--check` before each ensemble design, and the ensemble-design
hook holds the design while the setup differs from what the report recorded.

WHAT COUNTS AS SETUP. Each model declares it in its spec, `ModelSpec.setup_inputs`: site-config
variables naming a file or folder (`VAR`, or `VAR/sub` for part of a folder that also holds run
products) or holding a plain value. The shared concepts BINARY, RUNTEMPLATE and COMMIT are always
added. ELM-FATES, the built-in path with no spec, uses `FATES_SETUP_INPUTS` below.

HOW. The config is sourced by bash in an environment with no A2MC variable of the caller's, so the
values are the config's own. A file is hashed by content (SHA256) up to `CONTENT_LIMIT` bytes, and
by size and modification time above it; a folder is the sorted list of its files' records.

WHAT WOULD MAKE IT FAIL (named first, per `feedback_a_check_that_cannot_fail`): `--check` exits 1
when an input's value, kind or digest differs from the recorded one, naming each input and, for a
folder, each file added, removed or changed. It exits 2 when nothing can be computed: no setup report
folder, no recorded fingerprint, no config, a config that does not source, or a model that cannot be
imported. A model whose spec declares no setup inputs is fingerprinted on the three shared concepts
alone; `tools/validate_adapter_parity.py` reports its empty field.

WHAT IT DOES NOT DO. A file an input only NAMES (a forcing file a namelist points at) is caught when
the name changes, not when the named file's contents change; a model that needs it hashed declares
that file's own variable.

Usage (from the repository root):
    source use_cases/<Model>_<Case>/config/<config>.sh && \
        python tools/setup_fingerprint.py --case use_cases/<Model>_<Case> --write [--report-dir <folder>]
    python tools/setup_fingerprint.py --case use_cases/<Model>_<Case> --check [--config <config.sh>]
Exit 0 written, or unchanged; 1 changed; 2 cannot compute.
Author: Jing Tao with Claude Code
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FILE_NAME = "setup_fingerprint.json"
CONTENT_LIMIT = 64 * 1024 * 1024
FOLDER_LISTING_LIMIT = 2000
ALWAYS = ("A2MC_MODEL_BINARY", "A2MC_MODEL_RUNTEMPLATE", "A2MC_MODEL_COMMIT")
#: ELM-FATES runs through CIME and has no ModelSpec; these are its site config's setup inputs.
FATES_SETUP_INPUTS = ("A2MC_DOMAIN_FILE", "A2MC_SURFACE_FILE", "A2MC_FORCING_DIR", "A2MC_BASE_PARAM_FILE")
SETUP_FOLDER = re.compile(r"^\d{8}z*[a-z]_.*Model_Setup", re.I)
ROUND_CONFIG = re.compile(r"_config_r(\d+)\.sh$")


def setup_inputs(model: str) -> tuple:
    """The variables the model declares as setup, with the shared concepts added."""
    if model in ("", "fates"):
        declared = FATES_SETUP_INPUTS
    else:
        sys.path.insert(0, str(REPO))
        import importlib
        importlib.import_module(f"models.{model}")
        from models import registry
        declared = tuple(registry.get_model(model).spec.setup_inputs)
    return tuple(declared) + tuple(v for v in ALWAYS if v not in declared)


def case_config(case_dir: Path, given: str | None = None) -> Path | None:
    """The config to source: the one given, else the highest round wrapper, else the site config."""
    if given:
        p = Path(given)
        return p if p.is_absolute() else (REPO / p)
    cfg = case_dir / "config"
    rounds = sorted((int(m.group(1)), p) for p in cfg.glob("*_config_r*.sh") if (m := ROUND_CONFIG.search(p.name)))
    if rounds:
        return rounds[-1][1]
    base = [p for p in sorted(cfg.glob("*_config.sh"))]
    return base[0] if base else None


def sourced_values(config: Path, names: list) -> dict:
    """Each variable's value after bash sources `config` in an environment free of the caller's A2MC
    variables. Raises RuntimeError when the config does not source."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("A2MC_")}
    script = 'source "$1" 1>&2 || exit 3; shift; for v in "$@"; do printf "%s\\0" "${!v}"; done'
    r = subprocess.run(["bash", "-c", script, "_", str(config)] + [n.split("/", 1)[0] for n in names],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=40, cwd=str(REPO))
    if r.returncode != 0:
        tail = r.stderr.decode(errors="replace").strip().splitlines()[-3:]
        raise RuntimeError(f"sourcing {config} failed (exit {r.returncode}): {' | '.join(tail)}")
    vals = r.stdout.decode(errors="replace").split("\0")[:len(names)]
    return dict(zip(names, vals))


def file_record(p: Path) -> str:
    st = p.stat()
    if st.st_size > CONTENT_LIMIT:
        return f"size:{st.st_size}:mtime:{int(st.st_mtime)}"
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return "sha256:" + h.hexdigest()


def input_record(name: str, value: str) -> dict:
    """One input's record: its value, kind (file, folder, value or missing) and digest."""
    sub = name.split("/", 1)[1] if "/" in name else ""
    path = Path(value) / sub if (value and sub) else Path(value) if value else None
    shown = value + (f"/{sub}" if sub else "")
    if path is not None and path.is_absolute():
        try:                                    # one repository, reached by two mounts or clones, is one value
            shown = "<repo>/" + str(path.resolve().relative_to(REPO.resolve()))
        except ValueError:
            pass
    rec = {"value": shown}
    if path is not None and path.is_file():
        rec.update(kind="file", digest=file_record(path))
    elif path is not None and path.is_dir():
        files = {}
        for root, dirs, names in os.walk(path):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for n in sorted(names):
                if not n.startswith("."):
                    f = Path(root) / n
                    files[str(f.relative_to(path))] = file_record(f)
        digest = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
        rec.update(kind="folder", digest="sha256:" + digest, n_files=len(files))
        if len(files) <= FOLDER_LISTING_LIMIT:
            rec["files"] = files
    elif sub or (value and value.startswith("/")):
        rec.update(kind="missing", digest="")
    else:
        rec.update(kind="value", digest="value:" + value)
    return rec


def compute(case_dir: Path, config: Path) -> dict:
    model = sourced_values(config, ["A2MC_MODEL"])["A2MC_MODEL"].strip()
    names = list(setup_inputs(model))
    values = sourced_values(config, names)
    return {"case": case_dir.name, "model": model or "fates", "config": str(config.relative_to(REPO))
            if config.is_relative_to(REPO) else str(config),
            "inputs": {n: input_record(n, values[n].strip()) for n in names}}


def newest_report_dir(case_dir: Path) -> Path | None:
    folders = sorted(p for p in (case_dir / "reports").glob("*") if p.is_dir() and SETUP_FOLDER.match(p.name))
    return folders[-1] if folders else None


def differences(old: dict, new: dict) -> list:
    out = []
    for name in sorted(set(old["inputs"]) | set(new["inputs"])):
        a, b = old["inputs"].get(name), new["inputs"].get(name)
        if a is None or b is None:
            out.append(f"{name}: {'added' if a is None else 'no longer declared'}")
            continue
        if a.get("value") != b.get("value"):
            out.append(f"{name}: {a.get('value')!r} -> {b.get('value')!r}")
        elif a.get("digest") != b.get("digest"):
            fa, fb = a.get("files"), b.get("files")
            if isinstance(fa, dict) and isinstance(fb, dict):
                changed = [f for f in sorted(set(fa) | set(fb)) if fa.get(f) != fb.get(f)]
                shown = ", ".join(changed[:8]) + (f" and {len(changed) - 8} more" if len(changed) > 8 else "")
                out.append(f"{name} ({a.get('value')}): {len(changed)} file(s) differ: {shown}")
            else:
                out.append(f"{name} ({a.get('value')}): contents changed")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--case", required=True, help="use_cases/<Model>_<Case>")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true", help="record the fingerprint beside the setup report")
    g.add_argument("--check", action="store_true", help="compare the recorded fingerprint with the current inputs")
    ap.add_argument("--report-dir", help="the setup report's folder (default: the newest *_Model_Setup* folder)")
    ap.add_argument("--config", help="the config to source (default: the highest round wrapper, else the site config)")
    a = ap.parse_args(argv)
    case_dir = Path(a.case) if Path(a.case).is_absolute() else REPO / a.case
    report_dir = Path(a.report_dir) if a.report_dir else newest_report_dir(case_dir)
    if report_dir is None or not report_dir.is_dir():
        print(f"no model setup report folder for {case_dir.name}")
        return 2
    cfg = case_config(case_dir, a.config)
    if cfg is None or not cfg.is_file():
        print(f"no config to source for {case_dir.name}")
        return 2
    try:
        now = compute(case_dir, cfg)
    except Exception as e:                                  # a config or a model import that fails
        print(f"cannot compute the setup fingerprint: {e}")
        return 2
    target = report_dir / FILE_NAME
    if a.write:
        now["written"] = _dt.date.today().isoformat()
        target.write_text(json.dumps(now, indent=1, sort_keys=True) + "\n")
        print(f"wrote {target.relative_to(REPO) if target.is_relative_to(REPO) else target}: "
              f"{len(now['inputs'])} input(s) from {now['config']}")
        return 0
    if not target.is_file():
        print(f"{report_dir.name} has no {FILE_NAME}: record it with --write when the report is written")
        return 2
    old = json.loads(target.read_text())
    diff = differences(old, now)
    if diff:
        print(f"the setup changed since {report_dir.name}'s fingerprint ({old.get('written', '?')}):")
        for d in diff:
            print("  " + d)
        return 1
    print(f"setup unchanged since {report_dir.name}'s fingerprint ({old.get('written', '?')})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
