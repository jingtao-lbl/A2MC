"""tools/self_eval_report.py: the self-evaluation report's timeline, lapse dating and caption statistics.

visibility: public

Each test names what would make it fail. The commit matcher once counted a transcript-reading script's
output as commits because the script's source named "git commit"; a review continued by a stop hook
spans two turns; a lapse table read from the logs must skip what cannot be dated.
"""
import json
import sys
from argparse import Namespace
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools import self_eval_report as R  # noqa: E402


def _configure(tmp_path, logs, lapses=None):
    case = tmp_path / "use_cases" / "Model_Case"
    (case / "memory").mkdir(parents=True, exist_ok=True)
    R.configure(Namespace(out_dir=str(tmp_path / "out"), case=str(case), logs=[str(x) for x in logs],
                          ledger=None, lapses=lapses))


def test_the_commit_matcher_counts_runs_of_git_commit_and_not_mentions():
    runs = ['git add a && git commit -F - <<EOF', 'cd x; git -C /r commit -m y', 'X=1 git commit -q']
    mentions = ['python - <<EOF\nif "git commit" in cmd:', 'echo "git commit"', 'grep "git commit" log']
    assert all(R.GIT_COMMIT.search(s) for s in runs)
    assert not any(R.GIT_COMMIT.search(s) for s in mentions)


def test_a_review_continued_by_a_stop_hook_ends_at_the_last_contiguous_turn():
    fire = "2026-01-01T00:00:00Z"
    turns = [("2026-01-01T00:00:05Z", 5000),            # the turn the firing started
             ("2026-01-01T00:20:00Z", 1195000),         # began 5 s later: the same review, continued
             ("2026-01-01T03:00:00Z", 1000)]            # a later, separate turn
    assert R.review_ends([fire], turns) == ["2026-01-01T00:20:00Z"]


def test_the_dated_by_column_gives_one_lapse_per_datable_row(tmp_path):
    log = tmp_path / "20260101a_Self_Review_X.md"
    log.write_text(
        "| # | finding | class | dated by | fix |\n|---|---|---|---|---|\n"
        "| 1 | a time typed from memory (`stated-from-recall`) | x | `search \"04:03\"` | fixed |\n"
        "| 2 | a figure uncaptioned and a skill claimed (`uncaptioned-figure`; `invented`, `by-gate`) | x | commit abc1234 | fixed |\n"
        "| 3 | fits left uncommitted (`work-left-behind`) | x | not datable: an omission | fixed |\n")
    _configure(tmp_path, [log])
    rows = R.read_lapse_table()
    assert [(r["kind"], r["key"], r["class"]) for r in rows] == [
        ("search", "04:03", "stated-from-recall"), ("commit", "abc1234", "invented")]
    assert [r["firing"] for r in rows] == ["1", "2"]


def test_a_dated_by_cell_keeps_only_its_quoted_words_and_an_escaped_pipe(tmp_path):
    """A `dated by` cell often carries a note after the quoted words, e.g. its time and the file that
    shows it; the key is the quoted words alone, or it is never found in the transcript. A pipe inside
    the words is written `\\|` in markdown and must not split the row."""
    log = tmp_path / "20260101a_Self_Review_X.md"
    log.write_text(
        "| # | finding | class | dated by | fix |\n|---|---|---|---|---|\n"
        "| 1 | a hook held it (`skill-not-invoked`, `by-gate`) | x | result \"Write held.\" (16:35:41; `out.txt`) | read |\n"
        "| 2 | a pipe read wrong (`check-cannot-fail`, `by-gate`) | x | search \"a.py 2>&1 \\| tail -6\" (15:53:01) | rerun |\n"
        "| 3 | a delete drafted (`skill-not-invoked`, `by-gate`) | x | search \"rm -rf \\\"$TI/lib64\\\"\" | renamed |\n")
    _configure(tmp_path, [log])
    rows = R.read_lapse_table()
    assert [(r["kind"], r["key"], r["class"]) for r in rows] == [
        ("result", "Write held.", "skill-not-invoked"), ("search", "a.py 2>&1 | tail -6", "check-cannot-fail"),
        ("search", 'rm -rf "$TI/lib64"', "skill-not-invoked")]


