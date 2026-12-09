#!/usr/bin/env python3
"""Stop hook -- do not end a turn with a case's run ledger, table or offline state behind its work.

visibility: public

WHY AT THE END OF A TURN. The run ledger, the table generated from it and the offline state's
decisions are written after the work they describe, so each depends on being remembered; the end of
a turn is the last moment the agent can still act on a reminder. The account is
`memory/dev_logs_adapterkit/20261014a_*`.

WHAT IT CHECKS, for each case THIS SESSION WROTE TO, as its own transcript records (`session_writes`):
a file it wrote or edited under `use_cases/<Model>_<Case>/`, or a Bash command naming the case that
writes there (a redirect into it, a copy, a commit, a submission, a ledger or state write) or runs a
script in one of its phase-results folders. Read from the transcript, not from the clone's
uncommitted files, because two sessions can share one clone and each must answer only for its own
work; a command that only READS a case does not count, nor one that only writes its board (its
`CASE_STATE.json` and `TODO.md`, which a session not working the case may keep), and with no
readable transcript nothing is checked:

  1. RUNS NOT SETTLED. A ledger record still `submitted`/`running` whose scheduler job has ended,
     and which names a `run_dir` or `run_root` (so `record_run_status.py settle` can read the
     model's verdict). One `sacct` call covers every such job.
  2. TABLE BEHIND ITS LEDGER. `memory/SIMULATIONS_r{RR}.md` differs from what the ledger renders.
     `record_run_status.py` rewrites the table on every save, so this means a hand edit.
  3. A MODEL-EVOLUTION RECORD NEWER THAN THE STATE. A record under `memory/model_evolution/`
     modified during this session after the newest decision in the case's active offline state.
     The calibration loop already keeps the state current; model-evolution work is where it fell
     behind, so that is what this asks about.
  4. FIGURES WITHOUT A CAPTION. A figure in `memory/phase_results/`, modified or untracked in the
     working tree and written since the session started, whose caption is missing or still a
     draft. A batch job or a redraw writes figures through no tool call, so this is the first point
     at which they can be seen (added 2026-10-23, after eight such figures were committed uncaptioned).
  5. A SELF-REVIEW SERIES ENDED WITHOUT ITS REPORT. A cron that fired a self-review and was then
     deleted in this session, whose case holds no self-evaluation report dated since
     (`tools/check_self_eval_report.py`, `self-evals` Step 6). It runs whether or not this session
     touched a case, since cancelling the cron is the event that makes the report due.
  6. A WATCHER THIS SESSION LAUNCHED IS DEAD. A `tools/watch_slurm_array.sh ... -s <state>` launch in
     this session's transcript whose state file now reads DIED, STALE (not terminal, heartbeat older
     than two poll intervals) or a terminal claim whose counts do not add up. Heartbeat and
     arithmetic only, no `sacct`, to fit the hook's budget; `tools/check_watcher_state.py` runs the
     full test. Once per state file per session (Decision 4 of the checker-wiring plan,
     `memory/dev_logs_adapterkit/20261023o_Plan_Wire_The_Fourteen_Rarely_Run_Checkers_Into_Skills_Hooks_And_Memory.md`):
     the end of a turn is the moment the agent can still relaunch the watcher or query the array.
  7. THE LOOP STOPPED SHORT OF A GATE. For a case this session wrote to IN THE TURN NOW ENDING (since
     the person's last typed message), the active round's `resolve_next_action()` is `run_phase` or
     `close` (not a `gate`, not `done`, and not the design phase, which ends in an ensemble
     submission the person approves) and no run in that round's ledger is still in flight. `calibration-goal` pauses only at a human gate and names this
     kind of guard as the optional way to harden that habit; the end of a turn is where the habit
     fails. A first open thread addressed to a person does not count as a gate: a review can be owed
     while the loop goes on, as it does under a delegated gate.
  Figures (check 4) are further limited to the phase-results folders this session wrote to.

WHAT IT DOES. Any finding blocks the stop once, with the commands that fix it, as
`{"decision": "block", "reason": ...}`. When Claude Code is already continuing because of a stop
hook (`stop_hook_active`), it does not block again: the reason has been delivered, and blocking on
a condition the agent cannot resolve in-turn (a peer session's record, an unreadable scheduler)
would only loop. Any internal error exits 0 silently: a broken check must never trap a session.

Author: Jing Tao with Claude
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT))


def _reexec_if_old():
    """The hook is registered as `python3`, which on some machines is older than the tools it
    imports (they need 3.8). Re-run under the project's interpreter, found the way the pre-commit
    hook's `pick_py` finds it; with none available, return False and the hook stays silent."""
    if sys.version_info >= (3, 8):
        return True
    if os.environ.get("A2MC_STOP_HOOK_REEXEC"):
        return False
    for cand in (os.environ.get("A2MC_PYTHON", ""),
                 os.path.expanduser("~/a2mc_env/bin/python3"),
                 os.path.join(os.environ.get("A2MC_VENV", ""), "bin", "python3")):
        if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
            os.environ["A2MC_STOP_HOOK_REEXEC"] = "1"
            os.execv(cand, [cand, os.path.abspath(__file__)])
    return False


