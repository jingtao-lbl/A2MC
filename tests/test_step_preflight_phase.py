"""The step preflight's phase block, and the parity of every phase-to-skill map with the log checker's.

visibility: public

The phase block reads a phase stem, lists the skills that phase's log commit will require (from
`tools/check_calibration_log_conformance.py`), marks each against the session's newest compaction,
and for Phase 3 names the earlier-work search. The parity test fails when any copy of the
phase-to-skill map disagrees with the log checker's, which is the one source the preflight reads.
Fails on the old code: `step_preflight` had no phase block at all. Since v2.812 every kind of step also
marks its own skills (`load` in `KINDS`, the case's model filled in for a job), listing none twice
beside a phase stem's block; those tests fail on the code before v2.812.

Run: ~/a2mc_env/bin/python -m pytest tests/test_step_preflight_phase.py
Author: Jing Tao with Claude on Perlmutter
"""
import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import check_calibration_log_conformance as C  # noqa: E402
import check_skill_claims as csc  # noqa: E402
import step_preflight as sp  # noqa: E402

STEM3 = "20261128j_phase3_diagnosis_r01_c08_iter02_r1_c08_diagnosis_iteration_2_x"


def test_a_phase_stem_is_read_and_a_free_stem_is_not():
    assert sp.phase_of(STEM3) == (3, "diagnosis")
    assert sp.phase_of(STEM3 + ".md") == (3, "diagnosis")
    assert sp.phase_of("20261128l_phase5_testing_r01_c08_r1_c08_x") == (5, "testing")
    assert sp.phase_of("20261128m_Self_Review_Skills_Reloaded_Late") is None
    assert sp.phase_of("<stem>") is None


def test_the_required_skills_follow_the_log_checker():
    assert sp.phase_skills(3) == ["calibration-log", "phase3-diagnosis", "query-knowledge-base", "plotting"]
    assert "query-knowledge-base" not in sp.phase_skills(5)
    assert "phase5-testing" in sp.phase_skills(5)


def test_each_skill_is_marked_against_the_newest_compaction(monkeypatch):
    monkeypatch.setattr(csc, "invoked_skills",
                        lambda: ({"a": "d", "b": "d"}, {"a": 10, "b": 900}, 500, 1))
    st = sp.skill_states(["a", "b", "c"])
    assert st["a"].startswith("STALE") and st["b"].startswith("loaded") and st["c"].startswith("NOT INVOKED")
    monkeypatch.setattr(csc, "invoked_skills", lambda: ({}, {}, -1, 0))
    assert sp.skill_states(["a"])["a"].startswith("unknown")


def test_phase_3_names_the_earlier_work_search_and_a_free_stem_adds_nothing(monkeypatch):
    monkeypatch.setattr(csc, "invoked_skills", lambda: ({}, {}, -1, 1))
    lines = sp.phase_block(REPO / "use_cases" / "EcoSIM_Kougarok", STEM3)
    text = "\n".join(lines)
    assert "phase3-diagnosis: NOT INVOKED" in text
    assert "tools/prior_art.py" in text and "--site EcoSIM_Kougarok" in text
    assert "MODEL_BUILDS.md" not in text       # the page is read at case creation and a new round, not mid-round
    assert sp.phase_block(REPO / "use_cases" / "EcoSIM_Kougarok", "20261128m_Self_Review_x") == []
    five = "\n".join(sp.phase_block(REPO / "use_cases" / "EcoSIM_Kougarok", "20261128l_phase5_testing_r01_c08_x"))
    assert "MODEL_BUILDS.md" not in five and "phase5-testing" in five


def test_every_kind_marks_its_own_skills_against_the_newest_compaction(monkeypatch):
    # Fails on the code before v2.812: the preflight marked skills only inside a phase stem's block.
    monkeypatch.setattr(csc, "invoked_skills", lambda: (
        {"calibration-discipline": "d", "self-evals": "d", "calibration-log": "d"},
        {"calibration-discipline": 900, "self-evals": 900, "calibration-log": 10}, 500, 1))
    case = REPO / "use_cases" / "Ecosys_PointReyes"
    text = "\n".join(sp.load_block("self-review", case, "20261201k_Self_Review_x"))
    assert "calibration-log: STALE" in text
    assert "self-evals: loaded" in text and "calibration-discipline: loaded" in text
    out = sp.render("self-review", case, "20261201k_Self_Review_x")
    assert "calibration-log: STALE" in out


def test_a_phase_stem_does_not_list_a_skill_twice():
    case = REPO / "use_cases" / "Ecosys_PointReyes"
    assert sp.kind_skills("log", case, STEM3) == []          # the phase block already names calibration-log
    assert sp.kind_skills("log", case, "20261201k_Self_Review_x") == ["calibration-log"]


def test_a_job_names_the_cases_own_model_run_skill():
    assert sp.kind_skills("job", REPO / "use_cases" / "Ecosys_PointReyes") == ["ecosys-run-workflow", "arm-hpc-monitoring"]
    assert sp.kind_skills("job", REPO / "use_cases" / "EcoSIM_Kougarok")[0] == "ecosim-run-workflow"


def test_every_kind_loads_only_skills_that_exist():
    for kind, spec in sp.KINDS.items():
        for s in spec.get("load", []):
            if "{model}" not in s:
                assert (REPO / ".claude" / "skills" / s / "SKILL.md").is_file(), (kind, s)


def test_every_phase_to_skill_map_agrees_with_the_log_checkers():
    import check_skill_registry as R
    import check_workflow_state_offline as W
    src = C._PHASE_SKILL                                   # {number: skill}, the one source
    assert R._PHASE_SKILLS == {s: n for n, s in src.items()}
    assert {W._PHASE_NUM[name]: s for name, s in W.PHASE_SKILL.items()} == src
    spec = importlib.util.spec_from_file_location(
        "write_gate", str(REPO / ".claude" / "hooks" / "require-read-and-skill-before-write.py"))
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    log_row = [row for row in gate.GOVERNED if "calibration log" in row[2]][0]
    assert set(src.values()) <= set(log_row[1])
    assert getattr(gate, "PHASE_SKILL", src) == src
