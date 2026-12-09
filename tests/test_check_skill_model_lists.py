"""A skill naming one adapter's run skill must name every adapter's, or none.

visibility: public

Run:  ~/a2mc_env/bin/python -m pytest tests/test_check_skill_model_lists.py -v

Author: Jing Tao with Claude on Perlmutter
"""
import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("check_skill_model_lists", REPO / "tools/check_skill_model_lists.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def _tree(tmp_path, skills, models=("alpha", "beta", "gamma")):
    for m in models:
        (tmp_path / "models" / m).mkdir(parents=True)
        (tmp_path / "models" / m / "spec.py").write_text(f'display_name="{m.upper()}"\n')
        d = tmp_path / ".claude/skills" / f"{m}-run-workflow"
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text("---\nname: x\n---\nbody\n")
    for name, text in skills.items():
        d = tmp_path / ".claude/skills" / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "SKILL.md").write_text("---\nname: %s\n---\n%s\n" % (name, text))
    return tmp_path


def test_a_skill_naming_two_of_three_run_skills_fails(tmp_path):
    root = _tree(tmp_path, {"router": "use `alpha-run-workflow` or `beta-run-workflow`"})
    _, failures, _ = mod.check(root)
    assert failures == [("router", ["alpha", "beta"], ["gamma"])]


def test_a_skill_naming_one_run_skill_fails(tmp_path):
    root = _tree(tmp_path, {"router": "see `alpha-run-workflow`"})
    assert mod.check(root)[1] == [("router", ["alpha"], ["beta", "gamma"])]


def test_naming_all_or_none_passes(tmp_path):
    root = _tree(tmp_path, {"all": "`alpha-run-workflow` `beta-run-workflow` `gamma-run-workflow`",
                            "none": "the model's run skill"})
    assert mod.check(root)[1] == []


def test_the_changelog_is_not_read(tmp_path):
    root = _tree(tmp_path, {"hist": "the model's run skill\n\n## Changelog\n\n- named `alpha-run-workflow` once"})
    assert mod.check(root)[1] == []


def test_a_model_without_a_run_skill_is_not_required(tmp_path):
    root = _tree(tmp_path, {"router": "`alpha-run-workflow` `beta-run-workflow` `gamma-run-workflow`"})
    (root / "models/delta").mkdir()
    (root / "models/delta/spec.py").write_text('display_name="DELTA"\n')
    models, failures, _ = mod.check(root)
    assert "delta" not in models and failures == []


def test_a_run_skill_and_a_model_scoped_skill_are_exempt(tmp_path):
    root = _tree(tmp_path, {"alpha-run-workflow": "the counterpart of `beta-run-workflow`"})
    assert mod.check(root)[1] == []


def test_the_advisory_reports_a_line_naming_all_but_one_model(tmp_path):
    root = _tree(tmp_path, {"prose": "adapter models (ALPHA, BETA) do this\nALPHA, BETA and GAMMA do that\nALPHABET is not a model"})
    _, failures, notes = mod.check(root, lists=True)
    assert failures == [] and notes == [("prose", 4, "GAMMA")]


REAL_NAMES = {"ecosim": "EcoSIM", "ecosys": "Ecosys", "dvmdostem": "DVM-DOS-TEM"}


def _named_tree(tmp_path, text):
    """Three models whose display names differ from their folder names, as this repository's do."""
    for m, display in REAL_NAMES.items():
        (tmp_path / "models" / m).mkdir(parents=True)
        (tmp_path / "models" / m / "spec.py").write_text(f'display_name="{display}"\n')
        d = tmp_path / ".claude/skills" / f"{m}-run-workflow"
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text("---\nname: x\n---\nbody\n")
    d = tmp_path / ".claude/skills" / "prose"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text("---\nname: prose\n---\n%s\n" % text)
    return tmp_path


def test_a_model_written_in_another_case_counts(tmp_path):
    """The repository writes "ecosys" where the spec says `Ecosys`; that line names every model
    (dev log 20261209h)."""
    _, _, notes = mod.check(_named_tree(tmp_path, "EcoSIM, DVM-DOS-TEM and ecosys do that"), lists=True)
    assert notes == []


def test_a_line_of_run_skills_counts_each_model_by_its_folder_name(tmp_path):
    """DVM-DOS-TEM's display name is not its folder name, so a display-name match alone would read
    this line as missing it."""
    text = "use `ecosim-run-workflow`, `ecosys-run-workflow` or `dvmdostem-run-workflow`"
    _, failures, notes = mod.check(_named_tree(tmp_path, text), lists=True)
    assert failures == [] and notes == []


def test_a_line_leaving_one_model_out_is_still_reported(tmp_path):
    """POSITIVE CONTROL: the advisory still fires on the list it exists to find."""
    _, _, notes = mod.check(_named_tree(tmp_path, "EcoSIM and DVM-DOS-TEM do that"), lists=True)
    assert notes == [("prose", 4, "Ecosys")]


def test_a_name_inside_a_longer_word_does_not_count(tmp_path):
    _, _, notes = mod.check(_named_tree(tmp_path, "EcoSIM and DVM-DOS-TEM model ecosystems"), lists=True)
    assert notes == [("prose", 4, "Ecosys")]


def test_the_eight_calibration_skills_of_this_repository_pass():
    only = {"phase0-design", "phase1-exploration", "phase4-hypothesis", "phase5-testing", "phase6-refinement",
            "restart-adapter-ensemble", "calibration-discipline", "query-knowledge-base"}
    assert mod.check(REPO, only)[1] == []
