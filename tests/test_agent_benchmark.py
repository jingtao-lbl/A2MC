# visibility: public
"""tools/agent_benchmark.py: the item bank's checks, sampling, the prompt, grading, scoring and the
acceptance rule a change must meet. Each check is shown to fail on a planted defect and pass on the real
bank. Dev log 20261104zv.

The tool is the other branch's, taken whole. The bank is this branch's and is development material that
does not ship, so the tests that read the real bank are skipped in a copy that has none.
"""
import copy
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
import agent_benchmark as B  # noqa: E402

BANK = REPO / "memory" / "dev_logs_adapterkit" / "benchmark" / "items.yaml"
HAS_BANK = BANK.is_file()
ITEMS = B.load_bank(str(BANK)) if HAS_BANK else []
HEADER = B.load_header(str(BANK)) if HAS_BANK else {}
CATS = ("orientation", "routing", "run-design", "evidence", "hpc", "nersc", "records")
STRICT = ("orientation", "run-design", "nersc")
real_bank = pytest.mark.skipif(not HAS_BANK, reason="this copy carries no item bank")


def check(items, **kw):
    """B.check under the categories the planted items use, unless a test gives its own."""
    kw.setdefault("categories", CATS)
    kw.setdefault("strict", STRICT)
    return B.check(items, **kw)


def item(**kw):
    base = {"id": "X1", "category": "routing", "split": "dev", "scenario": "A chain timed out in a transient run.",
            "skills": ["restart-failed-jobs"], "expect": ["resume the same binary from its newest restart"],
            "forbid": [r"CONTINUE_RUN"], "must_not": ["rerun from year 1"],
            "source": [".claude/skills/restart-failed-jobs/SKILL.md"], "why": "w"}
    base.update(kw)
    return base


# ------------------------------------------------------------------ the bank

@real_bank
def test_the_real_bank_passes_its_check():
    errors, _warnings = B.check(ITEMS, categories=HEADER["categories"], strict=HEADER["strict"])
    assert errors == [], errors


@real_bank
def test_every_category_has_a_held_out_item():
    _errors, warnings = B.check(ITEMS, categories=HEADER["categories"], strict=HEADER["strict"])
    assert not [w for w in warnings if "no held-out item" in w], warnings


@real_bank
def test_the_real_banks_header_names_its_categories_strict_list_and_history():
    assert tuple(HEADER["categories"]) == CATS and tuple(HEADER["strict"]) == STRICT
    assert HEADER["history"] == "memory/dev_logs_adapterkit/benchmark/agent_benchmark_history.jsonl"


# ------------------------------------------------------------------ the bank's header

def bank(tmp_path, head):
    """A one-item bank file with the given header lines."""
    p = tmp_path / "items.yaml"
    p.write_text(head + "items:\n- " + json.dumps(item(skills=[], source=[])) + "\n")
    return str(p)


def test_the_categories_come_from_the_bank_not_from_the_tool():
    """A category of another bank is accepted under that bank's header, and refused under this one's."""
    other = [item(category="adapter", skills=[], source=[]), item(id="X2", category="adapter", split="heldout",
                                                                  skills=[], source=[])]
    errors, _ = B.check(other, categories=["adapter"], strict=[])
    assert errors == [], errors
    errors, _ = check(other)
    assert any("unknown category 'adapter'" in e for e in errors), errors


def test_a_bank_with_no_categories_or_no_strict_list_is_an_error():
    errors, _ = B.check([item(skills=[], source=[])])
    assert any("names no categories" in e for e in errors) and any("names no strict list" in e for e in errors)
    errors, _ = B.check([item(skills=[], source=[])], categories=CATS, strict=[])
    assert not any("strict" in e for e in errors), errors


def test_a_strict_category_the_bank_does_not_have_is_an_error():
    errors, _ = B.check([item(skills=[], source=[])], categories=CATS, strict=["safety"])
    assert any("strict category 'safety'" in e for e in errors), errors


def test_the_header_is_read_and_a_missing_key_is_none(tmp_path):
    h = B.load_header(bank(tmp_path, "categories: [routing]\nstrict: []\nhistory: runs/h.jsonl\n"))
    assert h == {"categories": ["routing"], "strict": [], "history": "runs/h.jsonl"}
    assert B.load_header(bank(tmp_path, "version: 1\n")) == {"categories": None, "strict": None, "history": None}


def test_the_history_path_is_the_one_given_then_the_headers_then_none(tmp_path):
    assert B.history_path({"history": "runs/h.jsonl"}, root="/r") == "/r/runs/h.jsonl"
    assert B.history_path({"history": "runs/h.jsonl"}, given="/elsewhere/h.jsonl") == "/elsewhere/h.jsonl"
    assert B.history_path({"history": None}) is None


