#!/usr/bin/env python3
"""PreToolUse(Bash) hook -- no ensemble design for a case until it has its model setup report.

visibility: public

WHY. Every case writes a model setup report at setup, from `templates/reports/model_setup_report_template.md`:
what the model is given and how it is run, read back from the case's own input files, with a literature
review (PI, 2026-12-01, a mandatory step). The first case it was asked of reached its first ensemble
design with that information spread over five logs and a report, and its spin-up and time step written
down nowhere (the dev log `memory/dev_logs_adapterkit/20261201b_A_Model_Setup_Report_Is_Required_Before_Ensemble_Design.md`).

WHAT IT GATES. A command that moves a case into ensemble design:
  * `phases/phase0_design/create_parameter_sample.py` and `generate_parameter_files.py` (the CIME path),
  * `scripts/create_adapter_parameter_sample.py` and `scripts/materialize_adapter_ensemble.py` (adapters),
  * `tools/case_state.py stage ... calibration` (the case board leaving setup).
The case is the `use_cases/<Model>_<Case>/` the command names (the sourced site config, or `--case`).
Only a command that RUNS one of these with python counts; one that merely names it (echo, git grep)
passes, as does `--help`.

WHAT IT REQUIRES. `tools/check_setup_report.py` passes for that case: a report in
`use_cases/<Model>_<Case>/reports/<YYYYMMDDx>_Model_Setup_<Topic>/` with every section of the template,
a row in its "Setup by round" section for the round being designed, and a setup unchanged since the
fingerprint beside it, read through the config the command sources when it names one (the setup is
frozen within a round and changed only at a round boundary: the dev log
`memory/dev_logs_adapterkit/20261201d_A_Setup_Report_Follows_Its_Setup_Across_Rounds.md`).

OVERRIDE. `A2MC_SETUP_REPORT_OVERRIDE="<why>"` on the command (at least 10 characters); the reason lands in
the transcript, which is the record. For a genuine exception, not to skip the report.

DEGRADES. A command naming no case folder passes, since the case cannot be known; a missing checker
module passes. The hook never raises.

Schema: denies via {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision":
"deny", "permissionDecisionReason": ...}}.

Author: Jing Tao with Claude Code
"""
import json
import os
import re
import sys

ROOT = os.environ.get("CLAUDE_PROJECT_DIR") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# Only a RUN of the script counts: python (any version or path) and its options, then the script. A
# command that merely names one (echo, git grep, cat) is not a step into ensemble design.
RUN = r"\bpython[0-9.]*\s+(?:-\S+\s+)*\S*"
DESIGN = re.compile(RUN + r"(?:phases/phase0_design/(?:create_parameter_sample|generate_parameter_files)"
                    r"|scripts/(?:create_adapter_parameter_sample|materialize_adapter_ensemble))\.py\b")
STAGE = re.compile(RUN + r"tools/case_state\.py\s+stage\b[^;&|\n]*\bcalibration\b")
OVERRIDE = re.compile(r"""\bA2MC_SETUP_REPORT_OVERRIDE=(?:"([^"]*)"|'([^']*)'|(\S+))""")
CASE_PATH = re.compile(r"use_cases/([A-Za-z0-9][A-Za-z0-9_.\-]*)")
CASE_OPT = re.compile(r"--case(?:-dir)?[=\s]+[\"']?([^\s\"';&|]+)")
SOURCED = re.compile(r"(?:^|[;&|(\s])(?:source|\.)\s+[\"']?((?:\S*/)?use_cases/[^\s\"';&|]+\.sh)")


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))


def case_of(cmd):
    """The case folder name the command names: a --case value first, else a use_cases/ path."""
    m = CASE_OPT.search(cmd)
    if m:
        name = os.path.basename(os.path.normpath(m.group(1)))
        if os.path.isdir(os.path.join(ROOT, "use_cases", name)):
            return name
    for name in CASE_PATH.findall(cmd):
        if name != "TEMPLATE" and not name.endswith("_template") \
                and os.path.isdir(os.path.join(ROOT, "use_cases", name)):
            return name
    return None


def main():
    payload = json.load(sys.stdin)
    if payload.get("tool_name") != "Bash":
        return
    cmd = (payload.get("tool_input") or {}).get("command") or ""
    if not (DESIGN.search(cmd) or STAGE.search(cmd)) or re.search(r"(?:^|\s)(?:-h|--help)(?:\s|$)", cmd):
        return
    m = OVERRIDE.search(cmd)
    if m and len((m.group(1) or m.group(2) or m.group(3) or "").strip()) >= 10:
        return
    case = case_of(cmd)
    if not case:
        return
    try:
        # The CODE comes from this hook's own checkout; the project dir is only the DATA it reads.
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__)))), "tools"))
        from check_setup_report import check_case
    except Exception:
        return
    src = SOURCED.search(cmd)
    config = None
    if src and "/use_cases/%s/" % case in "/" + src.group(1):
        config = src.group(1) if os.path.isabs(src.group(1)) else os.path.join(ROOT, src.group(1))
    ok, _report, msg = check_case(os.path.join(ROOT, "use_cases", case), ROOT, config=config)
    if ok:
        return
    deny("Ensemble design held for %s: %s.\n"
         "The case's model setup report must exist (templates/reports/model_setup_report_template.md, under "
         "`write-report`, literature review under `literature-review`, in "
         "use_cases/%s/reports/<YYYYMMDDx>_Model_Setup_<Topic>/; setup-discipline, onboard-case Step 6), and at "
         "a round boundary it is updated in place, given the new round's row in its \"Setup by round\" section, "
         "and its fingerprint recorded again (round-housekeeping). "
         "Check it with: python3 tools/check_setup_report.py --case use_cases/%s\n"
         "For a genuine exception, declare it on the command: A2MC_SETUP_REPORT_OVERRIDE=\"<why>\"."
         % (case, msg, case, case))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