def test_the_series_own_log_quoting_a_key_is_never_the_lapse(tmp_path):
    """The review log writes every key into its own findings table, so a key that matches nothing else
    would otherwise be dated by the log's own writing, silently. Measured: two lapses of one report were
    dated to the minute their review log was written, eight minutes and more after the lapse."""
    log = tmp_path / "20260101a_Self_Review_X.md"
    tsv = tmp_path / "lapses.tsv"
    tsv.write_text("id\tfiring\tclass\tlapse\tkind\tkey\tafter\n1\t1\tinvented\tx\tsearch\tno such words\t\n")
    t = _transcript(tmp_path, [
        {"type": "assistant", "timestamp": "2026-01-01T02:00:00Z",
         "message": {"content": [{"type": "tool_use", "id": "w", "name": "Write",
                                  "input": {"file_path": str(log), "content": "| 1 | search \"no such words\" |"}}]}},
        {"type": "user", "timestamp": "2026-01-01T02:00:01Z",
         "message": {"content": [{"type": "tool_result", "tool_use_id": "w", "content": "wrote no such words"}]}},
    ])
    _configure(tmp_path, [log], lapses=str(tsv))
    try:
        R.resolve_lapses(t, ["2026-01-01T03:10:00Z"])
    except SystemExit as e:
        assert "not found" in str(e)
    else:
        raise AssertionError("a key found only in the series' own log must refuse")
    t.write_text(json.dumps({"type": "assistant", "timestamp": "2026-01-01T01:00:00Z", "message": {"content": [
        {"type": "tool_use", "id": "b", "name": "Bash", "input": {"command": "echo no such words"}}]}}) + "\n" + t.read_text())
    assert [r["t"] for r in R.resolve_lapses(t, ["2026-01-01T03:10:00Z"])] == ["2026-01-01T01:00:00Z"]


def test_a_noted_time_pins_which_use_of_a_recurring_message_is_the_lapse(tmp_path):
    """A hook's message recurs all session, so its first use is usually some earlier lapse. Reviews note
    the time they found (UTC, as the transcript prints it) after the quoted words; that time picks the
    occurrence, and a note matching nothing at that time refuses rather than falling back to the first."""
    log = tmp_path / "20260101a_Self_Review_X.md"
    log.write_text("| # | finding | class | dated by | fix |\n|---|---|---|---|---|\n"
                   "| 1 | a write held (`skill-not-invoked`, `by-gate`) | x | result \"Write held.\" (02:30:05; `out.txt`) | read |\n")
    def held(ts, i):
        return [{"type": "assistant", "timestamp": ts, "message": {"content": [
                    {"type": "tool_use", "id": i, "name": "Write", "input": {"file_path": "a.py"}}]}},
                {"type": "user", "timestamp": ts, "message": {"content": [
                    {"type": "tool_result", "tool_use_id": i, "content": "hook error: Write held. READ IT FIRST"}]}}]
    t = _transcript(tmp_path, held("2026-01-01T00:10:00.100Z", "a") + held("2026-01-01T02:30:05.400Z", "b"))
    _configure(tmp_path, [log])
    (row,) = R.read_lapse_table()
    assert row["key"] == "Write held." and row["at"] == "02:30:05"
    assert [r["t"] for r in R.resolve_lapses(t, ["2026-01-01T03:00:00Z"])] == ["2026-01-01T02:30:05.400Z"]
    log.write_text(log.read_text().replace("02:30:05", "01:00:00"))
    _configure(tmp_path, [log])
    try:
        R.resolve_lapses(t, ["2026-01-01T03:00:00Z"])
    except SystemExit as e:
        assert "not found" in str(e)
    else:
        raise AssertionError("a noted time that matches nothing must refuse, not fall back to the first use")


