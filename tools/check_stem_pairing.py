#!/usr/bin/env python
"""Assert the STEM INVARIANT: every `phase_results/{stem}/` has a matching `logs/{stem}.md`.

WHY THIS EXISTS. The invariant is stated in four skills (`phase3-diagnosis`, `phase4-hypothesis`,
`calibration-log`, `calibration-discipline`) and until now enforced by none.
`check_offline_log_evidence.py` validates logs that EXIST and is structurally blind to a folder
whose log is missing -- it cannot report an absence it never enumerates.

MEASURED COST OF THE GAP. Two folders on one campaign sat orphaned for days
(`20260827d_phase1_exploration_...`, `20260831a_phase1_exploration_...`) and were found only by a
hand-rolled loop during a periodic review. An orphan is not cosmetic: the folder holds the figures
and scripts a log cites as its evidence, so an orphan is evidence with nothing pointing at it, and a
log written later under a DIFFERENT stem silently leaves it stranded.

THE SECOND FAILURE IT GUARDS, which is subtler and is what prompted this file. `PhaseLogger`'s
`_offline_letter` scans `logs/`, `phase_results/` AND the session's own stems for used same-day
letters. So a HAND-CREATED artifacts folder reserves a letter before its log exists, the logger then
takes the next one, and the two disagree. On 2026-09-05 that put a Phase-4 log at letter `c` and the
Phase-3 log that preceded it at `d`, so a lexical walk of the day's logs narrated the hypothesis
before the diagnosis.

**The fix for the CAUSE is NOT simply "use `topic_artifact_dir()`", and this file said that for a
day before being corrected.** `topic_stem` keys the letter on the DESCRIPTOR, so
`topic_artifact_dir(phase, X)` and `log_*(title=Y)` mint from X and Y and produce two DIFFERENT
stems whenever those strings differ -- which is the normal case, since one reads like a folder name
and the other like a title. The session that wrote this checker then reproduced the identical bug
an hour later WHILE USING `topic_artifact_dir()`, for exactly that reason.

So the contract is: **pass `topic_artifact_dir(phase, S)` and `log_*(title=S)` THE SAME STRING.**
`PhaseLogger` now warns when it mints a second stem for one phase/round/cycle/iteration on one day,
which is that mistake's signature; this checker catches the state that survives the warning.

**Directional, on purpose.** A folder without a log is an ERROR. A log without a folder is FINE --
an analysis-only phase legitimately produces no artifacts, and erroring on it would push people to
create empty folders to satisfy a checker, which is worse than the thing being checked.

WHICH FOLDERS ARE HELD TO IT (PI, 2026-10-27). Three kinds, by `classify()`:

  phase    a `{date}{letter}_phase{N}_...` folder, of any age      -> an ERROR without its record
  new      any other dated folder from PAIR_ALL_DATED_FROM on      -> an ERROR without its record
  legacy   any other dated folder from before that date            -> a WARNING only

A folder's RECORD is `logs/{stem}.md`, or `model_evolution/{stem}.md` for a model-evolution stem,
whose record lives there. The legacy class exists because the rule first covered phase folders
only: measured on the day it widened, 69 older non-phase folders had no log of their own stem,
most of them paired with a log whose descriptor drifted from the folder's (memory/dev_logs_adapterkit/20261027g_*).

AT COMMIT, `--staged` reads the git INDEX, not the disk, and judges what the commit does (pre-commit
check 38): files staged under a held folder whose record is neither tracked nor staged is an ERROR,
and so is deleting or renaming a held folder's record while the folder stays. A held orphan the
commit does not touch, in a case it does touch, is a WARNING. A legacy folder never blocks a commit.

A STALE RECORD IS THE THIRD THING `--staged` REPORTS. A log is the write-up of its folder
(`calibration-log`), so a commit that changes files in a folder whose record is tracked, without
staging that record, may leave the record saying something the folder no longer supports: a job
table changed to FAILED while the log still says the job is running, which is what this rule was
added for (memory/dev_logs_adapterkit/20261106b_*). It is a WARNING, never an error: refreshing an
archive or redrawing a figure can leave every sentence of the log true, and only the author can tell.
It names the folder, a few of the staged files, and the record to reread.

3.6-compatible on purpose: `.claude/hooks/remind-calibration-discipline.py` runs under the system
python3 and loads `classify()` from this file, so the hook and the check apply one rule.

Exit: 0 clean, 1 warnings only, 2 errors.

Run:  python tools/check_stem_pairing.py [--site use_cases/<Model>_<Case>] [--all]
      python tools/check_stem_pairing.py --staged          # what pre-commit check 38 runs

Author: Jing Tao with Claude on Perlmutter
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

PHASE_STEM = re.compile(r"^(\d{8})([a-z]+)_phase(\d)_")
DATED_STEM = re.compile(r"^(\d{8})([a-z]+)_")
STEM = PHASE_STEM                     # the name this module exported before the widening

#: From this date (YYYYMMDD) every dated folder must pair, not only a phase folder (PI, 2026-10-27).
PAIR_ALL_DATED_FROM = "20261027"

#: Where a folder's record may live, under the case's `memory/`.
RECORD_DIRS = ("logs", "model_evolution")

#: The kinds of folder an orphan of which is an ERROR rather than a warning.
HELD = ("phase", "new")


def classify(name):
    """'phase', 'new' or 'legacy' for a dated folder name; None for one that is not dated."""
    m = DATED_STEM.match(name)
    if not m:
        return None
    if PHASE_STEM.match(name):
        return "phase"
    return "new" if m.group(1) >= PAIR_ALL_DATED_FROM else "legacy"


def _hint(name, records):
    """The record a drifted folder most likely belongs to. An orphan is almost always a stem that
    drifted by a letter or a descriptor, and naming the near-miss turns a report into a fix."""
    m, p = DATED_STEM.match(name), PHASE_STEM.match(name)
    if p:
        kin = sorted(n for n in records if PHASE_STEM.match(n)
                     and PHASE_STEM.match(n).group(1) == p.group(1)
                     and PHASE_STEM.match(n).group(3) == p.group(3))
        what = "same-day, same-phase"
    else:
        kin = sorted(n for n in records if n.startswith(m.group(0)))
        what = "same date and letter"
    if kin:
        return "  nearest %s record(s): %s" % (what, ", ".join(kin))
    return "  no record for that date%s exists at all" % (" and phase" if p else " and letter")


def check_site(site):
    """(errors, warnings) for one case directory, read from the DISK."""
    res = site / "memory" / "phase_results"
    errors, warns = [], []
    if not res.is_dir():
        # A PATH THAT IS NOT A CASE MUST NOT REPORT CLEAN. `--site` takes a path
        # (`use_cases/<Model>_<Case>`), and passing a bare case name resolves to a directory that does not
        # exist, whose missing phase_results returned zero errors and printed "stem pairing clean".
        # Measured 2026-09-07: an entire session's stem-pairing reports were vacuous for exactly
        # that reason, and a real orphan was caught by PhaseLogger's own warning instead.
        # A case legitimately without phase_results yet is a WARN; a path that is not a directory
        # at all is an ERROR, because it is a typo rather than a state.
        if not site.is_dir():
            errors.append("NOT A CASE DIRECTORY: %s\n"
                          "  --site takes a PATH, e.g. --site use_cases/<Model>_<Case>, not a bare case name"
                          % site)
        else:
            warns.append("%s has no memory/phase_results yet; nothing to pair" % site)
        return errors, warns
    records = set()
    for sub in RECORD_DIRS:
        d = site / "memory" / sub
        if d.is_dir():
            records |= {p.stem for p in d.glob("*.md")}
    for d in sorted(res.iterdir()):
        kind = classify(d.name) if d.is_dir() else None
        if kind is None or d.name in records:
            continue
        rel = d.relative_to(site.parent.parent) if site.parent.parent in d.parents else d
        if kind in HELD:
            errors.append("ORPHAN artifacts folder has no matching log:\n    %s\n%s"
                          % (rel, _hint(d.name, records)))
        else:
            warns.append("LEGACY folder with no record of its own stem (it predates the %s rule, "
                         "so this only warns):\n    %s\n%s" % (PAIR_ALL_DATED_FROM, rel,
                                                             _hint(d.name, records)))
    return errors, warns


# ---------------------------------------------------------------- --staged, for pre-commit check 38

_FOLDER = re.compile(r"^(use_cases/[^/]+)/memory/phase_results/([^/]+)/")
_RECORD = re.compile(r"^(use_cases/[^/]+)/memory/(?:%s)/([^/]+)\.md$" % "|".join(RECORD_DIRS))
_CASE = re.compile(r"^(use_cases/[^/]+)/")


def _git(root, *args):
    return subprocess.run(["git"] + list(args), cwd=str(root), stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, universal_newlines=True).stdout


def _staged_changes(root):
    """[(status letter, [paths])] from `git diff --cached --name-status -M -z`. A rename or a copy
    carries two paths, old then new; every other status carries one."""
    toks = [t for t in _git(root, "diff", "--cached", "--name-status", "-M", "-z").split("\0")]
    out, i = [], 0
    while i < len(toks) and toks[i]:
        st = toks[i][0]
        n = 2 if st in "RC" else 1
        out.append((st, toks[i + 1:i + 1 + n]))
        i += 1 + n
    return out


def staged_check(root):
    """(errors, warnings, n_touched) for what the staged commit does, read from the INDEX."""
    folders, records = set(), set()
    for p in _git(root, "ls-files", "--cached", "-z", "--", "use_cases").split("\0"):
        m = _FOLDER.match(p)
        if m:
            folders.add((m.group(1), m.group(2)))
            continue
        m = _RECORD.match(p)
        if m:
            records.add((m.group(1), m.group(2)))

    touched, dropped, cases, restaged, files = set(), set(), set(), set(), {}
    for st, paths in _staged_changes(root):
        for p in paths:
            c = _CASE.match(p)
            if c:
                cases.add(c.group(1))
        new = paths[-1]
        if st != "D":
            m = _FOLDER.match(new)
            if m:
                touched.add((m.group(1), m.group(2)))
                files.setdefault((m.group(1), m.group(2)), []).append(new[m.end():])
            m = _RECORD.match(new)
            if m:
                restaged.add((m.group(1), m.group(2)))
        if st in "DR":
            m = _RECORD.match(paths[0])
            if m:
                dropped.add((m.group(1), m.group(2)))

    errors, warns = [], []
    for case, stem in sorted(touched):
        kind = classify(stem)
        if kind is None or (case, stem) in records:
            continue
        msg = ("%s/memory/phase_results/%s/ is staged, and neither %s/memory/logs/%s.md nor a "
               "model_evolution record of that stem is tracked or staged"
               % (case, stem, case, stem))
        (errors if kind in HELD else warns).append(msg + ("" if kind in HELD else
                                                          " (a legacy folder, so not blocking)"))
    for case, stem in sorted(dropped):
        kind = classify(stem)
        if kind is None or (case, stem) not in folders or (case, stem) in records:
            continue
        msg = ("this commit deletes or renames the record of %s/memory/phase_results/%s/, and the "
               "folder stays" % (case, stem))
        (errors if kind in HELD else warns).append(msg)
    for case, stem in sorted(touched):
        if classify(stem) is None or (case, stem) not in records or (case, stem) in restaged:
            continue
        changed = files.get((case, stem), [])
        shown = ", ".join(changed[:3]) + (", ..." if len(changed) > 3 else "")
        warns.append("the folder changed and its record did not: %d file(s) staged under "
                     "%s/memory/phase_results/%s/ (%s), and its record (memory/logs/%s.md or "
                     "memory/model_evolution/%s.md) is not staged. A log is the write-up of its folder: "
                     "reread it and update anything the folder no longer supports, in this commit "
                     "(memory feedback_stem_folder_change_updates_its_log)"
                     % (len(changed), case, stem, shown, stem, stem))
    for case, stem in sorted(folders):
        if (case in cases and (case, stem) not in records and (case, stem) not in touched
                and (case, stem) not in dropped and classify(stem) in HELD):
            warns.append("orphan this commit does not touch: %s/memory/phase_results/%s/ has no "
                         "record. Not blocking; it belongs in that case's open threads"
                         % (case, stem))
    return errors, warns, len(touched)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--site", default=None, help="a single use_cases/<Model>_<Case> directory")
    ap.add_argument("--all", action="store_true", help="every case under use_cases/")
    ap.add_argument("--staged", action="store_true",
                    help="judge the staged commit against the git index (pre-commit check 38)")
    a = ap.parse_args()

    if a.staged:
        root = _git(Path.cwd(), "rev-parse", "--show-toplevel").strip()
        if not root:
            print("ERROR  not inside a git repository; --staged reads the index")
            return 2
        errors, warns, n = staged_check(Path(root))
        for e in errors:
            print("ERROR  " + e)
        for w in warns:
            print("WARN   " + w)
        if errors:
            print("\n%d staged folder(s) with no record. Write the folder's log with the SAME stem "
                  "(PhaseLogger.topic_artifact_dir(phase, S) and log_*(title=S) with one string S), "
                  "stage it in this commit, or restore the record this commit removes."
                  % len(errors))
            return 2
        print("stem pairing (staged): %d touched folder(s), none without its record." % n)
        return 1 if warns else 0

    repo = Path(__file__).resolve().parents[1]
    if a.site:
        sites = [Path(a.site)]
    else:
        sites = sorted(p for p in (repo / "use_cases").iterdir()
                       if p.is_dir() and (p / "memory" / "phase_results").is_dir())
    errors, warns = [], []
    for s in sites:
        e, w = check_site(s)
        errors += e
        warns += w

    for e in errors:
        print("ERROR  " + e)
    for w in warns:
        print("WARN   " + w)
    n = len(sites)
    if errors:
        print("\n%d orphaned artifacts folder(s) across %d case(s). The stem invariant is that every "
              "phase_results/{stem}/ has a logs/{stem}.md. Mint the folder with "
              "PhaseLogger.topic_artifact_dir(phase, S) and write the log with log_*(title=S) "
              "passing THE SAME STRING S -- the stem is derived from that string, so a folder "
              "named from a descriptor and a log titled differently will not pair, which is how "
              "most of these arise. Naming a folder by hand does it too."
              % (len(errors), n))
        return 2
    print("stem pairing clean: every held phase_results/{stem}/ has its record, across %d case(s)%s."
          % (n, " (%d legacy warning(s) above)" % len(warns) if warns else ""))
    return 1 if warns else 0


if __name__ == "__main__":
    sys.exit(main())
