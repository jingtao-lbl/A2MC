"""The compaction tier of check_skill_claims: a claim whose last invocation predates the
session's newest `compact_boundary` is an ERROR, not a pass.

WHY THIS TEST EXISTS. The checker's scope was "invoked anywhere in the current session", justified
as "a skill invoked on its first day is still loaded and governing on its third". A compaction
falsifies exactly that: it discards the skill's TEXT from context while leaving the invocation in
the transcript, so the claim outlives the instructions it names. Measured on the session that
prompted the change: seven compaction boundaries, and only 6 of 23 distinct skills invoked after
the last one.

The tests monkeypatch `invoked_skills` rather than fabricating a transcript, so they exercise the
TIER LOGIC and stay valid when the transcript format changes.
"""
import subprocess, sys, pathlib
import pytest

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
import tools.check_skill_claims as C


def _rel(p):
    """The key the checker uses: path relative to the repo, or the bare name if outside it.

    pytest's tmp_path lands INSIDE the repo here (TMPDIR points at ./tmp), so a fixture that
    guessed `p.name` would silently exercise the edit branch instead of the add branch.
    """
    try:
        return str(p.relative_to(C.REPO))
    except ValueError:
        return p.name


def _log(tmp_path, skills):
    p = tmp_path / "20260906z_phase3_diagnosis_r01_c01_iter01_probe.md"
    p.write_text(
        "# Probe\n\n**Site:** X\n**Phase:** 3 - Diagnosis\n\n"
        "## Skills and memory invoked\n\n"
        "- **Skills:** " + ", ".join(f"`{s}`" for s in skills) + "\n")
    return p


@pytest.fixture
def patched(monkeypatch):
    """invoked -> {skill: day}, positions -> {skill: transcript line}, boundary at line 100."""
    def make(positions, boundary):
        # `main` judges each log against its own AUTHORING transcript, so the stub answers per
        # log name: one transcript's invocations, positions and boundary for every name asked.
        stub = pathlib.Path("stub.jsonl")
        monkeypatch.setattr(C, "invoked_skills_by_log", lambda names: (
            {n: ({s: "20260906" for s in positions}, positions, boundary, stub, "stub") for n in names}, 1))
        monkeypatch.setattr(C, "known_skills", lambda: {"phase3-diagnosis", "calibration-log"})
        monkeypatch.setattr(C, "known_memories", lambda: set())
    return make


def test_fresh_claim_passes(tmp_path, patched):
    """Invoked AFTER the boundary -> clean."""
    patched({"phase3-diagnosis": 150, "calibration-log": 160}, boundary=100)
    assert C.main([str(_log(tmp_path, ["phase3-diagnosis", "calibration-log"]))]) == 0


def test_stale_claim_errors(tmp_path, patched):
    """Invoked only BEFORE the boundary -> ERROR. This is the whole point of the tier."""
    patched({"phase3-diagnosis": 40, "calibration-log": 50}, boundary=100)
    assert C.main([str(_log(tmp_path, ["phase3-diagnosis", "calibration-log"]))]) == 2


def test_one_stale_among_fresh_still_errors(tmp_path, patched):
    patched({"phase3-diagnosis": 150, "calibration-log": 50}, boundary=100)
    assert C.main([str(_log(tmp_path, ["phase3-diagnosis", "calibration-log"]))]) == 2


def test_never_invoked_still_errors(tmp_path, patched):
    """The pre-existing tier is unchanged."""
    patched({"calibration-log": 150}, boundary=100)
    assert C.main([str(_log(tmp_path, ["phase3-diagnosis", "calibration-log"]))]) == 2


def test_no_compaction_in_session_leaves_tier_inert(tmp_path, patched):
    """boundary = -1 (no compaction yet) must not turn every claim stale."""
    patched({"phase3-diagnosis": 40, "calibration-log": 50}, boundary=-1)
    assert C.main([str(_log(tmp_path, ["phase3-diagnosis", "calibration-log"]))]) == 0


# --------------------------------------------------------------------------------------------
# The EDIT tier: a log being corrected is answerable only for the claims the edit ADDS.
# --------------------------------------------------------------------------------------------