def _git(*args) -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT)] + list(args), capture_output=True,
                              text=True, timeout=20).stdout
    except Exception:
        return ""


def session_start(transcript_path: str):
    """The first timestamp in the session transcript (UTC, as written), or None."""
    try:
        with open(transcript_path) as fh:
            for _ in range(50):
                line = fh.readline()
                if not line:
                    break
                ts = (json.loads(line) or {}).get("timestamp")
                if ts:
                    return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except Exception:
        pass
    return None


_CASE = re.compile(r"use_cases/([A-Za-z0-9][A-Za-z0-9._-]*)/")
_STEM = re.compile(r"use_cases/([A-Za-z0-9][A-Za-z0-9._-]*)/memory/phase_results/([^/\s\"';|&)]+)")
_REDIRECT = re.compile(r">>?\s*[\"']?([^\s\"';|&)]*use_cases/[^\s\"';|&)]+)")
_STEM_SCRIPT = re.compile(r"use_cases/[A-Za-z0-9][A-Za-z0-9._-]*/memory/phase_results/[^/\s\"';|&)]+/[^/\s\"';|&)]+\.py\b")
_WRITE_VERB = re.compile(
    r"(?:^|[\s;&|(])(?:cp|mv|mkdir|rm|tee|touch|rsync|ln|sbatch|nohup)\s"
    r"|\bsed\s+-i|\bgit\s+(?:add|commit|mv|rm)\b"
    r"|submit_run\.py|record_run_status\.py|write_phase_log\.py|create_use_case\.py"
    r"|\.save\(|--append-to\b|--out\b|--output\b")
# A case's BOARD (CASE_STATE.json and the TODO.md generated from it) records what people owe the case,
# and is often written by a session that is not working the case. So a `tools/case_state.py` command,
# with everything it names, and a path to either board file are removed before a command is read for
# writes: a board write attributes no case, while a command that also writes the case otherwise still
# does. A shell segment ends at ; & | or a newline, so a quoted argument holding one of those can leave
# a tail behind, which errs toward attributing.
_BOARD_CMD = re.compile(r"[^;&|\n]*case_state\.py[^;&|\n]*")
_BOARD_FILE = re.compile(r"use_cases/[A-Za-z0-9][A-Za-z0-9._-]*/(?:CASE_STATE\.json|TODO\.md)(?![\w.-])")
_WRITE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
# A message the person typed: Claude Code marks it `"origin": {"kind": "human"}`; tool results and
# injected text carry no such origin.
_HUMAN = re.compile(r'"origin":\s*\{\s*"kind":\s*"human"')


