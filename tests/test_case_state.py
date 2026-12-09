"""Tests for tools/case_state.py, the case board: each check is shown to refuse what it exists to refuse.

visibility: public

Every test builds a scratch repository under pytest's basetemp (the repository's own tmp/, per
pytest.ini) with one case, `use_cases/Mod_Site`, and drives the tool through `main(argv, repo=...)`,
so nothing here reads or writes a real case. Design: memory/dev_logs_adapterkit/20261120h_Revised_Plan_For_The_Case_Board_After_Auditing_The_First.md

Author: Jing Tao with Claude on Perlmutter.
"""
import json
from pathlib import Path

import pytest

from tools import case_state as cs

CASE = "Mod_Site"
LOG = "use_cases/Mod_Site/memory/logs/20261120a_Session.md"


def make_repo(tmp_path, rounds=True):
    repo = tmp_path / "repo"
    cdir = repo / "use_cases" / CASE
    (cdir / "memory" / "logs").mkdir(parents=True)
    (cdir / "research_plan.md").write_text("# Research plan\n")
    (repo / "TODO.md").write_text("# TODO\n")
    (repo / LOG).write_text("# Session log\n\n## Summary\n\nWork.\n")
    if rounds:
        (cdir / "memory" / "workflow_state_offline_r01.json").write_text(json.dumps(
            {"open_threads": [{"id": "a", "next_action": "PI: read the plan"},
                              {"id": "b", "next_action": "run the diagnosis"}]}))
    return repo, cdir


def run(repo, *argv):
    return cs.main(list(argv), repo=repo)


def board(cdir):
    return json.loads((cdir / cs.BOARD_NAME).read_text())


def write_board(cdir, d, repo, rerender=True):
    (cdir / cs.BOARD_NAME).write_text(json.dumps(d, indent=2) + "\n")
    if rerender:
        (cdir / cs.VIEW_NAME).write_text(cs.render(d, cdir, repo))


def errors(cdir, repo):
    return cs.check(board(cdir), cdir, repo)


def transcript(tmp_path, records):
    p = tmp_path / "session-1.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in records) + "\n")
    return p


def typed(text, uuid="u1"):
    return {"type": "user", "uuid": uuid, "timestamp": "2026-11-20T18:00:00Z", "sessionId": "s1",
            "origin": {"kind": "human"}, "message": {"role": "user", "content": text}}


def confirm(repo, tmp_path, item, quote, extra=()):
    """Record a chat confirmation the supported way and return its --where pointer."""
    t = transcript(tmp_path, [typed("ok. " + quote + " Thanks.")] + list(extra))
    assert run(repo, "excerpt", "--case", CASE, "--item", item, "--quote", quote, "--transcript", str(t),
               "--user", "tester", "--append-to", LOG) == 0
    lines = (repo / LOG).read_text().splitlines()
    return "file:%s:%d" % (LOG, len(lines) - lines[::-1].index("> " + quote))


# ---------------------------------------------------------------------------------------- init
def test_init_writes_a_board_and_its_view_with_no_errors(tmp_path):
    repo, cdir = make_repo(tmp_path)
    assert run(repo, "init", "--case", CASE, "--model", "mod") == 0
    d = board(cdir)
    assert d["stage"] == "calibration" and d["tasks"] == []
    assert d["rounds"] == [{"round": 1, "state_file": "memory/workflow_state_offline_r01.json", "status": "active"}]
    assert (cdir / cs.VIEW_NAME).read_text() == cs.render(d, cdir, repo)
    assert errors(cdir, repo) == []


def test_a_case_in_setup_is_seeded_with_the_setup_tasks_and_blocked_gates(tmp_path):
    repo, cdir = make_repo(tmp_path, rounds=False)
    run(repo, "init", "--case", CASE, "--model", "mod")
    d = board(cdir)
    assert d["stage"] == "setup"
    assert [t["id"] for t in d["tasks"]] == ["T%d" % i for i in range(1, 9)]
    assert {g["id"]: g["blockedBy"] for g in d["gates"]} == {"G1": ["T4"], "G2": ["T5"]}
    assert errors(cdir, repo) == []


def test_a_missing_research_plan_is_an_error_only_past_setup(tmp_path):
    """A new case has no plan until onboard-case Step 4 drafts it; past setup it must exist."""
    repo, cdir = make_repo(tmp_path, rounds=False)
    (cdir / "research_plan.md").unlink()
    run(repo, "init", "--case", CASE, "--model", "mod")
    assert errors(cdir, repo) == []
    run(repo, "stage", "--case", CASE, "calibration")
    assert any("plan.path" in e for e in errors(cdir, repo))