def test_an_EDIT_is_judged_on_what_it_adds_not_on_the_whole_section(tmp_path, patched, monkeypatch):
    """A supersede banner must not be blocked by the original session's claims.

    An edit to an existing log is made in a LATER session -- a dated correction, a banner, a
    corrected number -- and its capability section records what the ORIGINAL session did. This
    checker can only see the CURRENT session, so validating the whole section against it reports
    every pre-existing claim as never invoked. Measured 2026-09-22: a commit adding correction
    banners to five logs was refused over a `plotting` claim written days earlier.
    """
    patched({"calibration-log": 150}, boundary=100)
    p = _log(tmp_path, ["phase3-diagnosis", "calibration-log"])   # phase3-diagnosis NOT invoked
    rel = str(p)
    monkeypatch.setattr(C, "staged_logs", lambda: [p])
    monkeypatch.setattr(C, "staged_added_paths", lambda: set())          # an EDIT, not an add
    monkeypatch.setattr(C, "staged_added_text", lambda r: "> **CORRECTION (2026-09-22):** typo.")
    assert C.main(["--staged"]) == 0, "an edit that adds no claim must not be judged on old ones"


def test_an_EDIT_that_ADDS_a_false_claim_is_still_caught(tmp_path, patched, monkeypatch):
    """The other half. Scoping to added lines must not become a way to launder a claim in."""
    patched({"calibration-log": 150}, boundary=100)
    p = _log(tmp_path, ["phase3-diagnosis", "calibration-log"])
    monkeypatch.setattr(C, "staged_logs", lambda: [p])
    monkeypatch.setattr(C, "staged_added_paths", lambda: set())
    monkeypatch.setattr(C, "staged_added_text",
                        lambda r: "- **Skills:** `phase3-diagnosis`")
    assert C.main(["--staged"]) != 0, "a claim added by the edit must still be verified"


def test_a_NEW_log_is_still_judged_on_its_whole_section(tmp_path, patched, monkeypatch):
    """Adding a log is authored in this session, so the whole section is this session's claim."""
    patched({"calibration-log": 150}, boundary=100)
    p = _log(tmp_path, ["phase3-diagnosis", "calibration-log"])
    monkeypatch.setattr(C, "staged_logs", lambda: [p])
    monkeypatch.setattr(C, "staged_added_paths", lambda: {_rel(p)})
    assert C.main(["--staged"]) != 0


def test_an_UNDATED_basename_is_qualified_with_its_folder(tmp_path, monkeypatch):
    """`final_configuration.md` is the fixed name every case's deliverable uses, so scoring
    transcripts by it picked whichever session wrote the most of them. The folder is dated."""
    seen = []
    monkeypatch.setattr(C, "invoked_skills_by_log", lambda names: (
        seen.extend(names) or ({n: ({}, {}, -1, pathlib.Path("stub.jsonl"), "stub") for n in names}, 1)))
    monkeypatch.setattr(C, "known_skills", lambda: {"write-report"})
    monkeypatch.setattr(C, "known_memories", lambda: set())
    d = tmp_path / "20261021a_R9_FINAL_CONFIGURATION"
    d.mkdir()
    undated = d / "final_configuration.md"
    dated = tmp_path / "20261021b_phase6_refinement_r09_c01_probe.md"
    for p in (undated, dated):
        p.write_text("# X\n\n## Skills and memory invoked\n\n- **Skills:** `write-report`\n")
    C.main([str(undated), str(dated)])
    assert "20261021a_R9_FINAL_CONFIGURATION/final_configuration.md" in seen
    assert dated.name in seen and "final_configuration.md" not in seen


def test_the_AUTHORING_transcript_wins_over_one_that_names_the_basename_more(tmp_path, monkeypatch):
    """Two sessions: the other wrote another case's final_configuration.md many times; the author
    names its own by folder. The qualified name must select the author's transcript."""
    import json as _j
    tdir = tmp_path / "transcripts"
    tdir.mkdir()
    skill = lambda s: _j.dumps({"type": "assistant", "timestamp": "2026-10-21T07:00:00Z", "message": {
        "content": [{"type": "tool_use", "name": "Skill", "input": {"skill": s}}]}})
    other = tdir / "other.jsonl"
    other.write_text("\n".join(["final_configuration.md"] * 20 + [skill("round-housekeeping")]) + "\n")
    author = tdir / "author.jsonl"
    author.write_text("\n".join([skill("write-report")] + ["20261021a_R9_FINAL_CONFIGURATION/final_configuration.md"] * 3) + "\n")
    monkeypatch.setattr(C, "transcript_dirs", lambda: [tdir])
    invoked, _, _, _ = C.invoked_skills(["20261021a_R9_FINAL_CONFIGURATION/final_configuration.md"])
    assert "write-report" in invoked and "round-housekeeping" not in invoked