def session_writes(transcript_path: str):
    """(cases, stems) THIS session wrote to, read from its own transcript.

    A case counts when a Write or Edit call's path is under `use_cases/<case>/`, or a Bash command,
    its `$NAME` assignments expanded, redirects into the case, runs a script in one of its
    phase-results folders, or names it alongside a write (a copy, a commit, a submission, a ledger
    or state write). A stem, `<case>/<phase-results folder>`, counts the same way, so the
    figures a job or a redraw this session started are its own. A command that only reads a case is
    not counted, and neither is a template folder, nor a write to the case's board (`_BOARD_CMD`). A heuristic for Bash, documented as one: a read
    and a write in one command attribute the case, which errs toward checking.

    Also returns `turn`: the cases written since the person's last typed message, i.e. in the turn
    now ending, which is what the drive check (check 7) asks about.
    """
    cases, stems, turn = set(), set(), set()
    try:
        fh = open(transcript_path, errors="ignore")
    except (OSError, TypeError):
        return cases, stems, turn
    with fh:
        for line in fh:
            if _HUMAN.search(line) and '"toolUseResult"' not in line:
                turn = set()                   # a message the person typed starts a new turn
                continue
            if "use_cases/" not in line or '"tool_use"' not in line:
                continue
            try:
                content = ((json.loads(line) or {}).get("message") or {}).get("content") or []
            except Exception:
                continue
            for blk in content if isinstance(content, list) else []:
                if not (isinstance(blk, dict) and blk.get("type") == "tool_use"):
                    continue
                inp = blk.get("input") or {}
                if blk.get("name") in _WRITE_TOOLS:
                    texts = [_BOARD_FILE.sub(" ", str(inp.get("file_path") or inp.get("notebook_path") or ""))]
                elif blk.get("name") == "Bash":
                    raw = str(inp.get("command") or "")
                    cmd = _BOARD_FILE.sub(" ", _BOARD_CMD.sub(" ", _expand(raw, raw)))
                    texts = [m.group(1) for m in _REDIRECT.finditer(cmd)]
                    texts += [m.group(0) for m in _STEM_SCRIPT.finditer(cmd)]
                    if _WRITE_VERB.search(cmd):
                        texts.append(cmd)
                else:
                    continue
                for t in texts:
                    named = {m.group(1) for m in _CASE.finditer(t)}
                    cases |= named
                    turn |= named
                    stems |= {"%s/%s" % (m.group(1), m.group(2)) for m in _STEM.finditer(t)}
    real = {c for c in cases if c != "TEMPLATE" and not c.endswith("_template")
            and (ROOT / "use_cases" / c / "memory").is_dir()}
    return real, {s for s in stems if s.split("/", 1)[0] in real}, turn & real


def _rounds(case: str, prefix: str):
    out = []
    for p in (ROOT / "use_cases" / case / "memory").glob(prefix + "_r*.*"):
        m = re.search(r"_r(\d+)\.", p.name)
        if m:
            out.append((int(m.group(1)), p))
    return sorted(out)


def _rows(text: str) -> list:
    """The table's rows only. The banner is prose that may be reworded between versions; the rows
    are the content that must agree with the ledger."""
    return [l for l in text.splitlines() if l.startswith("| ")]


def check_runs_and_tables(cases) -> list:
    from tools import record_run_status as rrs
    problems, pending = [], []
    for case in sorted(cases):
        for rnd, p in _rounds(case, "run_records"):
            try:
                data = json.loads(p.read_text())
            except Exception:
                continue
            tp = rrs.table_path(str(ROOT / "use_cases" / case), rnd)
            if tp.exists() and _rows(tp.read_text()) != _rows(rrs.render_table(data, rnd)):
                problems.append(f"{case} r{rnd:02d}: {tp.name} no longer matches its ledger (a hand "
                                f"edit?). Regenerate: python tools/record_run_status.py table "
                                f"--per-case --case-dir use_cases/{case} --round {rnd} --out {tp}")
            for r in data.get("records", []):
                if (r.get("status") in rrs.OPEN_STATUSES and r.get("job_id")
                        and (r.get("run_dir") or r.get("run_root"))):
                    pending.append((case, rnd, r))
    if pending:
        states = rrs._job_states([r["job_id"] for _, _, r in pending])
        done = {}
        for case, rnd, r in pending:
            st = states.get(str(r["job_id"]), "")
            if rrs._is_terminal(st):
                done.setdefault((case, rnd), []).append(f"{r['case']} (job {r['job_id']}, {st})")
        for (case, rnd), names in sorted(done.items()):
            problems.append(f"{case} r{rnd:02d}: {len(names)} run(s) ended but are still open in the "
                            f"ledger: {', '.join(names)}. Settle them: python "
                            f"tools/record_run_status.py settle --case-dir use_cases/{case} "
                            f"--round {rnd}")
    return problems


