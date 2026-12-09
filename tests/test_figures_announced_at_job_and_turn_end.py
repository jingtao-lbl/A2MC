"""A job's figures are announced when it is settled, and uncaptioned figures stop the turn.

visibility: public

Figures written by a batch job or a redraw pass through no tool call, so no edit-time hook sees them.
Two moments now do: `record_run_status.py settle` lists the figures a settled job wrote into its stem
(`figure_report`), and the Stop hook lists figures written this session whose caption is missing or
still a draft (`check_figures`). Each test names what would make it fail.
"""
import argparse
import importlib.util
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools import record_run_status as rrs  # noqa: E402
from tools.figure_provenance import DRAFT_MARKER  # noqa: E402

STEM = "20261023a_stem"


def _stem(case: Path) -> Path:
    d = case / "memory" / "phase_results" / STEM
    (d / "sub").mkdir(parents=True)
    return d


def _png(p: Path, age_s: float = 0.0):
    p.write_bytes(b"x")
    if age_s:
        t = time.time() - age_s
        os.utime(p, (t, t))
    return p


def _figures_fixture(tmp_path):
    case = tmp_path / "use_cases" / "Model_Case"
    d = _stem(case)
    _png(d / "sub" / "uncaptioned.png")
    _png(d / "sub" / "captioned.png")
    (d / "sub" / "captioned.caption.md").write_text("**Finding.** Shows a line.\n")
    _png(d / "sub" / "drafted.png")
    (d / "sub" / "drafted.caption.md").write_text(DRAFT_MARKER + " write it -->\n")
    _png(d / "old.png", age_s=7200)                                    # before the submission
    elsewhere = tmp_path / "large_data"
    elsewhere.mkdir()
    _png(elsewhere / "linked.png")
    (d / "linked").symlink_to(elsewhere, target_is_directory=True)     # must not be traversed
    submitted = datetime.fromtimestamp(time.time() - 3600).isoformat(timespec="seconds")
    return case, {"case": "run_a", "stem": STEM, "submitted_at": submitted}


def test_figure_report_lists_what_the_job_wrote_with_its_caption_state(tmp_path):
    case, rec = _figures_fixture(tmp_path)
    (line,) = rrs.figure_report(str(case), [rec])
    assert line.strip().startswith("FIGURES run_a: 3 written")          # old.png and the link excluded
    assert "1 without a caption: sub/uncaptioned.png" in line
    assert "1 with a caption still in draft: sub/drafted.png" in line
    named = set(re.findall(r"[\w/]+\.png", line))
    assert named == {"sub/uncaptioned.png", "sub/drafted.png"}           # not the captioned, old or linked


def test_figure_report_is_silent_for_a_record_without_a_stem(tmp_path):
    case, rec = _figures_fixture(tmp_path)
    assert rrs.figure_report(str(case), [dict(rec, stem=None)]) == []


def test_cmd_settle_reports_figures_only_for_records_settled_in_this_call(tmp_path, monkeypatch, capsys):
    case, rec = _figures_fixture(tmp_path)
    data = rrs.load(str(case), 3)
    rrs.upsert(data, 3, "run_a", status="submitted", job_id="42", stem=STEM, submitted_at=rec["submitted_at"])
    rrs.upsert(data, 3, "run_b", status="completed", job_id="43", stem=STEM, submitted_at=rec["submitted_at"],
               settled_at="2026-10-22T00:00:00")                       # settled earlier: not reported
    rrs.save(str(case), 3, data)

    def fake_settle(d, model, job_id=None, states=None):
        for r in d["records"]:
            if r["case"] == "run_a":
                r["status"], r["settled_at"] = "completed", "2026-10-23T12:00:00"
        return ["  settled run_a"]
    monkeypatch.setattr(rrs, "settle_records", fake_settle)
    rrs.cmd_settle(argparse.Namespace(case_dir=str(case), round=3, model="ecosim", job_id=None))
    out = capsys.readouterr().out
    assert "FIGURES run_a" in out and "FIGURES run_b" not in out


def _stop_hook():
    spec = importlib.util.spec_from_file_location("stop_hook", REPO / ".claude/hooks/check-records-on-stop.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_stop_hook_flags_an_uncaptioned_figure_written_this_session(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    d = tmp_path / "use_cases" / "Model_Case" / "memory" / "phase_results" / STEM
    d.mkdir(parents=True)
    since = datetime.fromtimestamp(time.time() - 600, tz=timezone.utc)
    _png(d / "new.png")
    _png(d / "done.png")
    (d / "done.caption.md").write_text("**Finding.**\n")
    _png(d / "before_session.png", age_s=7200)
    hook = _stop_hook()
    monkeypatch.setattr(hook, "ROOT", tmp_path)
    (problem,) = hook.check_figures({"Model_Case"}, since)
    assert "1 figure(s) written this session have no caption" in problem
    assert f"{STEM}/new.png" in problem
    assert "done.png" not in problem and "before_session.png" not in problem