# --------------------------------------------------------------------------------------------
# Authorship is decided PER LOG, by a write of the log's path, not by summed mentions.
# --------------------------------------------------------------------------------------------

def _rec(**kw):
    import json as _j
    return _j.dumps(kw)


def _skill(s, ts="2026-11-03T10:00:00Z"):
    return _rec(type="assistant", timestamp=ts,
                message={"content": [{"type": "tool_use", "name": "Skill", "input": {"skill": s}}]})


def _write(path, tool="Write", ts="2026-11-03T09:00:00Z"):
    return _rec(type="assistant", timestamp=ts, message={"content": [
        {"type": "tool_use", "name": tool, "input": {"file_path": str(path), "content": "x"}}]})


def _bash(cmd):
    return _rec(type="assistant", timestamp="2026-11-03T09:30:00Z", message={"content": [
        {"type": "tool_use", "name": "Bash", "input": {"command": cmd}}]})


COMPACTION = _rec(type="system", subtype="compact_boundary", compactMetadata={})


def _claiming_log(d, stem, skill="log"):
    p = d / f"{stem}.md"
    p.write_text("# X\n\n## Skills and memory invoked\n\n- **Skills:** `" + skill + "`\n")
    return p


def test_each_log_is_judged_against_the_session_that_WROTE_it(tmp_path, monkeypatch):
    """The commit that prompted this. Two logs written by one session; a second session was told to
    implement the plan in one of them and named it hundreds of times while the author named both
    fewer times in total. Summed mentions picked the reader, whose `log` invocation predates its
    own compaction, and refused the author's correct claims as STALE. Per-log authorship by the
    Write of each log's path judges both against the author, who invoked `log` with no compaction
    after it. Against the summed-mention selection this test returns 2."""
    logs = tmp_path / "logs"
    logs.mkdir()
    plan = _claiming_log(logs, "20261030k_Plan")
    rev = _claiming_log(logs, "20261103b_Revision")
    tdir = tmp_path / "transcripts"
    tdir.mkdir()
    (tdir / "author.jsonl").write_text("\n".join([
        _write(plan), _write(rev), COMPACTION, _skill("log")]) + "\n")
    (tdir / "reader.jsonl").write_text("\n".join(
        [_skill("log")] + [f"read {plan.name}"] * 50 + [COMPACTION]) + "\n")
    monkeypatch.setattr(C, "transcript_dirs", lambda: [tdir])
    monkeypatch.setattr(C, "known_skills", lambda: {"log"})
    monkeypatch.setattr(C, "known_memories", lambda: set())
    assert C.main([str(plan), str(rev)]) == 0


def test_the_reader_still_refuses_a_claim_its_author_did_not_earn(tmp_path, monkeypatch):
    """The other half: authorship must not launder a stale claim. Same layout, but the AUTHOR's
    `log` invocation precedes its own compaction, so the claim is stale wherever it is judged."""
    logs = tmp_path / "logs"
    logs.mkdir()
    plan = _claiming_log(logs, "20261030k_Plan")
    tdir = tmp_path / "transcripts"
    tdir.mkdir()
    (tdir / "author.jsonl").write_text("\n".join([_skill("log"), _write(plan), COMPACTION]) + "\n")
    (tdir / "reader.jsonl").write_text("\n".join([f"read {plan.name}"] * 50 + [_skill("log")]) + "\n")
    monkeypatch.setattr(C, "transcript_dirs", lambda: [tdir])
    monkeypatch.setattr(C, "known_skills", lambda: {"log"})
    monkeypatch.setattr(C, "known_memories", lambda: set())
    assert C.main([str(plan)]) == 2