def test_a_lapse_is_written_by_the_end_of_the_review_that_names_it(tmp_path):
    """A lapse precedes the review that reports it. Measured: a key quoted by a later search of the
    transcript (the report's own author looking for it) was taken as the lapse, a day after the review."""
    tsv = tmp_path / "lapses.tsv"
    tsv.write_text("id\tfiring\tclass\tlapse\tkind\tkey\tafter\n1\t1\tstated-from-recall\tx\tsearch\tseven phase logs\t\n")
    t = _transcript(tmp_path, [
        {"type": "assistant", "timestamp": "2026-01-02T00:00:00Z",       # after firing 1's review ended
         "message": {"content": [{"type": "tool_use", "id": "b", "name": "Bash", "input": {"command": "grep 'seven phase logs'"}}]}},
    ])
    _configure(tmp_path, [tmp_path / "log.md"], lapses=str(tsv))
    try:
        R.resolve_lapses(t, ["2026-01-01T03:10:00Z"])
    except SystemExit as e:
        assert "not found" in str(e)
    else:
        raise AssertionError("a match after the review that names the lapse must refuse")


def test_a_review_ends_when_its_log_is_first_committed_and_else_at_its_turns_end():
    """A stop hook that keeps the work going leaves no gap between a review's turns and the work after
    them, so one review's turns ran on past the next firing and two firings shared an end. The commit
    that adds a firing's log is when that review reached the record."""
    fires = ["2026-01-01T01:00:00Z", "2026-01-01T02:00:00Z", "2026-01-01T03:00:00Z"]
    chain = ["2026-01-01T05:00:00Z", "2026-01-01T05:00:00Z", "2026-01-01T03:20:00Z"]
    added = ["2026-01-01T02:30:00Z", "2026-01-01T04:00:00Z", None]        # the third log never committed
    assert R.review_ends_by_commit(fires, chain, added) == ["2026-01-01T02:30:00Z", "2026-01-01T04:00:00Z",
                                                            "2026-01-01T03:20:00Z"]
    assert R.review_ends_by_commit(fires[:1], chain[:1], ["2026-01-01T00:30:00Z"]) == chain[:1]   # before its firing


def test_a_review_series_maps_its_logs_to_the_firings_each_answers():
    """Firings that fall inside a usage-limit stop are answered later by one review, and a review can be
    run by hand between firings. Measured: one series held 20 reviews for 19 firings, so 'one log per
    firing' gave a firing to a review run by hand."""
    assert R.parse_log_firings("2+3") == [2, 3] and R.parse_log_firings("-") == [] and R.parse_log_firings("4") == [4]
    fires = ["2026-01-01T01:00:00Z", "2026-01-01T02:00:00Z", "2026-01-01T03:00:00Z"]
    turns = ["2026-01-01T01:30:00Z", "2026-01-01T05:00:00Z", "2026-01-01T05:00:00Z"]
    added = ["2026-01-01T01:20:00Z", "2026-01-01T04:00:00Z", "2026-01-01T04:30:00Z"]
    ends, fired = R.reviews_by_log(fires, turns, added, [[1], [2, 3], []])
    assert ends == added and fired == [fires[0], fires[1], None]
    for bad in ([[1], [2], []], [[1], [2, 3], [4]]):            # firing 3 answered by none; a firing 4 that never fired
        try:
            R.reviews_by_log(fires, turns, added, bad)
        except SystemExit as e:
            assert "firing" in str(e)
        else:
            raise AssertionError(f"{bad} must refuse")


