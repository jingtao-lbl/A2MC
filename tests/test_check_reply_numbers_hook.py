""".claude/hooks/check-reply-numbers.py: a number or clock time in a turn's final reply that nothing the turn read holds is named.

visibility: public

Each test runs the REAL hook as a subprocess under the system python3 with PATH=/usr/bin:/bin, as the
harness does, against a synthetic Claude Code transcript under pytest's tmp_path, with
CLAUDE_PROJECT_DIR pointed there so the ledger is written in the sandbox. The firing cases fail if the
check is dropped; the quiet cases (a number the turn read, one the user gave, a time a task notification
carried, a rounded reading, paths, versions, dates, code spans) fail if it fires on everything. Three
cases come from the ELM-FATES-ECA_Kougarok session's self-reviews: "about 45 minutes ago" with no 45 read
(flagged), "a 10-year boundary" with no 10 read (flagged), and "25 minutes" read off a "0:25" elapsed
column (not flagged: a misread a substring test cannot see). Dev log
memory/dev_logs/20261211a_A_Final_Reply_Check_For_Numbers_No_Reading_Holds.md.

Author: Jing Tao with Claude on Perlmutter.
"""
import json
import os
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HOOK = REPO / ".claude" / "hooks" / "check-reply-numbers.py"


def _user(pid, content, ts="2026-12-11T10:00:00.000Z", meta=None):
    rec = {"type": "user", "promptId": pid, "timestamp": ts, "message": {"role": "user", "content": content}}
    if meta:
        rec["isMeta"] = True
    return rec


