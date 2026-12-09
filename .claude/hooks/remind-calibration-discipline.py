#!/usr/bin/env python3
"""PostToolUse hook: the offline calibration loop just moved, and the bookkeeping may not have.

visibility: public

Why this exists
---------------
`calibration-discipline` is a per-cycle checklist, i.e. a CONDITIONAL instruction whose condition
becomes true repeatedly during a session. That is the same shape `remind-arm-monitoring.py` and
`remind-setup-stage.py` exist for: the moment it becomes true goes unobserved.

THREE triggers, and the second is the one that matters
-----------------------------------------------------
A. **The state file was written** -> validate it immediately (`check_workflow_state_offline.py`).
   A corrupt state is worse than none: the resume brain is what a cold session trusts.

B. **Phase work landed and the state did NOT follow.** Keying only on (A) would make this hook blind
   to the exact failure it should catch -- an agent that forgets to update the state never triggers a
   hook that watches state writes. So (B) watches the WORK (a `phase{N}` log, a `phase_results/`
   artifact) and compares the newest artifact against the state's `updated_at`.

C. **A `phase_results/<stem>/` folder is written and its log does not exist** -> open the log now,
   as a living record. Pre-commit check 38 refuses a commit that stages files under such a folder
   without its record, which is late: the job IDs, the monitoring and the failures a log should carry
   are gone by commit time. Which folders are held, and what counts as the record, come from
   `tools/check_stem_pairing.py` (`classify`, `RECORD_DIRS`), loaded by path so the reminder and
   the check apply one rule. Once per stem, remembered under `tmp/.harness_governs/`. Independent of
   the offline state: a case with no campaign still pairs its folders. DEGRADES to silence when the
   checker cannot be loaded. Added by checker-wiring task T3.4
   (memory/dev_logs_adapterkit/20261027g_Commit_Time_Gates_For_Stem_Pairing_And_Retired_Doc_Claims.md).

Why `updated_at` and not the phase number
-----------------------------------------
Comparing the log's `phase{N}` to `current_phase` looks obvious and is wrong: a legitimate Phase-6 ->
Phase-0 redesign moves the phase BACKWARDS, so "log says 6, state says design" is a normal, correct
state. Measured on EcoSIM_BioCON R3, which is exactly that case. Timestamps do not have that
ambiguity: an artifact dated after the last state write means work landed and the state did not
follow, whatever direction the loop moved.

NOISE IS THE FAILURE MODE. Calibration is the main working loop, unlike setup, so this fires only
when something is actually WRONG -- never "here is your checklist". Silent when the discipline was
followed, silent when there is no offline campaign at all.

Never blocks. Never raises.

Author: Jing Tao with Claude
"""
import json
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
STAMP = os.path.join(REPO, ".claude", ".last_calibration_reminder")

STATE_RE = re.compile(r"use_cases/[^/]+/memory/workflow_state_offline_r\d+\.json$", re.I)
WORK_RE = re.compile(
    r"use_cases/[^/]+/memory/logs/.*phase\d.*\.md$"       # a phase log
    r"|use_cases/[^/]+/memory/phase_results/",             # a phase_results artifact
    re.I)
STEM_DATE_RE = re.compile(r"(20\d{6})")
WRITE_TOOLS = {"Write", "Edit", "NotebookEdit"}


def _written_path(payload):
    if payload.get("tool_name") not in WRITE_TOOLS:
        return ""
    ti = payload.get("tool_input") or {}
    p = ti.get("file_path") or ti.get("notebook_path") or ""
    return p.replace(os.sep, "/")


def _case_root(path):
    m = re.search(r"(use_cases/[^/]+)/memory/", path)
    return os.path.join(REPO, m.group(1)) if m else ""


def _newest_state(case_root):
    d = os.path.join(case_root, "memory")
    if not os.path.isdir(d):
        return "", {}
    files = sorted(f for f in os.listdir(d)
                   if re.match(r"workflow_state_offline_r\d+\.json$", f))
    if not files:
        return "", {}
    full = os.path.join(d, files[-1])
    try:
        with open(full) as fh:
            return full, json.load(fh)
    except (OSError, ValueError):
        return full, {}


def _newest_work_date(case_root):
    """Newest YYYYMMDD stem across phase logs and phase_results dirs."""
    best = ""
    for sub, is_dir in (("memory/logs", False), ("memory/phase_results", True)):
        d = os.path.join(case_root, sub)
        if not os.path.isdir(d):
            continue
        for name in os.listdir(d):
            if not is_dir and not re.search(r"phase\d", name, re.I):
                continue
            m = STEM_DATE_RE.match(name)
            if m and m.group(1) > best:
                best = m.group(1)
    return best


def _emit(msg):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PostToolUse", "additionalContext": msg}}))


FOLDER_RE = re.compile(r"(use_cases/[^/]+)/memory/phase_results/([^/]+)/")
REMINDED = os.path.join(REPO, "tmp", ".harness_governs", "stem_log_reminders.txt")


