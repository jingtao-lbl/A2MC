#!/usr/bin/env python3
"""Build a model's template case from its first real case plus the shared `use_cases/TEMPLATE/`.

visibility: public

WHEN. `onboard-model` step 16: after the model's reference case `use_cases/<Model>_<Case>/` has
completed a test run, and its run skill (step 15) is written. The reference case is the user's own
work and never ships; the template it produces ships publicly and seeds every later case of the
model, so it holds the model's structure and none of the case.

HOW IT COMBINES THE TWO.
  from TEMPLATE/   the skeleton every case carries: the folder READMEs, the empty knowledge stores,
                   the empty run ledger, the parameter-list schema, this model's config, round record,
                   README and targets seeds (the same per-model surgery `create_use_case.py` does),
                   with a short substitution table that names the model where TEMPLATE says "that
                   model".
  from the case    what the model needs to run, proven by the run: every file in `case_template/`
                   but its README, the target entries in `validation/targets.yaml`, and any config
                   key the step-14 config lacks. Each is de-sited: the case's name, its account, its
                   absolute paths, every observed value and every year key become placeholders.
  dropped          everything the case produced: data, logs, results, ledgers, reports, round files,
                   knowledge, scripts, the research plan.
  carried          the model template's OWN `scripts/`, when a template already exists: scripts
                   promoted there from the model's cases (the `add-tool` skill), not from this case.
                   A refresh is written elsewhere and merged by review, and without this the merge
                   would drop every promoted script. Their README is carried with them.
Then it regenerates the run-file and script indexes, runs `check_template_site_free.py --strict
--case` on the result, and prints a REVIEW list: the lines carried from the case that still hold a
literal value. The user reviews the template before it is committed; the review list is what to read.

    python tools/backfill_model_template.py --case use_cases/<Model>_<Case> [--out DIR] [--dry-run]

It refuses to overwrite an existing directory: a model's existing template is authored source, so a
refresh is written elsewhere with `--out` and merged by review.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tools"))

import create_use_case as cuc                                    # noqa: E402
from check_template_site_free import (YEAR_KEYS, YEAR_RE, PLACEHOLDER, check as site_free_check,  # noqa: E402
                                      code_part, case_site_values, name_pattern, value_pattern,
                                      run_file_pointers)

JUNK = shutil.ignore_patterns(".ipynb_checkpoints", "__pycache__", "*.pyc", ".DS_Store")
# An absolute path: not part of a URL (`https://host/x`), a `${VAR}/rel` expansion, a relative path,
# or the tail of a path whose head was already replaced (`<PATH_TO_OUTPUT_ROOT>/R1/x.nc`).
ABS_PATH = re.compile(r"(?<![\w$}/:.>])/(?:[A-Za-z0-9._-]+/)+[A-Za-z0-9._-]*")
# A commit or a checksum pins ONE case's binary or source; a template names the slot, not the value.
HEX_ID = re.compile(r"(?<![0-9a-fA-F])(?:[0-9a-f]{64}|[0-9a-f]{40})(?![0-9a-fA-F])")
KEY_ON_LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*[:=]")


def model_from_case(case_dir: Path) -> str:
    prefix = case_dir.name.split("_", 1)[0] if "_" in case_dir.name else ""
    for key in cuc.known_models():
        if cuc._read_prefix(key) == prefix:
            return key
    raise SystemExit(f"cannot tell the model of {case_dir.name}: no model has the prefix {prefix!r}; pass --model")


def base_config(case_dir: Path) -> Path:
    """The case's one base site config: not a round wrapper (`*_r<N>.sh`)."""
    cfgs = [p for p in sorted((case_dir / "config").glob("*_config*.sh"))
            if not re.search(r"_r\d+[a-z]?\.sh$", p.name)]
    if len(cfgs) != 1:
        raise SystemExit(f"REFUSED: expected one base config in {case_dir}/config, found "
                         f"{[p.name for p in cfgs]}")
    return cfgs[0]


def keys_of(text: str) -> dict:
    """Shell config keys and their full lines."""
    out = {}
    for line in text.splitlines():
        m = re.match(r"\s*export\s+([A-Z][A-Z0-9_]*)=", line)
        if m and m.group(1) not in out:
            out[m.group(1)] = line
    return out


def placeholder_name(key: str | None, fallback: str) -> str:
    return f"<{re.sub(r'[^A-Z0-9_]', '_', key.upper())}>" if key else fallback