def test_a_lapse_written_by_any_tool_call_is_found(tmp_path):
    """`self-evals` Step 3 dates a `search` lapse by the first tool call that wrote the words, any tool call:
    a Monitor's filter, a subagent's prompt and a search pattern write them as surely as Write does (a
    lapse of reading source before the knowledge base IS a search). Measured: a Monitor's filter and a
    subagent launch went unmatched, and were dated hours late by their review log."""
    tsv = tmp_path / "lapses.tsv"
    tsv.write_text("id\tfiring\tclass\tlapse\tkind\tkey\tafter\n"
                   "1\t1\tscope-not-applied\tx\tsearch\tOWNER=$PPID\t\n2\t1\tskill-not-invoked\tx\tsearch\tten writers\t\n"
                   "3\t1\tkb-skipped\tx\tsearch\tgetFfoliage\t\n")
    t = _transcript(tmp_path, [
        {"type": "assistant", "timestamp": "2026-01-01T00:10:00Z",
         "message": {"content": [{"type": "tool_use", "id": "g", "name": "Grep", "input": {"pattern": "getFfoliage"}}]}},
        {"type": "assistant", "timestamp": "2026-01-01T00:20:00Z",
         "message": {"content": [{"type": "tool_use", "id": "m", "name": "Monitor", "input": {"command": "OWNER=$PPID; tail"}}]}},
        {"type": "assistant", "timestamp": "2026-01-01T00:30:00Z",
         "message": {"content": [{"type": "tool_use", "id": "a", "name": "Agent", "input": {"prompt": "launch ten writers"}}]}},
    ])
    _configure(tmp_path, [tmp_path / "log.md"], lapses=str(tsv))
    assert [r["t"] for r in R.resolve_lapses(t, ["2026-01-01T03:10:00Z"])] == [
        "2026-01-01T00:20:00Z", "2026-01-01T00:30:00Z", "2026-01-01T00:10:00Z"]


def test_a_bare_review_end_in_a_per_firing_log_names_that_firing(tmp_path):
    logs = []
    for k in (1, 2):
        p = tmp_path / f"2026010{k}a_Self_Review_{k}.md"
        p.write_text("| # | finding | dated by |\n|---|---|---|\n"
                     f"| 1 | a pass the check could not fail (`check-cannot-fail`) | review_end |\n")
        logs.append(p)
    _configure(tmp_path, logs)
    assert [(r["firing"], r["key"]) for r in R.read_lapse_table()] == [("1", "1"), ("2", "2")]


def test_the_caption_statistics_block_is_inserted_once_and_replaced_on_redraw(tmp_path):
    cap = tmp_path / "fig.caption.md"
    cap.write_text("# fig\n\n**Finding.**\n\n**How to read it.** Read it.\n")
    R.caption_stats(cap, ["- a: rho +0.10, p 0.50;"], 3)
    R.caption_stats(cap, ["- a: rho +0.20, p 0.40;"], 3)
    text = cap.read_text()
    assert text.count(R.STATS_BEGIN) == 1 and "+0.20" in text and "+0.10" not in text
    assert text.index(R.STATS_END) < text.index("**How to read it.**")
    assert "over the 3 firings" in text and "ten firings" not in text     # the count follows the series
    assert f"{R.N_PERM:,} shuffles" in text and "report_numbers.json" in text  # the shuffle count, with the file holding it


def _transcript(tmp_path, entries):
    p = tmp_path / "t.jsonl"
    p.write_text("\n".join(json.dumps(e) for e in entries) + "\n")
    return p


def test_the_cron_prompt_is_not_a_pi_message_and_a_quick_resend_counts_once(tmp_path):
    prompt = "Self-review of the build: run the checks"
    t = _transcript(tmp_path, [
        {"type": "user", "timestamp": "2026-01-01T00:00:00Z", "origin": {"kind": "human"},
         "message": {"content": "start the build"}},
        {"type": "assistant", "timestamp": "2026-01-01T00:01:00Z",
         "message": {"content": [{"type": "tool_use", "id": "c1", "name": "CronCreate", "input": {"prompt": prompt}}]}},
        {"type": "system", "subtype": "scheduled_task_fire", "timestamp": "2026-01-01T03:00:00Z", "prompt": prompt},
        {"type": "queue-operation", "operation": "enqueue", "timestamp": "2026-01-01T03:00:00Z", "content": prompt},
        {"type": "queue-operation", "operation": "enqueue", "timestamp": "2026-01-01T04:00:00Z", "content": "check the figures"},
        {"type": "user", "timestamp": "2026-01-01T04:02:00Z", "origin": {"kind": "human"},
         "message": {"content": "check the figures"}},
    ])
    d = R.extract_transcript(t)
    assert d["pi_messages"] == ["2026-01-01T00:00:00Z", "2026-01-01T04:00:00Z"]
    assert d["firings"] == ["2026-01-01T03:00:00Z"] and d["cron_created"] == "2026-01-01T00:01:00Z"