def _stem_rule():
    """`classify` and `RECORD_DIRS` from tools/check_stem_pairing.py, or None when it cannot load."""
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "_stem_pairing", os.path.join(REPO, "tools", "check_stem_pairing.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.classify, mod.RECORD_DIRS
    except Exception:
        return None


def _trigger_c(path, case_root):
    """C: a write under a held phase_results/<stem>/ folder whose record does not exist yet."""
    m = FOLDER_RE.search(path)
    if not m:
        return ""
    rule = _stem_rule()
    if rule is None:
        return ""
    classify, record_dirs = rule
    stem = m.group(2)
    if classify(stem) not in ("phase", "new"):
        return ""
    if any(os.path.isfile(os.path.join(case_root, "memory", d, stem + ".md")) for d in record_dirs):
        return ""
    key = "%s/%s" % (os.path.basename(case_root), stem)
    try:
        with open(REMINDED) as fh:
            if key in {l.strip() for l in fh}:
                return ""
    except OSError:
        pass
    try:
        os.makedirs(os.path.dirname(REMINDED), exist_ok=True)
        with open(REMINDED, "a") as fh:
            fh.write(key + "\n")
    except OSError:
        pass
    log = "%s/memory/logs/%s.md" % (m.group(1), stem)
    return ("A PHASE_RESULTS FOLDER WITH NO LOG — `calibration-log`: open %s NOW, as a living record "
            "(the submission, job IDs, monitoring, failures and restarts, early plots), not at the end "
            "of the phase. Pre-commit check 38 (tools/check_stem_pairing.py --staged) refuses a commit "
            "that stages files under this folder without that log, or memory/model_evolution/%s.md "
            "for a model-evolution stem. Mint both from ONE string S: "
            "PhaseLogger.topic_artifact_dir(phase, S) and log_*(title=S)." % (log, stem))


def _trigger_b(path, case_root):
    """B: phase work landed after the state's last update. "" when silent."""
    if not WORK_RE.search(path):
        return ""
    state_file, state = _newest_state(case_root)
    if not state_file:
        return ""                             # no offline campaign here -> not our business
    updated = (state.get("updated_at") or "").replace("-", "")[:8]
    work = _newest_work_date(case_root)
    if not work or not updated or work <= updated:
        return ""                             # state kept up, or undatable -> silent
    case = os.path.basename(case_root)
    if not _fresh("stale:%s:%s>%s" % (case, work, updated)):
        return ""
    return ("PHASE WORK LANDED, STATE NOT UPDATED — `calibration-discipline` item 5.\n"
            "  newest phase artifact: %s   state `updated_at`: %s (%s)\n"
            "The offline state is the resume brain: a cold session reads it to learn where the "
            "loop is, so work it does not record is work the next session cannot see.\n"
            "Write the phase transition into %s, then validate:\n"
            "  python3 tools/check_workflow_state_offline.py"
            % (work, state.get("updated_at"), os.path.basename(state_file),
               os.path.relpath(state_file, REPO)))


def _fresh(key):
    """True the first time this exact condition is seen; suppresses repeats."""
    try:
        with open(STAMP) as fh:
            if fh.read().strip() == key:
                return False
    except OSError:
        pass
    try:
        with open(STAMP, "w") as fh:
            fh.write(key)
    except OSError:
        pass
    return True


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    try:
        resp = payload.get("tool_response") or {}
        if isinstance(resp, dict) and resp.get("success") is False:
            sys.exit(0)
        path = _written_path(payload)
        if not path:
            sys.exit(0)
        case_root = _case_root(path)
        if not case_root or not os.path.isdir(case_root):
            sys.exit(0)

        # --- A. the state was just written -> validate it
        if STATE_RE.search(path):
            import subprocess
            full = os.path.join(REPO, path) if not os.path.isabs(path) else path
            # PIPE + universal_newlines, not capture_output + text (3.7+): the system python3 is 3.6.
            r = subprocess.run(
                [sys.executable, os.path.join(REPO, "tools", "check_workflow_state_offline.py"),
                 "--file", full, "--quiet"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True,
                timeout=30, cwd=REPO)
            # A CRASHED validator is not a failing check. Without this, a missing import or a
            # wrong cwd makes the hook announce "STATE INVALID" over a traceback -- crying wolf
            # about the user's data because our own tool broke. Measured 2026-08-19: a synthetic
            # clone lacking the validator's imports produced exactly that.
            crashed = "Traceback (most recent call last)" in (r.stderr or "")
            if r.returncode != 0 and not crashed and _fresh("stateinvalid:" + os.path.basename(full)):
                _emit("OFFLINE STATE INVALID — the resume brain is what a cold session trusts, so a "
                      "corrupt state is worse than none.\n"
                      + (r.stdout or r.stderr or "").strip()[:600] + "\n"
                      "Fix before the next phase: python3 tools/check_workflow_state_offline.py")
            sys.exit(0)

        # --- C. a held phase_results folder with no log, and B. did the state follow? Both can
        # apply to one write, so their messages are joined into one reply.
        msgs = [m for m in (_trigger_c(path, case_root), _trigger_b(path, case_root)) if m]
        if msgs:
            _emit("\n\n".join(msgs))
    except Exception:
        pass                                  # a hook must never break a session
    sys.exit(0)


if __name__ == "__main__":
    main()