def check_state(cases, since) -> list:
    from tools.check_workflow_state_offline import newest_decision_time
    problems = []
    for case in sorted(cases):
        rs = _rounds(case, "workflow_state_offline")
        if not rs:
            continue
        rnd, sp = rs[-1]
        try:
            st = json.loads(sp.read_text())
        except Exception:
            continue
        if st.get("converged"):
            continue
        newest = newest_decision_time(st.get("decisions"))
        try:
            t_dec = datetime.fromisoformat(newest).timestamp() if newest else 0.0
        except ValueError:
            t_dec = 0.0
        t_ses = since.timestamp() if since is not None else 0.0
        me = ROOT / "use_cases" / case / "memory" / "model_evolution"
        # `at` is recorded to the second while mtime is sub-second, so a record written in the
        # same second as its decision would otherwise read as newer; one second is that resolution.
        late = sorted(p.name for p in me.glob("*.md")
                      if p.name != "README.md" and p.stat().st_mtime > max(t_dec + 1.0, t_ses))
        if late:
            problems.append(f"{case}: model-evolution record(s) changed after the newest decision in "
                            f"{sp.name} ({newest or 'none'}): {', '.join(late)}. Record what they "
                            f"establish: WorkflowStateOffline.load(calibration_round={rnd}, "
                            f"site_dir='use_cases/{case}').add_decision(finding, rationale).save()")
    return problems


def check_figures(cases, since, stems=None) -> list:
    """Figures written during this session, in a touched case's phase folders, with no caption yet.

    A batch job or a redraw writes figures through no tool call, so no edit-time hook sees them;
    the end of a turn is the first moment they can be noticed. Reads `git status` (tracked-modified
    and untracked, never ignored) and keeps only files modified since the session started. With
    `stems` (`<case>/<phase-results folder>` keys from `session_writes`), only figures in a folder
    this session wrote to count, so another session's figures in the same case are not this one's.
    """
    from tools.figure_provenance import caption_state
    t_ses = since.timestamp() if since is not None else 0.0
    problems = []
    for case in sorted(cases):
        out = _git("status", "--porcelain", "--untracked-files=all", "--",
                   f"use_cases/{case}/memory/phase_results")
        bad = {"missing": [], "draft": []}
        for line in out.splitlines():
            path = line[3:].strip().split(" -> ")[-1].strip('"')
            p = ROOT / path
            if not path.endswith(".png") or not p.is_file() or p.stat().st_mtime <= t_ses:
                continue
            if stems is not None and "%s/%s" % (case, path.split("/phase_results/", 1)[-1].split("/", 1)[0]) not in stems:
                continue
            s = caption_state(p)
            if s in bad:
                bad[s].append(path.split("/phase_results/", 1)[-1])
        for key, label in (("missing", "have no caption"), ("draft", "have a caption still in draft")):
            if bad[key]:
                shown = ", ".join(bad[key][:6]) + (f" (+{len(bad[key]) - 6} more)" if len(bad[key]) > 6 else "")
                problems.append(f"{case}: {len(bad[key])} figure(s) written this session {label}: {shown}. "
                                f"View each and caption it -- a job's or a redraw's figures count too; "
                                f"save_figure (tools/figure_provenance.py) drafts one")
    return problems