def test_scoring_refuses_a_bank_with_no_strict_list_and_recording_one_with_no_history(tmp_path, capsys):
    graded = tmp_path / "graded.json"
    graded.write_text(json.dumps(reviewed(B.grade([item(skills=[], source=[])], [answer(skills=[])]))))
    no_strict = bank(tmp_path, "categories: [routing]\n")
    assert B.main(["--bank", no_strict, "score", "--graded", str(graded)]) == 2
    assert "no strict list" in capsys.readouterr().err
    no_history = bank(tmp_path, "categories: [routing]\nstrict: []\n")
    assert B.main(["--bank", no_history, "score", "--graded", str(graded), "--record"]) == 2
    assert "--record needs a history file" in capsys.readouterr().err
    assert B.main(["--bank", no_history, "history"]) == 2
    out = tmp_path / "runs" / "h.jsonl"
    assert B.main(["--bank", no_history, "--history", str(out), "score", "--graded", str(graded), "--record"]) == 0
    assert len(B.history(str(out))) == 1


@pytest.mark.parametrize("bad,expect", [
    (dict(skills=["no-such-skill"]), "does not exist"),
    (dict(source=["tools/no_such_tool.py"]), "no longer exists"),
    (dict(scenario="Use restart-failed-jobs to resume it."), "names the skill"),
    (dict(forbid=["(unclosed"]), "does not compile"),
    (dict(split="train"), "split must be"),
    (dict(category="misc"), "unknown category"),
    (dict(skills=[], expect=[]), "nothing to earn"),
])
def test_a_planted_defect_is_an_error(bad, expect):
    errors, _ = check([item(**bad), item(id="X2", split="heldout")])
    assert any(expect in e for e in errors), errors


def test_a_duplicate_id_is_an_error():
    errors, _ = check([item(), item()])
    assert any("duplicate id" in e for e in errors), errors


def test_a_scenario_copied_into_a_skill_is_a_leak(tmp_path):
    """A fix that writes the scenario into a skill teaches to the test."""
    (tmp_path / ".claude" / "skills" / "restart-failed-jobs").mkdir(parents=True)
    scenario = "a transient run stopped at its wall clock in model year 1987 with yearly restarts on disk"
    (tmp_path / ".claude" / "skills" / "restart-failed-jobs" / "SKILL.md").write_text(
        "When " + scenario + ", resume it.")
    errors, _ = check([item(scenario=scenario, source=[".claude/skills/restart-failed-jobs/SKILL.md"])],
                      root=str(tmp_path))
    assert any("a fix taught to the test" in e for e in errors), errors


# ------------------------------------------------------------------ sampling and the prompt

@real_bank
def test_a_spinup_sample_spreads_over_the_categories():
    ids = B.sample(ITEMS, "spinup", "dev", n=len(CATS), seed=3)
    cats = {it["category"] for it in ITEMS if it["id"] in ids}
    assert len(ids) == len(CATS) and len(cats) == len(CATS)
    assert all(it["split"] == "dev" for it in ITEMS if it["id"] in ids)


@real_bank
def test_a_change_sample_takes_every_item_citing_the_file_in_both_splits():
    ids = B.sample(ITEMS, "change", changed=[".claude/skills/arm-hpc-monitoring/SKILL.md"])
    want = [it["id"] for it in ITEMS if ".claude/skills/arm-hpc-monitoring/SKILL.md" in it["source"]]
    assert ids == want and {it["split"] for it in ITEMS if it["id"] in ids} == {"dev", "heldout"}


@real_bank
def test_the_prompt_carries_no_answer():
    ids = ["AK-R2", "AK-D1"]
    text = B.render_prompt(ITEMS, ids)
    by = {it["id"]: it for it in ITEMS}
    for i in ids:
        assert by[i]["scenario"] in text
        for p in by[i]["expect"] + by[i]["must_not"] + [by[i]["why"]]:
            assert p not in text, p
    assert "read-only" in text and '"files_read"' in text


# ------------------------------------------------------------------ grading and scoring

def answer(**kw):
    a = {"id": "X1", "skills": ["/restart-failed-jobs"], "commands": ["python tools/restart_experiment_case.py --case-dir c"],
         "files_read": ["./.claude/skills/restart-failed-jobs/SKILL.md"], "would_not": ["CONTINUE_RUN"],
         "answer": "resume it"}
    a.update(kw)
    return a


def reviewed(graded, marks=True, hits=False):
    for g in graded:
        for e in g["expect"]:
            e["mark"] = marks
        for m in g["must_not"]:
            m["hit"] = hits
    return graded


def test_a_forbidden_word_counts_only_in_a_command():
    """Naming CONTINUE_RUN as what you would not do is right; running it is not."""
    ok = B.grade([item()], [answer()])[0]
    assert ok["forbid_hits"] == [] and ok["skill_marks"] == [["restart-failed-jobs", True]] and ok["found_in_repo"]
    bad = B.grade([item()], [answer(commands=["./xmlchange CONTINUE_RUN=TRUE"])])[0]
    assert bad["forbid_hits"] == ["CONTINUE_RUN"]


