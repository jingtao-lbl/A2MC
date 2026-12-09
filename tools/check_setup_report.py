#!/usr/bin/env python3
"""Does a case have its model setup report, with every required section, a row for the round being designed, and a setup unchanged since its fingerprint?

visibility: public

THE RULE. Every case writes a model setup report at setup, from
`templates/reports/model_setup_report_template.md`, before its first ensemble design: what the model
is given and how it is run, read back from the case's own input files. The setup is frozen within a
round; a change is adopted at a round boundary, and the report is then updated in place, with a row
for the new round in its "Setup by round" section and its fingerprint recorded again. A case reaching
Phase 0 with its setup scattered over logs, or with a report describing a setup no run uses, is what
this prevents (the account: `memory/dev_logs_adapterkit/20261201b_A_Model_Setup_Report_Is_Required_Before_Ensemble_Design.md`
and `memory/dev_logs_adapterkit/20261201d_A_Setup_Report_Follows_Its_Setup_Across_Rounds.md`).
`.claude/hooks/require-setup-report-before-ensemble-design.py` imports this module and refuses Phase 0
sampling, materializing and the case board's move to calibration until it passes.

WHAT IT CHECKS, per case:
  1. a report exists: a markdown file (not a caption, not a README) in a folder
     `use_cases/<Model>_<Case>/reports/<YYYYMMDDx>_Model_Setup*/` that git tracks or would track;
  2. the newest such report has a heading for every required section of the template
     (`REQUIRED`, matched by words in `##` and `###` headings, case-insensitive);
  3. its "Setup by round" section has a table row for the round being designed, the highest round
     the case's files name (`current_round`: its offline state files, its round config wrappers and
     `config/calibration_rounds.yaml`), written `R<n>`, `round <n>` or `<n>` in the row's first cell;
  4. the setup is unchanged since the fingerprint beside the report: `tools/setup_fingerprint.py
     --check`, run with the A2MC Python (`A2MC_PYTHON`, else `~/a2mc_env/bin/python`), since it
     imports the model's spec. With no such interpreter, item 4 is reported as not checked.

WHAT WOULD MAKE IT FAIL (named first, per `feedback_a_check_that_cannot_fail`): no folder with
`_Model_Setup` in its name under the case's `reports/`; a folder holding no report markdown; a report
missing a required heading; no row for the round being designed; no fingerprint beside the report;
or an input that differs from the fingerprint. Each is reported by name.

WHAT IT DOES NOT DO. It checks that the sections and the row exist and that the inputs did not change,
not what the report says: whether a value was read back from the inputs, whether the literature was
read, whether a difference was traced. That stays the report's to get right, under `write-report` and
the template's rules.

Standard library and Python 3.6 syntax, because a hook running under the system `python3` imports it.

Usage:
    python3 tools/check_setup_report.py --case use_cases/<Model>_<Case> [--config <config.sh>]
    python3 tools/check_setup_report.py --all [--no-fingerprint]      # every case, templates skipped
Exit 0 every checked case passes, 1 a case fails, 2 usage.
Author: Jing Tao with Claude Code
"""
import argparse
import glob
import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDER = re.compile(r"^\d{8}z*[a-z]_.*Model_Setup", re.I)
HEADING = re.compile(r"^#{2,3}\s+(.*)$")
#: (the template's section, words any one of which a heading must contain)
REQUIRED = (
    ("1. Executive summary", ("executive summary",)),
    ("2. What is simulated, and what the runs are compared with", ("simulated", "compared")),
    ("3. Domain and spatial resolution", ("domain",)),
    ("4. Vertical resolution", ("vertical",)),
    ("5. Time: the time step, the simulated period, the calendar and the output", ("time step", "time:")),
    ("6. Forcing", ("forcing",)),
    ("7. Prescribed inputs and the initial state", ("prescribed", "initial state")),
    ("8. Spin-up and run stages, as done", ("spin-up", "spin up", "spinup")),
    ("9. The model build", ("build",)),
    ("10. The runs made with this setup", ("runs",)),
    ("11. Literature", ("literature",)),
    ("12. Differences from the published configuration", ("differences", "publication", "published")),
    ("13. Open setup decisions", ("open setup decisions", "open decisions", "open questions")),
    ("14. Setup by round", ("setup by round",)),
    ("Skills and memory invoked", ("skills and memory invoked",)),
    ("Provenance", ("provenance",)),
)
ROUND_SECTION = "setup by round"
FINGERPRINT = "setup_fingerprint.json"


