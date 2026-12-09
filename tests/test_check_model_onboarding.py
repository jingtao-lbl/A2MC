"""tools/check_model_onboarding.py: a model is onboarded when its first case's test run produced its run skill, template and proven build guide.

visibility: public

Each row is shown to FAIL when its artifact is missing, on a synthetic model, and the real models
are held to what this repository says about them: EcoSIM, PFLOTRAN, ATS and DVM-DOS-TEM finished.
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import check_model_onboarding as cmo  # noqa: E402


def rows(key, root=ROOT):
    return {label: (status, detail) for status, label, detail in cmo.model_rows(key, str(root))}


def finished_model(tmp):
    """A synthetic model with every artifact in place."""
    m = tmp / "models" / "newmod"
    m.mkdir(parents=True)
    (m / "__init__.py").write_text("register_model(object())\n")
    (m / "spec.py").write_text('display_name="Newmod"\n')
    (m / "BUILD.md").write_text("# build\n\n## After the build: running Newmod\n\n"
                                "**Proven by a test run:** 2026-10-20, a V0 gate.\n")
    s = tmp / ".claude" / "skills" / "newmod-run-workflow"
    s.mkdir(parents=True)
    (s / "SKILL.md").write_text("---\nname: newmod-run-workflow\n---\n")
    t = tmp / "use_cases" / "Newmod_template"
    (t / "config").mkdir(parents=True)
    (t / "case_template").mkdir()
    (t / "case_template" / "run.in").write_text("x\n")
    (t / "config" / "newmod_template_config.sh").write_text(
        'export A2MC_NEWMOD_DECK="${A2MC_USE_CASE_DIR}/case_template/run.in"\n')
    import model_script_set as mss               # the per-model script set, each named by the run skill
    names = []
    for key in mss.KEYS:
        f = tmp / mss.pattern_path(key, "newmod")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text('"""One line."""\n')
        names.append(f.name)
    (s / "SKILL.md").write_text("---\nname: newmod-run-workflow\n---\n" + " ".join(names) + "\n")
    (tmp / "rag").mkdir()
    (tmp / "rag" / "milestones.json").write_text(json.dumps({"milestones": {
        "newmod-abc12345": {"knowledge_base_dir": "docs/newmod-knowledge-base"},
        "newmod-0ld00000": {"knowledge_base_dir": "docs/newmod-knowledge-base", "legacy": True}}}))
    page = tmp / "docs/newmod-knowledge-base/graph_html/newmod-abc12345_knowledge_graph.html"
    page.parent.mkdir(parents=True)
    page.write_text("<html></html>\n")
    return tmp


def test_a_finished_synthetic_model_passes_every_row(tmp_path):
    r = rows("newmod", finished_model(tmp_path))
    assert all(s == cmo.PASS for s, _ in r.values()), r


def test_each_row_fails_without_its_artifact(tmp_path):
    root = finished_model(tmp_path)
    build = root / "models/newmod/BUILD.md"
    build.write_text("# build\n")
    r = rows("newmod", root)
    assert r["proving run"][0] == cmo.FAIL and r["build guide run section"][0] == cmo.FAIL
    shutil.rmtree(root / ".claude/skills/newmod-run-workflow")
    assert rows("newmod", root)["run skill"][0] == cmo.FAIL
    (root / "use_cases/Newmod_template/case_template/run.in").unlink()
    assert "does not ship" in rows("newmod", root)["case template"][1]
    shutil.rmtree(root / "use_cases/Newmod_template")
    r = rows("newmod", root)
    assert r["case template"][0] == cmo.FAIL and r["model config in TEMPLATE"][0] == cmo.FAIL


def test_a_completed_test_run_says_steps_15_to_17_are_due(tmp_path):
    root = finished_model(tmp_path)
    (root / "models/newmod/BUILD.md").write_text("# build\n")
    assert "waits on the first case's test run" in rows("newmod", root)["proving run"][1]
    led = root / "use_cases/Newmod_Site/memory"
    led.mkdir(parents=True)
    (led / "run_records_r01.json").write_text(json.dumps({"records": [{"status": "submitted"}]}))
    assert "waits on" in rows("newmod", root)["proving run"][1], "only the model's verdict counts"
    (led / "run_records_r01.json").write_text(json.dumps({"records": [{"status": "completed"}]}))
    assert "steps 15-17 are due" in rows("newmod", root)["proving run"][1]


def test_the_run_skill_is_found_by_name_and_fates_keeps_its_exception(tmp_path):
    root = finished_model(tmp_path)
    assert cmo.run_skill_for_case("Newmod_Site", str(root)) == ("newmod", "newmod-run-workflow", True)
    shutil.rmtree(root / ".claude/skills/newmod-run-workflow")
    assert cmo.run_skill_for_case("Newmod_Site", str(root)) == ("newmod", None, True)
    assert cmo.run_skill_for_case("Unknown_Site", str(root)) == (None, None, False)
    assert cmo.run_skill_for_case("ELM-FATES_Kougarok") == ("fates", "offline-testing-workflow", False)


def test_the_knowledge_graph_page_is_required_for_each_current_profile(tmp_path):
    root = finished_model(tmp_path)
    assert rows("newmod", root)["knowledge-graph page"][0] == cmo.PASS      # the legacy profile has no page and is not asked
    (root / "docs/newmod-knowledge-base/graph_html/newmod-abc12345_knowledge_graph.html").unlink()
    status, detail = rows("newmod", root)["knowledge-graph page"]
    assert status == cmo.FAIL and "render_kg_html.py --profile newmod-abc12345" in detail
    (root / "rag" / "milestones.json").write_text(json.dumps({"milestones": {"other-1": {}}}))
    status, detail = rows("newmod", root)["knowledge-graph page"]
    assert status == cmo.FAIL and "no current profile" in detail


def test_this_repository_says_ecosim_pflotran_ats_and_dvmdostem_are_finished():
    for key in ("ecosim", "pflotran", "ats", "dvmdostem"):
        bad = {k: v for k, v in rows(key).items() if v[0] == cmo.FAIL}    # an INFO row is advisory
        assert not bad, (key, bad)
