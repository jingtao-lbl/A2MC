#!/usr/bin/env python3
"""Archive a node-packed ecosys ensemble submission's record into its Phase-0 stem's run_tracking/ folder.

For an ecosys case, whose run files are a deck: the runscript, the plant-type files the ensemble writes, and a
submit.sh that runs the archived binary on the runscript. The run root is project space that may be cleaned;
run_tracking/ is the record (phase0-design Step 3). Two modes, because the submission hook requires the launcher and
the run files to be in the stem BEFORE the `sbatch`:

  pre   copies the launcher, the site config, one case's submit.sh, runscript, ecosys_runscript.txt and named deck
        files, and each worklist into run_tracking/submit_scripts/ and run_tracking/worklists/, and counts the binary
        line and run line of every staged case's submit.sh (submit_sh_run_lines.txt), so a case that differs shows;
  post  after (or during) the run: each node's START/worklist/deadline/binary/END lines from the allocation logs
        (<label>_launcher_start_lines.txt), every case's wall time from its DONE line (<label>_case_times.txt), every
        TIMEOUT/FAILED/SKIP/CLAIM FAILED line (<label>_failures.txt), the watcher's state file copied whole
        (state_<label>.json) and a digest of its log with consecutive repeats collapsed (<label>.digest.log), never
        the raw log.

It writes into the run_tracking/ folder beside itself.

Run (from the repository root, the round's site config sourced; copy it into the Phase-0 stem first, since it
writes into the run_tracking/ folder beside itself):
    python <this file> pre  --run-root "$A2MC_OUTPUT_DIR" --prefix <Case>_case --case <Case>_case0 \\
        --deck-files <the deck files the ensemble writes> --launcher use_cases/Ecosys_<Case>/case_template/submit_ensemble_packed.sh \\
        --worklist <worklist> [--worklist <worklist> ...] --site-config <the round's site config>
    python <this file> post --run-root "$A2MC_OUTPUT_DIR" --label gate --job <array job id> \\
        --watch-log <watch log> --watch-state <watch state json>

Author: Jing Tao with Claude Code
"""
from __future__ import annotations

import argparse
import collections
import datetime
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
RT = HERE / "run_tracking"
NODE_LINE = re.compile(r"^\[node \d+\] (START|worklist=|deadline=|binary|END)")
DONE = re.compile(r"^\[node (\d+) slot \d+\] DONE (\S+) in (\d+)s")
BAD = re.compile(r"^\[node \d+ slot \d+\] (TIMEOUT|FAILED|SKIP|CLAIM FAILED)")
WATCH = re.compile(r"(watching job|PROGRESS|MILESTONE|ENDED|DIED|end_hook|ON_END)")
STAMP = re.compile(r"^\[[^\]]*\]\s*")


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def pre(a):
    sub, wl = RT / "submit_scripts", RT / "worklists"
    sub.mkdir(parents=True, exist_ok=True)
    wl.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(a.launcher, sub / Path(a.launcher).name)
    shutil.copyfile(a.site_config, sub / Path(a.site_config).name)
    root = Path(a.run_root)
    case = root / a.case
    (sub / a.case).mkdir(exist_ok=True)
    for f in ["submit.sh", "runscript", "ecosys_runscript.txt"] + list(a.deck_files):
        shutil.copyfile(case / f, sub / a.case / f)
    for w in a.worklist:
        dst = wl / Path(w).name
        if Path(w).resolve() != dst.resolve():
            shutil.copyfile(w, dst)
    lines = collections.Counter()
    n = 0
    for s in sorted(root.glob(f"{a.prefix}*/submit.sh")):
        n += 1
        for line in s.read_text().splitlines():
            t = line.strip()
            if t.startswith("EXE=") or t.startswith('"$EXE" <'):
                lines[re.sub(r"\s+#.*$", "", t)] += 1
    with open(RT / "submit_sh_run_lines.txt", "w") as fh:
        fh.write(f"# binary and run lines of every staged case's submit.sh under {root} ({n} files), counted ({now()})\n")
        for line, c in lines.most_common():
            fh.write(f"{c:>7} {line}\n")
    print(f"pre: launcher, site config, {a.case}'s run files, {len(a.worklist)} worklist(s); {n} run scripts, "
          f"{len(lines)} distinct binary or run line(s)")