def test_a_new_rounds_state_becomes_the_active_round(tmp_path):
    repo, cdir = make_repo(tmp_path)
    run(repo, "init", "--case", CASE, "--model", "mod")
    (cdir / "memory" / "workflow_state_offline_r02.json").write_text(json.dumps({"open_threads": []}))
    run(repo, "rounds", "--case", CASE)
    assert {r["round"]: r["status"] for r in board(cdir)["rounds"]} == {1: "closed", 2: "active"}


def test_init_refuses_an_existing_board_and_a_template_folder(tmp_path):
    repo, cdir = make_repo(tmp_path)
    run(repo, "init", "--case", CASE, "--model", "mod")
    with pytest.raises(SystemExit, match="already has"):
        run(repo, "init", "--case", CASE, "--model", "mod")
    (repo / "use_cases" / "Mod_template").mkdir()
    with pytest.raises(SystemExit, match="template"):
        run(repo, "init", "--case", "Mod_template", "--model", "mod")


# ---------------------------------------------------------------------------------------- check errors
def test_an_invented_status_is_an_error(tmp_path):
    repo, cdir = make_repo(tmp_path)
    run(repo, "init", "--case", CASE, "--model", "mod")
    run(repo, "add", "--case", CASE, "--subject", "x")
    d = board(cdir)
    d["tasks"][0]["status"] = "done"
    write_board(cdir, d, repo)
    assert any("status 'done'" in e for e in errors(cdir, repo))


def test_a_dependency_cycle_and_an_unknown_blocker_are_errors(tmp_path):
    repo, cdir = make_repo(tmp_path)
    run(repo, "init", "--case", CASE, "--model", "mod")
    run(repo, "add", "--case", CASE, "--subject", "x")
    run(repo, "add", "--case", CASE, "--subject", "y", "--blocked-by", "T1")
    d = board(cdir)
    d["tasks"][0]["blockedBy"] = ["T2"]
    d["tasks"][1]["blockedBy"] = ["T1", "T9"]
    write_board(cdir, d, repo)
    e = errors(cdir, repo)
    assert any("dependency cycle" in x for x in e)
    assert any("'T9'" in x for x in e)


def test_a_hand_edited_view_is_an_error_and_todo_check_says_stale(tmp_path):
    repo, cdir = make_repo(tmp_path)
    run(repo, "init", "--case", CASE, "--model", "mod")
    (cdir / cs.VIEW_NAME).write_text((cdir / cs.VIEW_NAME).read_text() + "- [ ] my own line\n")
    assert any("differs from a fresh render" in e for e in errors(cdir, repo))
    assert run(repo, "todo", "--case", CASE, "--check") == 1
    run(repo, "todo", "--case", CASE)
    assert run(repo, "todo", "--case", CASE, "--check") == 0


def test_the_view_does_not_read_the_round_state(tmp_path):
    """The first plan's defect: a view that included the round's threads went stale on every
    thread change. Changing the round state must leave the view current."""
    repo, cdir = make_repo(tmp_path)
    run(repo, "init", "--case", CASE, "--model", "mod")
    (cdir / "memory" / "workflow_state_offline_r01.json").write_text(json.dumps(
        {"open_threads": [{"id": "new", "next_action": "something else entirely"}]}))
    assert errors(cdir, repo) == []


# ---------------------------------------------------------------------------------------- closing
def test_an_agent_task_closes_only_with_evidence_that_resolves(tmp_path):
    repo, cdir = make_repo(tmp_path)
    run(repo, "init", "--case", CASE, "--model", "mod")
    run(repo, "add", "--case", CASE, "--subject", "write the plan")
    with pytest.raises(SystemExit, match="EVIDENCE"):
        run(repo, "set", "--case", CASE, "T1", "completed")
    with pytest.raises(SystemExit, match="does not exist"):
        run(repo, "set", "--case", CASE, "T1", "completed", "--evidence", "file:no/such/file.md")
    assert run(repo, "set", "--case", CASE, "T1", "completed",
               "--evidence", "file:use_cases/Mod_Site/research_plan.md:1") == 0
    assert errors(cdir, repo) == []
    d = board(cdir)
    del d["tasks"][0]["evidence"]
    write_board(cdir, d, repo)
    assert any("completed with no evidence" in e for e in errors(cdir, repo))


