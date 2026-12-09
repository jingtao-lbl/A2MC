"""tools/check_self_eval_report.py and Stop-hook check 5: an ended self-review series owes its report.

visibility: public

Each test names what would make it fail. The series ends when its cron is deleted; a cron that never
fired, one that is not a self-review, and one still running owe nothing; a report dated before the
deletion does not count.
"""
import importlib.util
import io
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools import check_self_eval_report as C  # noqa: E402

PROMPT = "Self-review of the build (thread x in use_cases/Model_Case/memory/state.json): invoke self-evals"


def _transcript(tmp_path, prompt=PROMPT, fires=1, delete=True, cron_id="abc123"):
    rows = [{"type": "system", "subtype": "scheduled_task_fire", "taskId": cron_id, "prompt": prompt,
             "timestamp": f"2026-05-0{k + 1}T12:00:00Z"} for k in range(fires)]
    if delete:
        rows.append({"type": "assistant", "timestamp": "2026-05-05T12:00:00Z",
                     "message": {"content": [{"type": "tool_use", "id": "t", "name": "CronDelete",
                                              "input": {"id": cron_id}}]}})
    p = tmp_path / "t.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return p


def _report(tmp_path, name):
    d = tmp_path / "use_cases" / "Model_Case" / "reports" / name
    d.mkdir(parents=True)
    (d / "report.md").write_text("# report\n")


def test_an_ended_series_without_a_report_is_named_and_one_with_a_report_is_not(tmp_path):
    t = _transcript(tmp_path)
    (problem,) = C.problems(t, tmp_path)
    assert "Model_Case" in problem and "abc123" in problem and "1 firing(s)" in problem
    _report(tmp_path, "20260505a_Self_Evaluation_Of_The_Build")
    assert C.problems(t, tmp_path) == []


def test_a_report_dated_before_the_cron_was_deleted_does_not_count(tmp_path):
    _report(tmp_path, "20260501a_Self_Evaluation_Of_An_Earlier_Series")
    assert len(C.problems(_transcript(tmp_path), tmp_path)) == 1


def test_no_series_ended_when_the_cron_never_fired_is_still_running_or_is_not_a_self_review(tmp_path):
    assert C.problems(_transcript(tmp_path, fires=0), tmp_path) == []
    assert C.problems(_transcript(tmp_path, delete=False), tmp_path) == []
    assert C.problems(_transcript(tmp_path, prompt="Check the queue in use_cases/Model_Case"), tmp_path) == []


def test_a_series_whose_prompt_names_no_case_is_reported_as_such(tmp_path):
    (problem,) = C.problems(_transcript(tmp_path, prompt="Self-review of the work: invoke self-evals"), tmp_path)
    assert "names no case" in problem and "abc123" in problem


def test_a_series_naming_no_case_is_met_by_a_report_in_any_case_that_names_its_cron(tmp_path):
    """Measured: a review prompt described its case in words ("its first case on the EML demo dataset")
    and never wrote the case's directory name, so no report could ever satisfy the series. A report
    dated since the deletion that names the cron is matched to it; one that does not name it, or one
    dated before, is not."""
    t = _transcript(tmp_path, prompt="Self-review of the onboarding: invoke self-evals")
    _report(tmp_path, "20260505a_Self_Evaluation_Of_Another_Series")       # names no cron
    assert len(C.problems(t, tmp_path)) == 1
    d = tmp_path / "use_cases" / "Model_Case" / "reports" / "20260501a_Self_Evaluation_Too_Early"
    d.mkdir(parents=True)
    (d / "report.md").write_text("# report of cron abc123\n")                # dated before the deletion
    assert len(C.problems(t, tmp_path)) == 1
    d = tmp_path / "use_cases" / "Model_Case" / "reports" / "20260505b_Self_Evaluation_Of_The_Onboarding"
    d.mkdir(parents=True)
    (d / "report.md").write_text("# report\n\nThe series of cron `abc123`.\n")
    assert C.problems(t, tmp_path) == []


def test_a_case_named_without_its_path_is_found_among_the_case_directories(tmp_path):
    (tmp_path / "use_cases" / "Model_Case").mkdir(parents=True)
    t = _transcript(tmp_path, prompt="Self-review of Model_Case's build: invoke self-evals")
    (problem,) = C.problems(t, tmp_path)
    assert problem.startswith("Model_Case:")


def _stop_hook():
    spec = importlib.util.spec_from_file_location("stop_hook", REPO / ".claude/hooks/check-records-on-stop.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_stop_hook_blocks_on_an_ended_series_without_its_report_and_not_once_it_exists(tmp_path, monkeypatch, capsys):
    hook = _stop_hook()
    monkeypatch.setattr(hook, "ROOT", tmp_path)
    t = _transcript(tmp_path)
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"transcript_path": str(t)})))
    hook.main()
    out = json.loads(capsys.readouterr().out)
    assert out["decision"] == "block" and "Self_Evaluation" in out["reason"] and "Model_Case" in out["reason"]
    _report(tmp_path, "20260505a_Self_Evaluation_Of_The_Build")
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"transcript_path": str(t)})))
    hook.main()
    assert capsys.readouterr().out == ""


def test_an_empty_report_folder_is_not_a_report(tmp_path):
    (tmp_path / "use_cases" / "Model_Case" / "reports" / "20260505a_Self_Evaluation_Started").mkdir(parents=True)
    assert len(C.problems(_transcript(tmp_path), tmp_path)) == 1