def post(a):
    root = Path(a.run_root)
    logs = sorted(root.glob(f"packed_{a.job}_*.out")) + sorted((root / "logs").glob(f"packed_{a.job}_*.out"))
    errs = sorted(root.glob(f"packed_{a.job}_*.err")) + sorted((root / "logs").glob(f"packed_{a.job}_*.err"))
    starts, times, bad = [], [], []
    for f in logs:
        for line in f.read_text(errors="replace").splitlines():
            if NODE_LINE.match(line):
                starts.append(line)
            m = DONE.match(line)
            if m:
                times.append((m.group(2), int(m.group(3)), m.group(1)))
    for f in errs:
        bad += [l for l in f.read_text(errors="replace").splitlines() if BAD.match(l)]
    with open(RT / f"{a.label}_launcher_start_lines.txt", "w") as fh:
        fh.write(f"# the start, worklist, deadline, binary and end lines each node of array {a.job} printed "
                 f"({len(logs)} allocation log(s), {now()})\n")
        fh.write("\n".join(starts) + "\n")
    with open(RT / f"{a.label}_case_times.txt", "w") as fh:
        t = sorted(s for _, s, _ in times)
        summary = (f"{len(t)} cases, {t[0]} s to {t[-1]} s, median {t[len(t) // 2]} s" if t else "no DONE line yet")
        fh.write(f"# per-case wall time in array {a.job}, from the launchers' DONE lines: case seconds node; {summary}\n")
        for case, s, node in sorted(times, key=lambda x: x[1]):
            fh.write(f"{case} {s} {node}\n")
    with open(RT / f"{a.label}_failures.txt", "w") as fh:
        fh.write(f"# TIMEOUT, FAILED, SKIP and CLAIM FAILED lines of array {a.job}'s allocation logs ({len(bad)}; {now()})\n")
        fh.write("\n".join(bad) + ("\n" if bad else ""))
    if a.watch_state and Path(a.watch_state).is_file():
        shutil.copyfile(a.watch_state, RT / f"state_{a.label}.json")
    if a.watch_log and Path(a.watch_log).is_file():
        keep, last = [], None
        for line in Path(a.watch_log).read_text(errors="replace").splitlines():
            body = STAMP.sub("", line)
            if WATCH.search(line) and body != last:
                keep.append(line)
                last = body
        with open(RT / f"{a.label}.digest.log", "w") as fh:
            fh.write(f"# digest of {Path(a.watch_log).name}: its state and milestone lines, consecutive repeats "
                     f"collapsed ({now()})\n")
            fh.write("\n".join(keep) + "\n")
    print(f"post: {len(logs)} allocation log(s), {len(times)} DONE, {len(bad)} failure line(s)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sp = ap.add_subparsers(dest="mode", required=True)
    p = sp.add_parser("pre")
    p.add_argument("--run-root", required=True)
    p.add_argument("--prefix", required=True)
    p.add_argument("--case", required=True, help="the case whose run files are archived (the baseline)")
    p.add_argument("--deck-files", nargs="*", default=[], help="deck files the ensemble writes, archived from that case")
    p.add_argument("--launcher", required=True)
    p.add_argument("--worklist", action="append", required=True)
    p.add_argument("--site-config", required=True)
    q = sp.add_parser("post")
    q.add_argument("--run-root", required=True)
    q.add_argument("--label", required=True)
    q.add_argument("--job", required=True)
    q.add_argument("--watch-log")
    q.add_argument("--watch-state")
    a = ap.parse_args()
    RT.mkdir(parents=True, exist_ok=True)
    (pre if a.mode == "pre" else post)(a)


if __name__ == "__main__":
    main()