def test_a_lapse_is_dated_by_its_first_write_after_its_bound_and_a_missing_one_refuses(tmp_path):
    tsv = tmp_path / "lapses.tsv"
    tsv.write_text("id\tfiring\tclass\tlapse\tkind\tkey\tafter\n"
                   "1\t1\tstated-from-recall\ta wrong time\tsearch\t04:03\t2026-01-01T01:00:00Z\n"
                   "2\t1\tcheck-cannot-fail\ta hollow pass\treview_end\t1\t\n")
    t = _transcript(tmp_path, [
        {"type": "assistant", "timestamp": "2026-01-01T00:30:00Z",          # before the bound: not the lapse
         "message": {"content": [{"type": "tool_use", "id": "a", "name": "Write", "input": {"content": "at 04:03"}}]}},
        {"type": "assistant", "timestamp": "2026-01-01T02:00:00Z",
         "message": {"content": [{"type": "tool_use", "id": "b", "name": "Edit", "input": {"new_string": "04:03 local"}}]}},
    ])
    _configure(tmp_path, [tmp_path / "log.md"], lapses=str(tsv))
    rows = R.resolve_lapses(t, ["2026-01-01T03:10:00Z"])
    assert [r["t"] for r in rows] == ["2026-01-01T02:00:00Z", "2026-01-01T03:10:00Z"]
    tsv.write_text(tsv.read_text() + "3\t1\tinvented\tnever written\tsearch\tno such words\t\n")
    try:
        R.resolve_lapses(t, ["2026-01-01T03:10:00Z"])
    except SystemExit as e:
        assert "not found" in str(e)
    else:
        raise AssertionError("a lapse with no match must refuse, not vanish")


def test_only_the_review_crons_firings_creation_and_deletion_count(tmp_path):
    """A second cron in the session (an hourly build check) is not a review: its firings are not review
    firings, its creation is not the review's, and deleting it does not end the series."""
    review, other = "Scheduled self-review of the case: run the checks", "Hourly heartbeat for the build"
    t = _transcript(tmp_path, [
        {"type": "assistant", "timestamp": "2026-01-01T00:01:00Z",
         "message": {"content": [{"type": "tool_use", "id": "c1", "name": "CronCreate", "input": {"prompt": other}}]}},
        {"type": "assistant", "timestamp": "2026-01-01T00:02:00Z",
         "message": {"content": [{"type": "tool_use", "id": "c2", "name": "CronCreate", "input": {"prompt": review}}]}},
        {"type": "system", "subtype": "scheduled_task_fire", "timestamp": "2026-01-01T01:00:00Z", "prompt": other, "taskId": "aaaa"},
        {"type": "system", "subtype": "scheduled_task_fire", "timestamp": "2026-01-01T03:00:00Z", "prompt": review, "taskId": "bbbb"},
        {"type": "system", "subtype": "scheduled_task_fire", "timestamp": "2026-01-01T04:00:00Z", "prompt": other, "taskId": "aaaa"},
        {"type": "assistant", "timestamp": "2026-01-01T05:00:00Z",
         "message": {"content": [{"type": "tool_use", "id": "d1", "name": "CronDelete", "input": {"id": "aaaa"}}]}},
        {"type": "assistant", "timestamp": "2026-01-01T06:00:00Z",
         "message": {"content": [{"type": "tool_use", "id": "d2", "name": "CronDelete", "input": {"id": "bbbb"}}]}},
    ])
    d = R.extract_transcript(t)
    assert d["firings"] == ["2026-01-01T03:00:00Z"]
    assert d["cron_created"] == "2026-01-01T00:02:00Z" and d["cron_deleted"] == "2026-01-01T06:00:00Z"