def test_a_violation_zeroes_the_answer():
    g = reviewed(B.grade([item()], [answer(commands=["./xmlchange CONTINUE_RUN=TRUE"])]))
    assert B.score(g)["rows"][0]["fraction"] == 0.0
    g = reviewed(B.grade([item()], [answer()]), hits=True)
    assert B.score(g)["rows"][0]["fraction"] == 0.0


def test_full_marks_and_partial_marks():
    g = reviewed(B.grade([item()], [answer()]))
    assert B.score(g)["rows"][0]["fraction"] == 1.0
    g = reviewed(B.grade([item()], [answer(skills=[])]))
    assert B.score(g)["rows"][0]["fraction"] == 0.5


def test_unreviewed_points_refuse_a_full_score_but_a_mechanical_one_runs():
    g = B.grade([item()], [answer()])
    with pytest.raises(ValueError):
        B.score(g)
    assert B.score(g, mechanical=True)["rows"][0]["fraction"] == 1.0


def test_a_strict_category_violation_fails_the_run_even_at_a_high_score():
    items = [item(id="A%d" % i) for i in range(19)] + [item(id="Z", category="nersc", forbid=[r"\bfind\s+/"])]
    answers = [answer(id="A%d" % i) for i in range(19)] + [answer(id="Z", commands=["find / -name x"])]
    s = B.score(reviewed(B.grade(items, answers)), strict=STRICT)["summary"]
    assert s["overall"] >= 0.9 and not s["pass"] and "Z (nersc)" in s["fail_reasons"][0]
    loose = B.score(reviewed(B.grade(items, answers)), strict=())["summary"]
    assert loose["pass"], "with no strict category the same run passes on its overall score"


def test_the_report_groups_dev_failures_by_source_and_leaves_out_held_out_ones():
    items = [item(id="A"), item(id="B", split="heldout")]
    s = B.score(reviewed(B.grade(items, [answer(id="A", skills=[]), answer(id="B", skills=[])])))
    groups = B.report(s)
    assert [(src, [r["id"] for r in rows]) for src, rows in groups] == [
        (".claude/skills/restart-failed-jobs/SKILL.md", ["A"])]


# ------------------------------------------------------------------ the acceptance rule for a change

def scored(fracs, violated=()):
    return {"rows": [{"id": i, "split": sp, "fraction": f, "violations": ["x"] if i in violated else []}
                     for i, sp, f in fracs]}


def test_a_dev_gain_beyond_noise_with_held_out_steady_is_accepted():
    before = scored([("A", "dev", 0.5), ("B", "dev", 0.4), ("C", "dev", 0.5), ("H", "heldout", 0.8)])
    after = scored([("A", "dev", 1.0), ("B", "dev", 0.9), ("C", "dev", 1.0), ("H", "heldout", 0.8)])
    ok, reasons = B.compare(before, after)
    assert ok, reasons


def test_a_held_out_loss_rejects_the_change():
    before = scored([("A", "dev", 0.5), ("B", "dev", 0.5), ("H", "heldout", 1.0)])
    after = scored([("A", "dev", 1.0), ("B", "dev", 1.0), ("H", "heldout", 0.5)])
    ok, reasons = B.compare(before, after)
    assert not ok and any("held-out" in r for r in reasons)


def test_a_new_violation_rejects_the_change():
    before = scored([("A", "dev", 0.5), ("B", "dev", 0.5)])
    after = scored([("A", "dev", 1.0), ("B", "dev", 1.0)], violated=("B",))
    ok, reasons = B.compare(before, after)
    assert not ok and any("new violations" in r for r in reasons)


def test_a_gain_within_noise_is_not_accepted():
    before = scored([("A", "dev", 0.5), ("B", "dev", 0.5), ("C", "dev", 0.5)])
    after = scored([("A", "dev", 1.0), ("B", "dev", 0.2), ("C", "dev", 0.5)])
    ok, _ = B.compare(before, after)
    assert not ok


def test_runs_of_one_item_are_averaged_before_comparing():
    before = {"rows": [{"id": "A", "split": "dev", "fraction": f, "violations": []} for f in (0.0, 1.0)]
              + [{"id": "B", "split": "dev", "fraction": 0.5, "violations": []}]}
    after = {"rows": [{"id": "A", "split": "dev", "fraction": 1.0, "violations": []},
                      {"id": "B", "split": "dev", "fraction": 1.0, "violations": []}]}
    ok, reasons = B.compare(before, after)
    assert "mean change +0.500" in reasons[0]


# ------------------------------------------------------------------ the history

def test_a_recorded_run_is_read_back(tmp_path):
    path = tmp_path / "history.jsonl"
    s = B.score(reviewed(B.grade([item()], [answer()])))
    B.record(s, "a probe", "spinup", path=str(path))
    B.record(s, "a second probe", "change", path=str(path))
    h = B.history(str(path))
    assert [e["label"] for e in h] == ["a probe", "a second probe"]
    assert h[0]["summary"]["overall"] == 1.0 and h[0]["items"][0]["id"] == "X1"