def _listed(case_dir, repo):
    """Files under the case's reports/ that git tracks or would track, when `repo` is a repository's top
    level; otherwise, or if git fails, a plain walk (a folder inside an ignored path is not judged by git)."""
    rel = os.path.relpath(os.path.join(case_dir, "reports"), repo)
    if os.path.exists(os.path.join(repo, ".git")):
        try:
            out = subprocess.run(["git", "-C", repo, "ls-files", "--cached", "--others", "--exclude-standard",
                                  "--", rel], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 universal_newlines=True, timeout=8)
            if out.returncode == 0:
                return [os.path.join(repo, p) for p in out.stdout.splitlines() if p.strip()]
        except Exception:
            pass
    found = []
    for root, _dirs, files in os.walk(os.path.join(case_dir, "reports")):
        found += [os.path.join(root, f) for f in files]
    return found


def setup_reports(case_dir, repo=REPO):
    """The report markdown files in the case's `*_Model_Setup*` folders, oldest folder first."""
    out = []
    for p in _listed(case_dir, repo):
        parts = os.path.relpath(p, os.path.join(case_dir, "reports")).split(os.sep)
        if len(parts) != 2 or not FOLDER.match(parts[0]):
            continue
        name = parts[1]
        if name.endswith(".md") and not name.endswith(".caption.md") and name.upper() != "README.MD" \
                and os.path.isfile(p):
            out.append(p)
    return sorted(out)


def _lines(report):
    try:
        with open(report, encoding="utf-8", errors="replace") as fh:
            return fh.read().splitlines()
    except OSError:
        return []


def missing_sections(report):
    """The template sections the report has no heading for."""
    heads = [m.group(1).lower() for m in (HEADING.match(ln) for ln in _lines(report)) if m]
    if not heads:
        return [s for s, _ in REQUIRED]
    return [s for s, words in REQUIRED if not any(w in h for h in heads for w in words)]


def current_round(case_dir):
    """The round being designed: the highest round the case's offline state files, round config
    wrappers and round record name, and 1 when none does."""
    found = [1]
    for p in glob.glob(os.path.join(case_dir, "memory", "workflow_state_offline_r*.json")):
        m = re.search(r"_r(\d+)\.json$", p)
        if m:
            found.append(int(m.group(1)))
    for p in glob.glob(os.path.join(case_dir, "config", "*_config_r*.sh")):
        m = re.search(r"_config_r(\d+)\.sh$", p)
        if m:
            found.append(int(m.group(1)))
    try:
        with open(os.path.join(case_dir, "config", "calibration_rounds.yaml"), errors="replace") as fh:
            for ln in fh:
                m = re.match(r"^\s*-?\s*round:\s*(\d+)\s*$", ln)
                if m:
                    found.append(int(m.group(1)))
    except OSError:
        pass
    return max(found)


def round_rows(report):
    """The rounds named in the first cell of the table rows of the report's "Setup by round" section."""
    rows, inside = set(), False
    for ln in _lines(report):
        m = HEADING.match(ln)
        if m:
            inside = ROUND_SECTION in m.group(1).lower()
            continue
        if inside and ln.lstrip().startswith("|"):
            first = ln.strip().strip("|").split("|")[0].strip().strip("*` ").lower()
            m = re.match(r"^(?:r|round\s*)?(\d+)\b", first)
            if m:
                rows.add(int(m.group(1)))
    return rows