class Desiter:
    """Replace one case's site values with placeholders, and keep a record of what remains."""

    def __init__(self, case_dir: Path, skeleton_cfg: str):
        self.name, self.short, values = case_site_values(str(case_dir))
        tpl_vals = keys_of(skeleton_cfg)
        # A case config value whose step-14 key holds a placeholder takes THAT placeholder, so the
        # template keeps the vocabulary its config already uses.
        self.subst: dict[str, str] = {}
        for line in base_config(case_dir).read_text().splitlines():
            m = re.match(r'\s*export\s+([A-Z][A-Z0-9_]*)=["\']?([^"\'#]*?)["\']?\s*(?:#.*)?$', line)
            # A purely numeric value (a year, a count) is never substituted globally: it would rewrite
            # every matching number in every file. Years are handled by YEAR_KEYS instead.
            if not m or not m.group(2) or "$" in m.group(2) or re.fullmatch(r"[0-9.,\s]+", m.group(2)):
                continue
            ph = PLACEHOLDER.search(tpl_vals.get(m.group(1), ""))
            if ph and len(m.group(2)) >= 3:
                self.subst[m.group(2)] = ph.group(0)
        for val, key in values.items():
            self.subst.setdefault(val, placeholder_name(key, "<SITE_VALUE>"))
        self.subst = dict(sorted(self.subst.items(), key=lambda kv: -len(kv[0])))
        self.review: list[str] = []

    def line(self, line: str, ext: str, rel: str, lineno: int) -> str:
        if lineno == 1 and line.startswith("#!"):     # an interpreter line is not a site path
            return line
        code = code_part(line, ext)
        if code is None:                         # prose: only host paths and accounts are replaced
            for val, ph in self.subst.items():
                line = value_pattern(val).sub(ph, line)
            return line
        rest = line[len(code):]
        for val, ph in self.subst.items():       # an account or a host path is replaced in comments too
            code, rest = value_pattern(val).sub(ph, code), value_pattern(val).sub(ph, rest)
        # Every remaining absolute path BEFORE the case name: a path that merely contains the name
        # becomes one placeholder, not a path with a placeholder spliced into it.
        key = (KEY_ON_LINE.match(code) or [None, None])[1]
        # A device path is the machine's, never a site value, so it is not replaced; a `/dev/null` is
        # flagged instead, since a template keeps every log, error and input it would discard.
        if "/dev/null" in code or "DEVNULL" in code:
            self.review.append(f"discard  {rel}:{lineno}: /dev/null throws away a log, an error or an "
                               f"input; write it under the run root or read on its own descriptor: "
                               f"{code.strip()[:90]}")
        code = ABS_PATH.sub(lambda m: m.group(0) if m.group(0).startswith("/dev/") else
                            placeholder_name(f"PATH_TO_{key}" if key else None, "<ABSOLUTE_PATH>"), code)
        code = HEX_ID.sub(lambda m: placeholder_name(key, "<HEX_ID>"), code)
        for n in sorted({self.name, self.short}, key=len, reverse=True):
            if len(n) >= 3:
                code = name_pattern(n).sub("<CASE>", code)
        m = re.match(r"(\s*(?:export\s+)?(%s)\s*[:=]\s*)(.+)" % "|".join(YEAR_KEYS), code, re.I)
        if m and YEAR_RE.search(m.group(3)) and not PLACEHOLDER.search(m.group(3)):
            q = "'" if m.group(3).strip().startswith("'") else ('"' if m.group(3).strip().startswith('"') else "")
            code = m.group(1) + q + placeholder_name(m.group(2), "<YEAR>") + q
        if re.match(r"#SBATCH\s+(?:--account[= ]|-A\s+)", code) and not PLACEHOLDER.search(code):
            code = re.sub(r"(--account[= ]|-A\s+)\S+", r"\1<HPC_ACCOUNT>", code)
        if code.strip() and not PLACEHOLDER.search(code) and re.search(r"\b(1[89]|20|21)\d\d\b|['\"][^'\"]{3,}['\"]", code):
            self.review.append(f"value    {rel}:{lineno}: {code.strip()[:110]}")
        if rest.strip() and not line.lstrip().startswith("#!"):
            # a comment carried from the case: prose no check can vet for names or site detail
            self.review.append(f"comment  {rel}:{lineno}: {rest.strip()[:110]}")
        return code + rest

    def text(self, text: str, rel: str) -> str:
        ext = Path(rel).suffix
        return "\n".join(self.line(l, ext, rel, i) for i, l in enumerate(text.split("\n"), 1))