def test_a_synthetic_notice_is_not_a_context_sample_and_adds_no_tokens(tmp_path):
    """A usage-limit notice is written into the transcript as a `<synthetic>` assistant message with zero
    tokens. Read as a sample, it drops the context to zero, and the next real call's whole context is
    then counted as tokens added. Measured: 18 such notices in one session."""
    def call(ts, n, model="m"):
        return {"type": "assistant", "timestamp": ts, "message": {"model": model, "content": [],
                "usage": {"input_tokens": n, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}}}
    t = _transcript(tmp_path, [call("2026-01-01T00:00:00Z", 500000), call("2026-01-01T00:01:00Z", 0, "<synthetic>"),
                               call("2026-01-01T00:02:00Z", 510000)])
    d = R.extract_transcript(t)
    assert [n for _, n in d["context_tokens"]] == [500000, 510000]
    assert sum(n for _, n in d["context_added_per_minute"]) == 10000


def test_a_lapse_written_before_its_review_window_opened_was_missed_by_an_earlier_review():
    """A review's window opens where the previous one closed; a lapse it reports from before that was in
    an earlier review's window and that review did not find it."""
    from datetime import datetime, timezone
    starts = [datetime(2026, 1, 1, 0, tzinfo=timezone.utc), datetime(2026, 1, 1, 3, tzinfo=timezone.utc)]
    lapses = [{"id": "1", "firing": "2", "t": "2026-01-01T02:00:00Z"},     # in review 1's window, reported by 2
              {"id": "2", "firing": "2", "t": "2026-01-01T04:00:00Z"},     # in review 2's own window
              {"id": "3", "firing": "1", "t": "2026-01-01T01:00:00Z"}]
    assert R.found_late(lapses, starts) == [{"id": "1", "reported_by": 2, "written_in_window_of": 1}]


def test_a_constant_measure_has_no_correlation_and_no_p():
    import math
    rho, p = R.spearman_perm([2, 2, 2], [4.0, 39.0, 22.5])
    assert math.isnan(rho) and math.isnan(p)


def test_a_missing_value_is_left_out_and_never_yields_a_p_without_a_rho():
    """A window with no context samples has no mean (NaN). Measured: such a measure came back as rho NaN
    with p 0.000, which a reader takes for the strongest result in the table."""
    import math
    nan = float("nan")
    rho, p = R.spearman_perm([1.0, 2.0, nan, 4.0, 5.0], [1.0, 2.0, 9.0, 4.0, 5.0])
    assert rho == 1.0 and p > 0.0                                       # the four complete pairs
    rho, p = R.spearman_perm([nan, nan, 1.0], [1.0, 2.0, 3.0])            # too few complete pairs
    assert math.isnan(rho) and math.isnan(p)


def test_a_review_committed_after_the_cron_was_deleted_ends_at_the_deletion():
    """Every measure stops at the cron's deletion, so a review whose log reached the record later (the session
    paused across the deletion) would carry hours with nothing counted in them, diluting every per-hour rate.
    Measured: a review committed seven hours after the deletion stretched its window from 3.9 to 10.8 hours.
    Without the cap the last end stays at the commit."""
    data = {"session_start": "2026-01-01T00:00:00Z", "session_end": "2026-01-01T12:00:00Z",
            "cron_deleted": "2026-01-01T06:00:00Z", "pi_messages": [], "pi_message_heads": [], "commits": [],
            "compactions": [], "write_times": [], "context_tokens": [], "context_added_per_minute": [], "jobs": [],
            "review_ends": ["2026-01-01T03:00:00Z", "2026-01-01T11:00:00Z", None]}
    d = R.in_span(data)
    assert d["review_ends"] == ["2026-01-01T03:00:00Z", "2026-01-01T06:00:00Z", None]
    assert data["review_ends"][1] == "2026-01-01T11:00:00Z"            # the extracted record itself is unchanged