def check_drive(cases) -> list:
    """Check 7: a case whose calibration loop has more to do before a human gate, with nothing in flight.

    `cases` are the cases written in the turn now ending (`session_writes`'s third value). For each,
    the active round's `resolve_next_action()`: `run_phase` or `close` means the driver's next step
    is the agent's own. Not for the design phase, which ends in an ensemble submission, an expensive
    action the person approves, and whose setup gates the resolver does not see. Held back by a run
    in that round's ledger whose job has not ended (an unreadable scheduler counts as not ended, so
    the guard errs toward silence).
    """
    from tools.workflow_state_offline import WorkflowStateOffline
    from tools import record_run_status as rrs
    from tools.case_state import addressed_to_a_person
    problems = []
    for case in sorted(cases):
        rs = _rounds(case, "workflow_state_offline")
        if not rs:
            continue
        rnd, _sp = rs[-1]
        try:
            st = WorkflowStateOffline.load(calibration_round=rnd, site_dir=str(ROOT / "use_cases" / case))
            na = st.resolve_next_action()
        except Exception:
            continue
        if na.kind not in ("run_phase", "close") or (na.kind, na.phase) == ("run_phase", "design"):
            continue
        open_jobs = []
        for r2, lp in _rounds(case, "run_records"):
            if r2 != rnd:
                continue
            try:
                recs = json.loads(lp.read_text()).get("records", [])
            except Exception:
                continue
            open_jobs += [str(r["job_id"]) for r in recs
                          if r.get("status") in rrs.OPEN_STATUSES and r.get("job_id")]
        if open_jobs:
            states = rrs._job_states(open_jobs)
            if any(not rrs._is_terminal(states.get(j, "")) for j in open_jobs):
                continue
        step = next((t.get("next_action", "") for t in st.data.get("open_threads", [])
                     if t.get("next_action") and not addressed_to_a_person(t.get("next_action", ""))), "")
        problems.append(
            f"{case} round {rnd}: the loop's next action is {na.kind} {na.phase} ({na.detail}), and no run "
            f"of the round is in flight." + (f" The state's next step: {step[:220]}." if step else "") +
            " `calibration-goal` pauses only at a human gate (a Phase-6 decision, a curated-knowledge "
            "write, an expensive or irreversible action, a hard stop), and this is none of them: continue "
            "now with `calibration-goal`, which dispatches the phase skill. If it is a gate the state does "
            "not show, say which and record it in the case's state.")
    return problems


def check_self_eval_report(transcript_path: str) -> list:
    """A self-review cron deleted in this session whose case has no self-evaluation report since."""
    if not transcript_path or not os.path.isfile(transcript_path):
        return []
    from tools.check_self_eval_report import problems
    return problems(Path(transcript_path), ROOT)


_WATCHER = re.compile(r"watch_slurm_array\.sh\b([^\n;&|]*)")
_STATE_ARG = re.compile(r"""(?:^|\s)-s\s+("[^"]+"|'[^']+'|\S+)""")
_ASSIGN = re.compile(r"""(?:^|[;&|\s(])([A-Za-z_][A-Za-z0-9_]*)=("[^"]*"|'[^']*'|[^\s;&|)]+)""")


def _expand(text: str, cmd: str) -> str:
    """$NAME / ${NAME} from assignments in the command itself, then from the environment."""
    env = {k: v.strip("'\"") for k, v in _ASSIGN.findall(cmd)}
    for _ in range(3):
        new = re.sub(r"\$\{([A-Za-z_]\w*)\}|\$([A-Za-z_]\w*)",
                     lambda m: env.get(m.group(1) or m.group(2), os.environ.get(m.group(1) or m.group(2), m.group(0))),
                     text)
        if new == text:
            break
        text = new
    return text


def watcher_states(transcript_path: str) -> list:
    """State files of the watchers this session launched: the `-s` argument of every
    `watch_slurm_array.sh` in a Bash command of the transcript, resolved; one that still holds a
    variable is skipped rather than guessed."""
    out = []
    try:
        fh = open(transcript_path, errors="ignore")
    except (OSError, TypeError):
        return out
    with fh:
        for line in fh:
            if "watch_slurm_array" not in line:
                continue
            try:
                content = ((json.loads(line) or {}).get("message") or {}).get("content") or []
            except Exception:
                continue
            for blk in content if isinstance(content, list) else []:
                if not (isinstance(blk, dict) and blk.get("type") == "tool_use" and blk.get("name") == "Bash"):
                    continue
                cmd = (blk.get("input") or {}).get("command") or ""
                for m in _WATCHER.finditer(cmd):
                    a = _STATE_ARG.search(m.group(1))
                    if not a:
                        continue
                    path = _expand(a.group(1).strip("'\""), cmd)
                    if "$" in path:
                        continue
                    p = Path(path) if os.path.isabs(path) else ROOT / path
                    if p not in out:
                        out.append(p)
    return out