def desite_targets(text: str, skeleton: str, d: Desiter) -> str:
    """The skeleton's header comments, then the case's target entries with every site value replaced."""
    head = []
    for l in skeleton.splitlines():
        if l.strip() and not l.lstrip().startswith("#"):
            break
        head.append(l)
    body = []
    for i, l in enumerate(text.splitlines(), 1):
        if l.lstrip().startswith("#"):
            continue                              # the case's prose stays with the case
        l = l.split(" #", 1)[0].rstrip()
        l = re.sub(r"^(\s*(?:-\s*)?observed\s*:\s*)\S.*$", r"\1X.X", l)
        l = re.sub(r"^(\s*site\s*:\s*)\S.*$", r"\1MySite", l)
        l = re.sub(r"^(\s*observation_(?:source|file)\s*:\s*)\S.*$",
                   lambda m: m.group(1) + ("<OBSERVATION_SOURCE>" if "source" in m.group(1) else "<OBSERVATION_FILE>"), l)
        body.append(d.line(l, ".yaml", "validation/targets.yaml", i))
    return "\n".join(head + body) + "\n"


def skeleton(root: Path, model: str, out: Path) -> None:
    """TEMPLATE/ with the per-model surgery create_use_case.py does, keeping the template names."""
    prefix = cuc.case_prefix(model)
    tpl_cfg, tpl_yml = cuc.template_pair(root, model)
    if not tpl_cfg.is_file():
        raise SystemExit(f"REFUSED: {tpl_cfg.relative_to(root)} is absent; `onboard-model` step 14 writes it")
    shutil.copytree(root / "use_cases" / "TEMPLATE", out, ignore=JUNK)
    for other in sorted((out / "config").iterdir()):
        if other.name.endswith(cuc.TEMPLATE_SUFFIXES) and other.name not in (tpl_cfg.name, tpl_yml.name):
            other.unlink()
    if (out / "config" / tpl_yml.name).is_file():
        (out / "config" / tpl_yml.name).rename(out / "config" / "calibration_rounds.yaml")
    for seed_suffix, subdir, dest_name in cuc.EXTRA_TEMPLATE_FILES:
        cuc._swap_extra_template_file(out, model, seed_suffix, subdir, dest_name)
    subs = [("use_cases/TEMPLATE", f"use_cases/{prefix}_template"),
            ("that model's run-workflow skill", f"`{model}-run-workflow`"),
            ("--model <name>", f"--model {model}"),
            ("TEMPLATE (model-agnostic). Copy this folder when creating a new case",
             f"{prefix}_template. Copy this folder when creating a new {prefix} case")]
    for p in sorted(out.rglob("*")):
        if p.is_file() and p.suffix in (".md", ".json", ".yaml", ".csv", ".sh"):
            t = p.read_text(encoding="utf-8")
            for a, b in subs:
                t = t.replace(a, b)
            p.write_text(t, encoding="utf-8")