def test_a_persons_task_closes_only_with_their_recorded_words(tmp_path):
    repo, cdir = make_repo(tmp_path)
    run(repo, "init", "--case", CASE, "--model", "mod")
    run(repo, "add", "--case", CASE, "--subject", "review the run skill", "--owner", "PI")
    with pytest.raises(SystemExit, match="cannot close"):
        run(repo, "set", "--case", CASE, "T1", "completed")
    with pytest.raises(SystemExit, match="does not contain the quoted words"):
        run(repo, "set", "--case", CASE, "T1", "completed", "--confirmed-by", "PI",
            "--where", "file:%s:1" % LOG, "--quote", "the run skill is fine")
    where = confirm(repo, tmp_path, "T1", "the run skill is fine")
    assert run(repo, "set", "--case", CASE, "T1", "completed", "--confirmed-by", "PI",
               "--where", where, "--quote", "the run skill is fine") == 0
    assert errors(cdir, repo) == []
    d = board(cdir)
    del d["tasks"][0]["confirmation"]
    write_board(cdir, d, repo)
    assert any("has no confirmation record" in e for e in errors(cdir, repo))


def test_the_agent_cannot_confirm_a_persons_item(tmp_path):
    repo, cdir = make_repo(tmp_path)
    run(repo, "init", "--case", CASE, "--model", "mod")
    run(repo, "add", "--case", CASE, "--subject", "review", "--owner", "PI")
    where = confirm(repo, tmp_path, "T1", "looks right")
    with pytest.raises(SystemExit, match="confirmed by the agent"):
        run(repo, "set", "--case", CASE, "T1", "completed", "--confirmed-by", "agent",
            "--where", where, "--quote", "looks right")


def test_a_confirmation_record_cannot_close_an_item_it_does_not_name(tmp_path):
    repo, cdir = make_repo(tmp_path)
    run(repo, "init", "--case", CASE, "--model", "mod")
    run(repo, "add", "--case", CASE, "--subject", "one", "--owner", "PI")
    run(repo, "add", "--case", CASE, "--subject", "two", "--owner", "PI")
    where = confirm(repo, tmp_path, "T1", "yes to the first")
    with pytest.raises(SystemExit, match="names T1, not T2"):
        run(repo, "set", "--case", CASE, "T2", "completed", "--confirmed-by", "PI",
            "--where", where, "--quote", "yes to the first")


def test_force_closes_and_the_board_says_so(tmp_path):
    repo, cdir = make_repo(tmp_path)
    run(repo, "init", "--case", CASE, "--model", "mod")
    run(repo, "add", "--case", CASE, "--subject", "review", "--owner", "PI")
    assert run(repo, "set", "--case", CASE, "T1", "completed", "--force") == 0
    assert any(cs.FORCED_CONFIRMATION in n for n in board(cdir)["tasks"][0]["notes"])
    assert errors(cdir, repo) == []


def test_a_gate_passes_only_with_its_blockers_finished_and_a_confirmation(tmp_path):
    repo, cdir = make_repo(tmp_path, rounds=False)
    run(repo, "init", "--case", CASE, "--model", "mod")
    where = confirm(repo, tmp_path, "G1", "do not wait for me")
    with pytest.raises(SystemExit, match="still waits on T4"):
        run(repo, "gate", "--case", CASE, "G1", "passed_by_delegation", "--confirmed-by", "PI",
            "--where", where, "--quote", "do not wait for me")
    d = board(cdir)
    d["gates"][0]["blockedBy"] = []
    write_board(cdir, d, repo)
    with pytest.raises(SystemExit, match="cannot pass"):
        run(repo, "gate", "--case", CASE, "G1", "passed_by_delegation")
    assert run(repo, "gate", "--case", CASE, "G1", "passed_by_delegation", "--confirmed-by", "PI",
               "--where", where, "--quote", "do not wait for me", "--on", "2026-11-19") == 0
    g = board(cdir)["gates"][0]
    assert g["status"] == "passed_by_delegation" and g["on"] == "2026-11-19"
    assert errors(cdir, repo) == []
    assert "the review is owed" in (cdir / cs.VIEW_NAME).read_text()