def watcher_verdict(state_path: Path):
    """Why a watcher's state file says it is dead, or None. The full test is check_watcher_state.py."""
    import time
    from tools.check_watcher_state import STALE_INTERVALS, TERMINAL
    try:
        st = json.loads(state_path.read_text())
        status, epoch = str(st["status"]), float(st["epoch"])
        interval = float(st.get("interval_s", 300))
        done, bad, total = int(st["complete"]), int(st["failed"]), int(st["total"])
    except Exception:
        return None                       # unreadable: the full checker reports it, not this hook
    if status == "DIED":
        return "the watcher reported its own death (DIED); the array's state is unknown"
    if status in TERMINAL:
        if done + bad != total:
            return (f"a terminal state ({status}) whose counts do not add up: complete+failed = "
                    f"{done + bad} of {total}")
        return None
    age = time.time() - epoch
    if age > STALE_INTERVALS * interval:
        return (f"STALE: status {status} but the heartbeat is {age / 60:.0f} min old (poll interval "
                f"{interval / 60:.1f} min); the watcher died without saying so")
    return None


def check_watchers(transcript_path: str, session: str) -> list:
    """A watcher this session launched that is now dead, reported once per state file per session."""
    if not transcript_path:
        return []
    marks = ROOT / "tmp" / ".harness_governs" / (str(session or "nosession").replace("/", "_")[:64] + ".watchers")
    try:
        seen = set(marks.read_text().split("\n"))
    except OSError:
        seen = set()
    problems = []
    for p in watcher_states(transcript_path):
        if str(p) in seen or not p.is_file():
            continue
        why = watcher_verdict(p)
        if not why:
            continue
        try:
            rel = p.relative_to(ROOT)
        except ValueError:
            rel = p
        problems.append(f"watcher {rel}: {why}. Query the array (python tools/check_watcher_state.py {rel} "
                        f"runs the full test, accounting included) and re-launch the watcher if the array "
                        f"is still running (arm-hpc-monitoring)")
        try:
            marks.parent.mkdir(parents=True, exist_ok=True)
            with open(marks, "a") as fh:
                fh.write(str(p) + "\n")
        except OSError:
            pass
    return problems


def main() -> int:
    if not _reexec_if_old():
        return 0
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    if payload.get("stop_hook_active"):
        return 0
    problems = []
    try:                                       # its own guard: a failure here must not silence the others
        problems += check_self_eval_report(payload.get("transcript_path") or "")
    except Exception:
        pass
    try:                                       # likewise: a watcher check that fails is silent, never a trap
        problems += check_watchers(payload.get("transcript_path") or "", payload.get("session_id"))
    except Exception:
        pass
    drive = []
    try:
        tp = payload.get("transcript_path") or ""
        since = session_start(tp)
        cases, stems, turn = session_writes(tp)
        if cases:
            problems += (check_runs_and_tables(cases) + check_state(cases, since)
                         + check_figures(cases, since, stems))
            try:                               # its own guard, like the two above
                drive = check_drive(turn)
            except Exception:
                drive = []
    except Exception:
        pass
    if not problems and not drive:
        return 0
    parts = []
    if problems:
        parts.append("The case records, or a watcher this session launched, are behind the work this "
                     "session did. Bring them up to date before ending the turn:\n- " + "\n- ".join(problems))
    if drive:
        parts.append("The calibration loop of a case this session is driving has more to do before a "
                     "human gate:\n- " + "\n- ".join(drive))
    reason = "\n\n".join(parts) + "\n(Contract: .claude/hooks/check-records-on-stop.py)"
    json.dump({"decision": "block", "reason": reason}, sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