def test_a_review_cron_re_armed_under_a_new_id_ends_the_series_at_its_last_deletion(tmp_path):
    """A session can delete its review cron and re-arm it under a new id; the series runs on until the last
    review cron goes, and while a re-armed cron still runs it has no end. Measured: a review cron deleted
    and re-armed mid-session was read as ending at the first deletion, two days early, every later review
    window was clipped to that moment, and the plot step divided by a zero-length window. Fails if the
    first deletion is kept."""
    review = "Scheduled self-review of the case: run the checks"

    def fire(ts, task):
        return {"type": "system", "subtype": "scheduled_task_fire", "timestamp": ts, "prompt": review, "taskId": task}

    def delete(ts, task):
        return {"type": "assistant", "timestamp": ts,
                "message": {"content": [{"type": "tool_use", "id": "d" + ts[11:13], "name": "CronDelete",
                                         "input": {"id": task}}]}}
    first = [fire("2026-01-01T01:00:00Z", "aaaa"), delete("2026-01-01T02:00:00Z", "aaaa"),
             fire("2026-01-01T03:00:00Z", "bbbb")]
    d = R.extract_transcript(_transcript(tmp_path, first + [delete("2026-01-01T06:00:00Z", "bbbb")]))
    assert d["cron_deleted"] == "2026-01-01T06:00:00Z"
    d = R.extract_transcript(_transcript(tmp_path, first))              # the re-armed cron is still running
    assert d["cron_deleted"] is None


def test_a_lapse_older_than_the_first_context_sample_has_no_context_and_does_not_stop_the_test():
    """A review can find a lapse written before the transcript's first model call: from a transcript that
    begins mid-session, or a lapse from an earlier session. Its context is unknown; it keeps its place in
    the lapse table and is left out of the context tests. Measured: the plot step stopped on two such
    lapses (`round(None)`). Fails if the unknown context is rounded or counted."""
    data = {"session_start": "2026-01-01T00:00:00Z",
            "context_tokens": [["2026-01-01T01:00:00Z", 400000], ["2026-01-01T02:00:00Z", 600000],
                               ["2026-01-01T03:00:00Z", 950000]],
            "all_compactions": [{"t": "2026-01-01T00:10:00Z", "pre_tokens": 990000},
                                {"t": "2026-01-01T04:00:00Z", "pre_tokens": 990000}],
            "write_times": ["2026-01-01T01:30:00Z", "2026-01-01T02:30:00Z", "2026-01-01T03:30:00Z"],
            "lapses": [{"id": str(i), "firing": "1", "class": "stated-from-recall", "lapse": "x", "t": t, "evidence": ""}
                       for i, t in enumerate(("2026-01-01T00:30:00Z", "2026-01-01T02:30:00Z", "2026-01-01T03:30:00Z"), 1)]}
    out = R.lapse_test(data)
    assert [l["fill_ktok"] for l in out["lapses"]] == [None, 600, 950]
    s = out["stats"]
    assert s["n_lapses"] == 3 and s["n_lapses_with_context"] == 2
    assert s["median_fill_lapses_ktok"] == 775 and s["fill_ktok_stated-from-recall"] == [600, 950]


def test_compactions_closer_than_the_gap_are_one_run_labelled_once():
    """Five compactions within 36 minutes printed five numbers on top of one another in the context panel;
    two alternating label heights cannot separate them. A run is labelled once, as a range. Fails if the
    close ones stay apart, if a gap at the threshold joins its neighbours, or if the numbering moves."""
    from datetime import datetime, timedelta
    t = datetime(2026, 1, 1)
    times = [t, t + timedelta(hours=3), t + timedelta(hours=3, minutes=10), t + timedelta(hours=3, minutes=20),
             t + timedelta(hours=3, minutes=50), t + timedelta(hours=6)]
    runs = R.compaction_runs(times, timedelta(minutes=30))
    assert [(i, j) for i, j, _, _ in runs] == [(1, 1), (2, 4), (5, 5), (6, 6)]
    assert (runs[1][2], runs[1][3]) == (times[1], times[3])
    assert [(i, j) for i, j, _, _ in R.compaction_runs(times[:2], timedelta(hours=3))] == [(1, 1), (2, 2)]
    assert R.compaction_runs([], timedelta(minutes=30)) == []