def _tool_use(cmd, uid="t1"):
    return {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": uid, "name": "Bash", "input": {"command": cmd}}]}}


def _result(pid, out, uid="t1"):
    return _user(pid, [{"type": "tool_result", "tool_use_id": uid, "content": out}])


def _reply(text):
    return {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": text}]}}


def _write(tmp_path, records, name="t.jsonl"):
    p = tmp_path / name
    p.write_text("\n".join(json.dumps(r) for r in records) + "\n")
    return p


def run(tmp_path, records, mode=None, extra=None):
    t = _write(tmp_path, records)
    payload = {"transcript_path": str(t), "session_id": "s1", "stop_hook_active": False}
    payload.update(extra or {})
    env = {"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(tmp_path)}
    if mode:
        env["A2MC_REPLY_NUMBER_CHECK"] = mode
    p = subprocess.run(["python3", str(HOOK)], input=json.dumps(payload), stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, universal_newlines=True, env=env, timeout=60)
    assert p.returncode == 0, p.stderr
    return p.stdout.strip()


def turn(reply, out="no numbers here", opener="status?", pid="p2", before=()):
    """A previous turn (pid p1) whose sources are `before`, then this turn: opener, one tool call, its output, the reply."""
    recs = [_user("p1", "earlier"), _tool_use("echo earlier", "t0"), _result("p1", "\n".join(before) or "nothing", "t0"),
            _reply("earlier reply")]
    recs += [_user(pid, opener), _tool_use("check"), _result(pid, out), _reply(reply)]
    return recs


# ---- fires -------------------------------------------------------------------------------------------

def test_flags_a_projected_time_no_reading_holds(tmp_path):
    out = run(tmp_path, turn("At its recent pace it would finish closer to 05:45.",
                             out="dbV1 year 150 ends ~2026-12-11 03:56 at 14.1 yr/h"))
    msg = json.loads(out)["systemMessage"]
    assert "'05:45'" in msg and "03:56" not in msg.split("'05:45'")[0]


def test_flags_a_decimal_pace_no_reading_holds(tmp_path):
    out = run(tmp_path, turn("They now run at about 17.4 model years per hour.", out="rate 12.5 and 13.1"))
    assert "'17.4'" in json.loads(out)["systemMessage"]


def test_flags_minutes_no_reading_holds_eca_case(tmp_path):
    out = run(tmp_path, turn("The monitor was armed about 45 minutes ago and has run past its limit.",
                             out="Monitor started (task b1), expires in 30m"))
    assert "'45'" in json.loads(out)["systemMessage"]


def test_flags_a_restart_interval_not_read_eca_case(tmp_path):
    out = run(tmp_path, turn("Year 130 is a 10-year boundary, where the spin-up writes its restart.",
                             out="dbV1 ADSP year 130"))
    assert "'10'" in json.loads(out)["systemMessage"]


def test_block_mode_stops_once(tmp_path):
    recs = turn("It should finish around 19:15.", out="year 200 at 11:02")
    out = run(tmp_path, recs, mode="block")
    assert json.loads(out)["decision"] == "block" and "19:15" in json.loads(out)["reason"]
    assert run(tmp_path, recs, mode="block", extra={"stop_hook_active": True}) == ""


def test_ledger_records_new_and_restated(tmp_path):
    run(tmp_path, turn("It ends at 19:15, and the earlier table said 33.1.", before=["pace 33.1"]))
    led = tmp_path / "tmp" / ".harness_governs" / "reply_numbers_s1.jsonl"
    row = json.loads(led.read_text().splitlines()[-1])
    assert row["new"] == ["19:15"] and row["restated"] == ["33.1"]


# ---- quiet -------------------------------------------------------------------------------------------

def test_quiet_when_the_turn_read_every_number(tmp_path):
    assert run(tmp_path, turn("dbV2 is at model year 215, ending around 15:56 at 15.9 per hour.",
                              out="dbV2_RGSP year 215 [+8 yr; ends ~2026-12-11 15:56 at 15.9 yr/h]")) == ""


def test_quiet_for_a_number_and_time_the_opening_notification_carried(tmp_path):
    note = "<task-notification><event>2026-12-11 05:04:34 MILESTONE dbV3_ADSP reached year 200</event></task-notification>"
    assert run(tmp_path, turn("dbV3 reached year 200 at 05:04.", opener=note)) == ""


def test_quiet_for_the_users_own_number(tmp_path):
    assert run(tmp_path, turn("Yes, I will use 48 bins as you asked.", opener="use 48 bins please")) == ""


def test_quiet_for_rounded_readings(tmp_path):
    assert run(tmp_path, turn("About 10 years an hour, ending near 04:00.",
                              out="10.45 yr/h, ends ~2026-12-11 03:58")) == ""


def test_quiet_for_paths_versions_dates_hashes_and_code(tmp_path):
    reply = ("Pushed as 4d9750640 at v2.708 on 2026-12-11; see logs/20261211b_Self_Review.md and dbV4, "
             "and `tail -F -n 5 watch.log` or ```\nsleep 600\n```.")
    assert run(tmp_path, turn(reply)) == ""


def test_quiet_for_a_misread_elapsed_column_eca_case(tmp_path):
    # documented limit: "0:25" holds the digits 25, so "25 minutes" passes the substring test
    assert run(tmp_path, turn("The two ADSPs started about 25 minutes ago.", out="62976574 RUNNING 0:25")) == ""


def test_quiet_for_a_stable_constant_an_earlier_turn_read(tmp_path):
    assert run(tmp_path, turn("dbV1 is at 216 of its 400 years.", out="dbV1_RGSP year 216",
                              before=["model_years_total 400"])) == ""


def test_quiet_when_off(tmp_path):
    assert run(tmp_path, turn("It ends at 19:15."), mode="off") == ""


def test_quiet_with_no_transcript_and_on_a_broken_payload(tmp_path):
    env = {"PATH": "/usr/bin:/bin", "CLAUDE_PROJECT_DIR": str(tmp_path)}
    for payload in ('{"session_id": "s1"}', "not json", json.dumps({"transcript_path": str(tmp_path / "none.jsonl")})):
        p = subprocess.run(["python3", str(HOOK)], input=payload, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, env=env, timeout=60)
        assert p.returncode == 0 and p.stdout.strip() == ""


def test_quiet_for_a_turn_that_ends_on_a_tool_call(tmp_path):
    recs = turn("placeholder")
    recs[-1] = _tool_use("still working", "t9")
    assert run(tmp_path, recs) == ""