def test_closing_a_persons_decision_needs_an_outcome_and_their_words(tmp_path):
    repo, cdir = make_repo(tmp_path)
    run(repo, "init", "--case", CASE, "--model", "mod")
    run(repo, "decide", "--case", CASE, "open", "--subject", "scored window", "--owner", "PI")
    with pytest.raises(SystemExit, match="outcome"):
        run(repo, "decide", "--case", CASE, "close", "D1")
    with pytest.raises(SystemExit, match="cannot decide"):
        run(repo, "decide", "--case", CASE, "close", "D1", "--outcome", "30 years")
    where = confirm(repo, tmp_path, "D1", "use 30 years")
    assert run(repo, "decide", "--case", CASE, "close", "D1", "--outcome", "30 years",
               "--confirmed-by", "PI", "--where", where, "--quote", "use 30 years") == 0
    assert board(cdir)["decisions_closed"][0]["outcome"] == "30 years"
    assert errors(cdir, repo) == []


# ---------------------------------------------------------------------------------------- revise
def test_revise_rewrites_an_open_items_text_and_keeps_the_earlier_text_in_its_notes(tmp_path):
    """An open item's text is written once and then goes stale as the work moves on: before
    `revise`, the only route was `note`, whose text the view never shows, so the view kept the
    stale text. Fails on a tool without `revise`, and if the earlier text is lost."""
    repo, cdir = make_repo(tmp_path)
    run(repo, "init", "--case", CASE, "--model", "mod")
    run(repo, "decide", "--case", CASE, "open", "--subject", "exclude the buried columns", "--owner", "PI",
        "--detail", "177 columns are buried")
    assert run(repo, "revise", "--case", CASE, "D1", "--detail", "every burial starts on recycled forcing",
               "--refs", "file:%s:1" % LOG, "--note", "the burial analysis answered why") == 0
    x = board(cdir)["decisions_open"][0]
    assert x["detail"] == "every burial starts on recycled forcing" and x["refs"] == ["file:%s:1" % LOG]
    notes = " ".join(x["notes"])
    assert "revised detail, refs: the burial analysis answered why" in notes
    assert '"177 columns are buried"' in notes and "earlier refs: []" in notes
    view = (cdir / cs.VIEW_NAME).read_text()
    assert "every burial starts on recycled forcing" in view and "177 columns are buried" not in view
    assert errors(cdir, repo) == []


def test_revise_refuses_without_a_reason_a_change_or_a_resolving_ref_and_on_a_closed_item(tmp_path):
    repo, cdir = make_repo(tmp_path)
    run(repo, "init", "--case", CASE, "--model", "mod")
    run(repo, "add", "--case", CASE, "--subject", "probe the snow", "--detail", "read case 404")
    with pytest.raises(SystemExit, match="say why T1 is revised"):
        run(repo, "revise", "--case", CASE, "T1", "--detail", "read cases 404 and 478")
    with pytest.raises(SystemExit, match="nothing to revise"):
        run(repo, "revise", "--case", CASE, "T1", "--detail", "read case 404", "--note", "same text")
    with pytest.raises(SystemExit, match="does not exist"):
        run(repo, "revise", "--case", CASE, "T1", "--refs", "file:no/such/log.md", "--note", "a new log")
    run(repo, "set", "--case", CASE, "T1", "completed", "--evidence", "file:use_cases/Mod_Site/research_plan.md:1")
    with pytest.raises(SystemExit, match="only an open item is revised"):
        run(repo, "revise", "--case", CASE, "T1", "--detail", "rewritten history", "--note", "no")
    assert board(cdir)["tasks"][0]["detail"] == "read case 404"