def test_a_path_in_a_Bash_command_is_not_authorship(tmp_path):
    """A command or a tool result can END in the log's path, which the cheap prefilter matches; the
    parsed record decides. A transcript that only ran `git add` on the log is a reader."""
    tdir = tmp_path / "t"
    tdir.mkdir()
    log = tmp_path / "20261103b_Revision.md"
    (tdir / "adder.jsonl").write_text("\n".join([_bash(f"git add {log}")] * 20) + "\n")
    (tdir / "author.jsonl").write_text(_write(log) + "\n")
    got = C.authoring_transcripts([log.name], files=sorted(tdir.glob("*.jsonl")))
    assert got[log.name][0].name == "author.jsonl"
    assert got[log.name][1] == "last write"


def test_the_LATEST_write_wins_so_an_edit_is_judged_against_its_editor(tmp_path):
    """An edit is judged only on the lines it adds, and those were written by the session that
    made the edit, which is not the session that created the log."""
    tdir = tmp_path / "t"
    tdir.mkdir()
    log = tmp_path / "20261103b_Revision.md"
    (tdir / "creator.jsonl").write_text("\n".join(
        [_write(log, ts="2026-11-01T09:00:00Z")] + [log.name] * 30) + "\n")
    (tdir / "editor.jsonl").write_text(_write(log, tool="Edit", ts="2026-11-03T09:00:00Z") + "\n")
    got = C.authoring_transcripts([log.name], files=sorted(tdir.glob("*.jsonl")))
    assert got[log.name][0].name == "editor.jsonl"


def test_with_no_recorded_write_the_most_mentions_still_decides(tmp_path):
    """A log written by a heredoc, or under a harness whose tools have other names, has no write
    record anywhere; the earlier count-based selection is the whole test there."""
    tdir = tmp_path / "t"
    tdir.mkdir()
    name = "20261103b_Revision.md"
    (tdir / "few.jsonl").write_text("\n".join([name] * 2) + "\n")
    (tdir / "many.jsonl").write_text("\n".join([name] * 9) + "\n")
    got = C.authoring_transcripts([name], files=sorted(tdir.glob("*.jsonl")))
    assert got[name] == (tdir / "many.jsonl", "most mentions")


def test_with_no_recorded_write_THIS_session_outranks_more_mentions(tmp_path, monkeypatch):
    """The session id (main's c24a2d080) decides a log no write touched: the committing session
    names it twice, another session nine times, and the committing session wins."""
    tdir = tmp_path / "t"
    tdir.mkdir()
    name = "20261103b_Revision.md"
    (tdir / "mine.jsonl").write_text("\n".join([name] * 2) + "\n")
    (tdir / "other.jsonl").write_text("\n".join([name] * 9) + "\n")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "mine")
    got = C.authoring_transcripts([name], files=sorted(tdir.glob("*.jsonl")))
    assert got[name] == (tdir / "mine.jsonl", "session id")


def test_a_WRITE_still_outranks_the_session_id(tmp_path, monkeypatch):
    """A log another session wrote and this one only commits is judged against its writer."""
    tdir = tmp_path / "t"
    tdir.mkdir()
    log = tmp_path / "20261103b_Revision.md"
    (tdir / "committer.jsonl").write_text("\n".join([log.name] * 9) + "\n")
    (tdir / "writer.jsonl").write_text(_write(log) + "\n")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "committer")
    got = C.authoring_transcripts([log.name], files=sorted(tdir.glob("*.jsonl")))
    assert got[log.name] == (tdir / "writer.jsonl", "last write")


def test_invoked_skills_with_no_name_reads_THIS_session_not_the_newest(tmp_path, monkeypatch):
    """What check_workflow_state_offline asks: has this skill been invoked in THIS session. A
    newer transcript from a concurrent session must not answer for it."""
    import os, time
    tdir = tmp_path / "t"
    tdir.mkdir()
    (tdir / "mine.jsonl").write_text(_skill("calibration-log") + "\n")
    (tdir / "other.jsonl").write_text(_skill("phase3-diagnosis") + "\n")
    later = time.time() + 60
    os.utime(tdir / "other.jsonl", (later, later))
    monkeypatch.setattr(C, "transcript_dirs", lambda: [tdir])
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "mine")
    found, _, _, n = C.invoked_skills()
    assert set(found) == {"calibration-log"} and n == 1
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID")
    assert set(C.invoked_skills()[0]) == {"phase3-diagnosis"}, "without an id: the newest, as before"