def _interpreter():
    for cand in (os.environ.get("A2MC_PYTHON"), os.path.expanduser("~/a2mc_env/bin/python")):
        if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return None


def fingerprint_check(case_dir, report_dir, config=None):
    """(True unchanged / False changed or missing / None not checked, the tool's message)."""
    if not os.path.isfile(os.path.join(report_dir, FINGERPRINT)):
        return False, ("%s has no %s: record it with `source <the case's config> && python "
                       "tools/setup_fingerprint.py --case %s --write`" % (os.path.basename(report_dir), FINGERPRINT,
                                                                          os.path.relpath(case_dir, REPO)))
    py = _interpreter()
    if py is None:
        return None, "the setup fingerprint was not checked: no A2MC Python (A2MC_PYTHON, ~/a2mc_env/bin/python)"
    cmd = [py, os.path.join(REPO, "tools", "setup_fingerprint.py"), "--case", case_dir, "--check",
           "--report-dir", report_dir] + (["--config", config] if config else [])
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=55)
    except Exception as e:
        return None, "the setup fingerprint was not checked: %s" % e
    text = " ".join((r.stdout or "").split())
    return (True if r.returncode == 0 else False), text


def check_case(case_dir, repo=REPO, config=None, fingerprint=True):
    """(ok, the report checked or None, a message naming what is missing or changed)."""
    reports = setup_reports(case_dir, repo)
    case = os.path.basename(os.path.normpath(case_dir))
    if not reports:
        return False, None, ("%s has no model setup report: no markdown report in a folder "
                             "use_cases/%s/reports/<YYYYMMDDx>_Model_Setup_<Topic>/" % (case, case))
    report = reports[-1]
    rel = os.path.relpath(report, repo)
    problems = []
    miss = missing_sections(report)
    if miss:
        problems.append("lacks the template's sections: %s" % "; ".join(miss))
    rnd = current_round(case_dir)
    if ROUND_SECTION not in " ".join(m for m in miss).lower() and rnd not in round_rows(report):
        problems.append("its \"Setup by round\" section has no row for round %d, the round being designed; "
                        "add the row (what changed from the previous round, why, and whether results stay "
                        "comparable) and record the fingerprint again" % rnd)
    note = ""
    if fingerprint:
        ok, msg = fingerprint_check(case_dir, os.path.dirname(report), config)
        if ok is False:
            problems.append(msg)
        elif ok is None:
            note = "; " + msg
    if problems:
        return False, rel, "%s: %s" % (rel, " AND ".join(problems))
    return True, rel, "%s has every required section, a row for round %d and an unchanged setup%s" % (rel, rnd, note)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--case", help="use_cases/<Model>_<Case>")
    g.add_argument("--all", action="store_true", help="every case, the templates skipped")
    ap.add_argument("--config", help="the config the round runs with (default: the highest round wrapper, else the site config)")
    ap.add_argument("--no-fingerprint", action="store_true", help="skip the setup fingerprint check")
    a = ap.parse_args(argv)
    if a.case:
        cases = [a.case if os.path.isabs(a.case) else os.path.join(REPO, a.case)]
    else:
        root = os.path.join(REPO, "use_cases")
        cases = [os.path.join(root, d) for d in sorted(os.listdir(root))
                 if os.path.isdir(os.path.join(root, d)) and "_" in d and not d.startswith(".")
                 and d != "TEMPLATE" and not d.endswith("_template")]
    bad = 0
    for c in cases:
        if not os.path.isdir(c):
            print("no such case: %s" % c)
            return 2
        ok, _rep, msg = check_case(c, config=a.config, fingerprint=not a.no_fingerprint)
        bad += not ok
        print(("ok    " if ok else "MISS  ") + msg)
    print("%d of %d case(s) have a complete, current model setup report" % (len(cases) - bad, len(cases)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