def backfill(case_dir: Path, out: Path, model: str | None = None, root: Path = REPO,
             write_index: bool = True) -> tuple[list, list]:
    case_dir, out = case_dir.resolve(), out.resolve()
    model = model or model_from_case(case_dir)
    if out.exists():
        raise SystemExit(f"REFUSED: {out} exists. A model's template is authored source; write a "
                         f"refresh elsewhere with --out and merge it by review.")
    skeleton(root, model, out)
    cfg = out / "config" / f"{model}_template_config.sh"
    d = Desiter(case_dir, cfg.read_text())

    # config: the step-14 config, plus the keys the case added, de-sited
    have = keys_of(cfg.read_text())
    extra = [l for k, l in keys_of(base_config(case_dir).read_text()).items() if k not in have]
    if extra:
        block = "\n".join(d.line(l, ".sh", cfg.name, 0) for l in extra)
        cfg.write_text(cfg.read_text().rstrip("\n") + "\n\n# --- keys the reference case added "
                       "(backfill_model_template.py): review each one ---\n" + block + "\n")

    # case_template/: the launchers and the BASE run files the base config points at, de-sited.
    # A round's own variants (`run_r3_hourly.nml`) belong to that round and stay with the case.
    src_ct = case_dir / "case_template"
    case_ptrs = run_file_pointers(base_config(case_dir).read_text())
    tpl_ptrs = run_file_pointers(cfg.read_text())
    base_files = set(case_ptrs.values())
    # The case's base run file is written under the name the TEMPLATE's config points at, so a case
    # scaffolded from the template finds the file its config names.
    rename = {f: tpl_ptrs[k] for k, f in case_ptrs.items() if k in tpl_ptrs and tpl_ptrs[k] != f}
    if (case_dir / "config" / "binary_archive_manifest.json").is_file():
        d.review.append("not carried: config/binary_archive_manifest.json is the case's own record "
                        "(tools/binary_archive_manifest.py --generate writes one per case)")
    if src_ct.is_dir():
        for p in sorted(src_ct.iterdir()):
            if not p.is_file() or p.name == "README.md" or p.name.startswith("."):
                continue
            if base_files and p.suffix != ".sh" and p.name not in base_files:
                d.review.append(f"not carried: case_template/{p.name} (not a launcher, and not a run file "
                                f"the base config names)")
                continue
            try:
                t = p.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                d.review.append(f"case_template/{p.name}: binary, not copied")
                continue
            name = rename.get(p.name, p.name)
            if name != p.name:
                d.review.append(f"renamed: case_template/{p.name} -> {name}, the name the template config points at")
            (out / "case_template" / name).write_text(d.text(t, f"case_template/{name}"), encoding="utf-8")

    # scripts/: the existing model template's own, promoted from the model's cases; a refresh written
    # elsewhere carries them, so merging it by review cannot drop one.
    promoted = root / "use_cases" / f"{cuc.case_prefix(model)}_template" / "scripts"
    if promoted.is_dir() and promoted.resolve() != (out / "scripts").resolve():
        carried = [p for p in sorted(promoted.iterdir())
                   if p.is_file() and p.name != "README.md" and not p.name.startswith(".")]
        for p in carried:
            (out / "scripts").mkdir(exist_ok=True)
            shutil.copy2(p, out / "scripts" / p.name)
            d.review.append(f"carried: scripts/{p.name} from {promoted.parent.name}, a template "
                            f"promoted from the model's cases, not from this case")
        # The README travels with the scripts it describes: beside its generated index it can hold
        # hand-written text about them (which are tools run as they stand, and which are
        # templates), and the shared skeleton's README knows none of it.
        if carried and (promoted / "README.md").is_file():
            shutil.copy2(promoted / "README.md", out / "scripts" / "README.md")
            d.review.append(f"carried: scripts/README.md from {promoted.parent.name}, with the scripts it describes")

    # validation/targets.yaml: the skeleton's header, the case's targets
    tgt = case_dir / "validation" / "targets.yaml"
    if tgt.is_file():
        sk = out / "validation" / "targets.yaml"
        sk.write_text(desite_targets(tgt.read_text(), sk.read_text() if sk.is_file() else "", d))

    if write_index:
        try:
            import case_script_index as csi
            top = Path(subprocess.run(["git", "-C", str(out), "rev-parse", "--show-toplevel"],
                                      capture_output=True, text=True, check=True).stdout.strip())
            csi.write(out, top)
        except (subprocess.CalledProcessError, OSError, ImportError) as exc:
            d.review.append(f"indexes not regenerated ({exc}); run tools/case_script_index.py --case {out} --write")

    findings = site_free_check(str(out), str(case_dir), strict=True)
    return findings, d.review


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--case", required=True, type=Path, help="use_cases/<Model>_<Case>, the reference case")
    ap.add_argument("--model", help="model key (default: from the case's prefix)")
    ap.add_argument("--out", type=Path, help="default use_cases/<Prefix>_template")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    case = a.case if a.case.is_absolute() else REPO / a.case
    model = a.model or model_from_case(case)
    out = a.out or REPO / "use_cases" / f"{cuc.case_prefix(model)}_template"
    if a.dry_run:
        print(f"[dry-run] TEMPLATE/ + {case.name} -> {out}")
        return 0
    findings, review = backfill(case, out, model)
    print(f"wrote {out}")
    for line in review:
        print(f"  REVIEW  {line}")
    for rel, ln, msg in findings:
        print(f"  SITE    {rel}{':%d' % ln if ln else ''}: {msg}")
    print(f"{len(findings)} site finding(s), {len(review)} line(s) to review before committing")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