# ---------------------------------------------------------------------------------------- excerpt
def test_excerpt_reads_only_what_the_person_typed(tmp_path):
    repo, cdir = make_repo(tmp_path)
    run(repo, "init", "--case", CASE, "--model", "mod")
    words = "I approve the plan"
    records = [
        {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": words}]}},
        {"type": "user", "toolUseResult": {}, "message": {"role": "user",
                                                          "content": [{"type": "tool_result", "content": words}]}},
        {"type": "user", "isMeta": True, "message": {"role": "user", "content": [{"type": "text", "text": words}]}},
        typed("<system-reminder>%s</system-reminder> hello" % words, uuid="u2"),
        # the harness writes these in the person's name: a compacted context's summary, quoting
        # them, and a command's echoed output
        {"type": "user", "isCompactSummary": True, "isVisibleInTranscriptOnly": True, "uuid": "u4",
         "message": {"role": "user", "content": "Summary: the user said %s" % words}},
        typed("<local-command-stdout>Goal set: %s</local-command-stdout>" % words, uuid="u5"),
    ]
    t = transcript(tmp_path, records)
    with pytest.raises(SystemExit, match="no message the person typed"):
        run(repo, "excerpt", "--case", CASE, "--item", "G1", "--quote", words, "--transcript", str(t))
    t = transcript(tmp_path, records + [typed("yes: " + words, uuid="u3")])
    assert run(repo, "excerpt", "--case", CASE, "--item", "G1", "--quote", words, "--transcript", str(t),
               "--user", "tester", "--append-to", LOG) == 0
    text = (repo / LOG).read_text()
    assert "## Confirmations" in text and "transcript:tester/s1#u3" in text
    assert "Checked against the transcript:** yes" in text and "> " + words in text


def queued(text, kind, mode="prompt", uuid="q1"):
    """A message delivered while the agent was working: Claude Code records it as an attachment."""
    return {"type": "attachment", "uuid": "r-" + uuid, "timestamp": "2026-12-01T10:00:00Z", "sessionId": "s1",
            "attachment": {"type": "queued_command", "prompt": text, "source_uuid": uuid, "commandMode": mode,
                           "origin": {"kind": kind}, "timestamp": "2026-12-01T09:59:59Z"}}


def test_excerpt_reads_a_message_the_person_sent_while_the_agent_worked(tmp_path):
    """Fails on a tool that reads only user records: a message sent mid-turn is an attachment. A peer
    session's message, a task notification and an automatic continuation are queued the same way and
    must still be refused."""
    repo, cdir = make_repo(tmp_path)
    run(repo, "init", "--case", CASE, "--model", "mod")
    words = "both of you should include the stem biomass"
    others = [queued("from a peer session: " + words, "peer", uuid="q2"),
              queued("<task-notification>%s</task-notification>" % words, "task-notification",
                     mode="task-notification", uuid="q3"),
              queued("continue: " + words, "auto-continuation", uuid="q4")]
    t = transcript(tmp_path, others)
    with pytest.raises(SystemExit, match="no message the person typed"):
        run(repo, "excerpt", "--case", CASE, "--item", "G1", "--quote", words, "--transcript", str(t))
    t = transcript(tmp_path, others + [queued("also, " + words + " for the next round", "human", uuid="q1")])
    assert run(repo, "excerpt", "--case", CASE, "--item", "G1", "--quote", words, "--transcript", str(t),
               "--user", "tester", "--append-to", LOG) == 0
    text = (repo / LOG).read_text()
    assert "transcript:tester/s1#q1" in text and "Message time:** 2026-12-01T09:59:59Z" in text


# ---------------------------------------------------------------------------------------- writes
def test_a_write_over_a_board_changed_since_it_was_read_is_refused(tmp_path):
    repo, cdir = make_repo(tmp_path)
    run(repo, "init", "--case", CASE, "--model", "mod")
    d, raw = cs.load(cdir)
    run(repo, "add", "--case", CASE, "--subject", "another session's item")
    d["tasks"].append({"id": "T1", "subject": "mine"})
    with pytest.raises(SystemExit, match="changed since this command read it"):
        cs.save(cdir, d, raw, "agent", repo)
    assert board(cdir)["tasks"][0]["subject"] == "another session's item"


# ---------------------------------------------------------------------------------------- warnings and routing
def test_an_open_model_item_needs_a_pointer_in_the_root_todo(tmp_path):
    repo, cdir = make_repo(tmp_path)
    run(repo, "init", "--case", CASE, "--model", "mod")
    run(repo, "add", "--case", CASE, "--subject", "confirm the questionnaire", "--owner", "PI", "--scope", "model")
    w = cs.warnings(board(cdir), cdir, repo)
    assert any("has no open bullet tagged (MODEL: mod)" in x for x in w)
    (repo / "TODO.md").write_text("# TODO\n- [ ] **(MODEL: mod)** open items on use_cases/Mod_Site/TODO.md\n")
    w = cs.warnings(board(cdir), cdir, repo)
    assert not any("MODEL: mod" in x for x in w)


@pytest.mark.parametrize("text,expected", [
    ("PI: read the research plan", True),
    ("For the PI and the developers: whether the pair holds", True),
    ("Ask: the source of the targets", True),
    ("developers: say which output", True),
    ("Stage the graph gap and promote it at cycle end", False),
    ("PIck the next base", False),
    ("Run the diagnosis; the PI reads it later", False),
])
def test_addressed_to_a_person(text, expected):
    assert cs.addressed_to_a_person(text, ["PI", "developers", "agent"]) is expected