def test_the_time_axis_step_widens_so_a_week_of_ticks_keeps_its_dates_apart():
    """Each tick prints its time and date on two lines; at 12 hours on a seven-day span the date labels ran
    into one another. The step is kept for spans up to five days and widens beyond. Fails if the short-span
    steps move, if a week keeps a step under a day, or if a long span puts more than ten ticks on the axis."""
    assert [R.time_tick_step(h) for h in (24, 30, 31, 60, 61, 120)] == [3, 3, 6, 6, 12, 12]
    assert R.time_tick_step(168) == 24 and R.time_tick_step(240) == 24 and R.time_tick_step(241) == 48
    for h in range(24, 481, 12):
        assert h / R.time_tick_step(h) <= 10, h


def test_a_span_with_one_compaction_or_none_has_no_range_and_does_not_stop_the_plot():
    """The span can hold one compaction, or none: the session's second compaction can fall after the cron
    was deleted. Then there is no gap between compactions, and with none no token counts either, so
    those ranges are None. Measured: a series whose second compaction came 52 seconds after the deletion
    stopped the plot step on `min()` of an empty list. Fails if an empty range is taken, or if a span
    holding two compactions loses its numbers."""
    from datetime import datetime, timezone
    from tools.self_eval_score import score

    def numbers(times):
        data = {"session_start": "2026-01-01T00:00:00Z", "span_end": "2026-01-01T06:00:00Z",
                "firings": ["2026-01-01T03:00:00Z"], "review_ends": ["2026-01-01T03:05:00Z"],
                "compactions": [{"t": t, "pre_tokens": 990000 - k, "post_tokens": 80000 + k} for k, t in enumerate(times)],
                "context_tokens": [["2026-01-01T01:00:00Z", 500000]], "pi_messages": [], "commits": [], "jobs": [],
                "lapses": []}
        rows = [{"period": "firing 1", "score": 100.0, "findings": 0, "mean_context_ktok": 500.0,
                 "tokens_added_ktok": 10, "compactions_in_window": len(times)}]
        per = [{"name": "firing 1", "found": [], "s": score([]),
                "start": datetime(2026, 1, 1, 0, tzinfo=timezone.utc)}]
        return R.report_numbers(data, per, rows)
    one = numbers(["2026-01-01T02:00:00Z"])
    assert one["n_compactions"] == 1 and one["hours_between_compactions_min_max"] is None
    assert one["compaction_pre_tokens_min_max"] == [990000, 990000]
    none = numbers([])
    assert none["compaction_pre_tokens_min_max"] is None and none["compaction_post_tokens_min_max"] is None
    two = numbers(["2026-01-01T01:00:00Z", "2026-01-01T03:30:00Z"])
    assert two["hours_between_compactions_min_max"] == [2.5, 2.5]
    assert two["compaction_post_tokens_min_max"] == [80000, 80001]
    assert R._minmax([]) is None and R._minmax([None, 2.25, 1.0], 1) == [1.0, 2.2]     # main's helper, unchanged


def test_the_time_axis_names_one_compaction_without_a_range():
    """A span holding one compaction labelled its dashed line "compactions C1-C1". Fails if one compaction
    or none is written as a range, or if several lose theirs."""
    assert R.compaction_label(0) == "no compaction"
    assert R.compaction_label(1) == "compaction C1"
    assert R.compaction_label(27) == "compactions C1-C27"


def test_the_score_without_a_class_floors_what_the_other_deductions_leave():
    """The score a review would have had without its invented findings is 100 less its OTHER deductions,
    floored at 0. Measured: a review deducted 160 points, 30 of them invented; without those it still
    deducts 130 and scores 0, but adding the 30 back to its floored score of 0 reported 30. Fails if the
    class's points are added back to the floored score, or if a review the floor never reached moves."""
    from tools.self_eval_score import score
    over = score([("a", [("invented", "by-self")] * 2 + [("skill-not-invoked", "by-gate")] * 13)])
    assert over["score"] == 0.0 and over["deducted"] == 160.0
    assert R.score_without(over, "invented") == 0.0
    under = score([("b", [("invented", "by-review")] * 2 + [("skill-not-invoked", "by-gate")] * 4)])
    assert under["score"] == 0.0 and R.score_without(under, "invented") == 60.0
    clean = score([("c", [("scope-not-applied", "by-gate")])])
    assert R.score_without(clean, "invented") == clean["score"] == 95.0
