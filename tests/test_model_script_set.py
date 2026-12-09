"""Tests for the per-model script set, its onboarding rows and the scripts the scaffold writes.

visibility: public

`tools/model_script_set.py` is the one list of the scripts every onboarded model has. The tests
build a synthetic model in a temporary root and ask that each way a capability can be missing is a
failed row: the file absent, a scaffold not yet adapted, a script no skill names, a declaration
with no reason or a wrong key. They ask that the scaffold (`scripts/init_adapter.py`) writes
scripts that compile, keeps an existing file, and that the shared smoke entry finds a scaffolded
script without a table. The repository's three models are checked as they are.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_model_script_set.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import json
import py_compile
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO))

import check_model_onboarding as cmo  # noqa: E402
import model_script_set as mss  # noqa: E402
from scripts import init_adapter  # noqa: E402
from scripts import run_smoke_ensemble as smoke  # noqa: E402


@pytest.fixture()
def root(tmp_path):
    """A model `newmod` with its whole script set, every script named by its run skill, and one case."""
    m = tmp_path / "models" / "newmod"
    m.mkdir(parents=True)
    (m / "__init__.py").write_text("register_model(object())\n")
    (m / "spec.py").write_text('display_name = "Newmod"\n')
    names = []
    for key in mss.KEYS:
        f = tmp_path / mss.pattern_path(key, "newmod")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text('"""One line."""\n')
        names.append(f.name)
    s = tmp_path / ".claude" / "skills" / "newmod-run-workflow"
    s.mkdir(parents=True)
    (s / "SKILL.md").write_text("---\nname: newmod-run-workflow\n---\nRun " + ", ".join(names) + ".\n")
    (tmp_path / "use_cases" / "Newmod_Riverbend").mkdir(parents=True)
    (tmp_path / "use_cases" / "Newmod_template").mkdir()
    return tmp_path


def rows(root):
    return {label: (status, detail) for status, label, detail in mss.model_rows("newmod", str(root))}


def row(root, key):
    label = "script: " + next(r[1] for r in mss.SCRIPT_SET if r[0] == key)
    return rows(root)[label]


def test_a_model_with_its_whole_set_passes_every_row(root):
    r = rows(root)
    assert len(r) == len(mss.SCRIPT_SET) and all(s == mss.PASS for s, _ in r.values()), r


@pytest.mark.parametrize("key", mss.KEYS)
def test_each_capability_fails_when_its_file_is_absent(root, key):
    (root / mss.pattern_path(key, "newmod")).unlink()
    status, detail = row(root, key)
    assert status == mss.FAIL and "absent" in detail and "script_set.json" in detail
    others = [s for label, (s, _) in rows(root).items() if s == mss.FAIL]
    assert len(others) == 1                                  # only that row


def test_a_missing_scaffoldable_script_names_the_scaffold_and_another_the_sibling(root):
    (root / mss.pattern_path("smoke", "newmod")).unlink()
    assert "--scripts-only" in row(root, "smoke")[1]
    (root / mss.pattern_path("worklist", "newmod")).unlink()
    assert "copy from" in row(root, "worklist")[1] and "--scripts-only" not in row(root, "worklist")[1]


def test_a_scaffold_not_yet_adapted_fails(root):
    f = root / mss.pattern_path("wiki_validator", "newmod")
    f.write_text('"""One line."""\n# SCAFFOLD-TODO: write the names check\n')
    status, detail = row(root, "wiki_validator")
    assert status == mss.FAIL and "not yet adapted" in detail and "names check" in detail


def test_a_script_no_skill_body_names_fails_and_a_changelog_mention_does_not_count(root):
    skill = root / ".claude/skills/newmod-run-workflow/SKILL.md"
    name = Path(mss.pattern_path("worklist", "newmod")).name
    skill.write_text(skill.read_text().replace(name, "") + "\n## Changelog\n- added " + name + "\n")
    status, detail = row(root, "worklist")
    assert status == mss.FAIL and "named by no skill" in detail
    assert row(root, "e2e_test")[0] == mss.PASS             # a test needs no skill
    skill.write_text(skill.read_text().replace("\n## Changelog", " " + name + "\n## Changelog"))
    assert row(root, "worklist")[0] == mss.PASS


def test_a_declaration_needs_a_reason_and_may_name_another_file(root):
    decl = root / "models/newmod" / mss.EXCEPTIONS_FILE
    (root / mss.pattern_path("trajectory_extractor", "newmod")).unlink()
    decl.write_text(json.dumps({"trajectory_extractor": {"not_needed": "no"}}))
    assert row(root, "trajectory_extractor")[0] == mss.FAIL
    decl.write_text(json.dumps({"trajectory_extractor": {
        "not_needed": "every target of this model is a scalar the run writes once"}}))
    status, detail = row(root, "trajectory_extractor")
    assert status == mss.PASS and detail.startswith("not needed: every target")

    (root / mss.pattern_path("worklist", "newmod")).rename(root / "scripts/newmod_todo.py")
    decl.write_text(json.dumps({"worklist": {"path": "scripts/newmod_todo.py"},
                                "trajectory_extractor": {"not_needed": "x" * 25}}))
    assert row(root, "worklist")[0] == mss.FAIL             # the run skill names the old file name
    skill = root / ".claude/skills/newmod-run-workflow/SKILL.md"
    skill.write_text(skill.read_text() + "newmod_todo.py\n")
    assert row(root, "worklist") == (mss.PASS, "scripts/newmod_todo.py")
    decl.write_text(json.dumps({"worklist": {"path": "scripts/not_there.py"}}))
    assert row(root, "worklist")[0] == mss.FAIL


def test_a_bad_declarations_file_is_a_failed_row(root):
    decl = root / "models/newmod" / mss.EXCEPTIONS_FILE
    decl.write_text(json.dumps({"no_such_capability": {"not_needed": "x" * 30}}))
    assert rows(root)["script set declarations"][0] == mss.FAIL
    decl.write_text("{not json")
    assert rows(root)["script set declarations"][0] == mss.FAIL


def test_an_option_default_naming_a_case_is_reported_and_never_fails(root):
    f = root / mss.pattern_path("worklist", "newmod")
    f.write_text('"""One line."""\nap.add_argument("--prefix", default="Riverbend_case")\n'
                 '# default Riverbend in a comment\nx = "Riverbend"\n')
    status, detail = rows(root)["case names in script defaults"]
    assert status == mss.INFO and "newmod_worklist.py:2 (Riverbend)" in detail and "1 option" in detail
    assert row(root, "worklist")[0] == mss.PASS
    f.write_text('"""One line."""\nap.add_argument("--prefix", default=None)\n')
    assert "case names in script defaults" not in rows(root)


def test_the_onboarding_check_carries_the_script_rows(root):
    (root / mss.pattern_path("case_evaluator", "newmod")).unlink()
    got = {label: status for status, label, _ in cmo.model_rows("newmod", str(root))}
    assert got["script: one case's score from the command line"] == cmo.FAIL
    assert got["script: cases still to run"] == cmo.PASS and "run skill" in got
    assert not any(l.startswith("script:") for _, l, _ in cmo.model_rows("fates", str(root)))


def test_the_list_names_every_capability_once():
    t = mss.table()
    for _key, label, pat, _step, _core in mss.SCRIPT_SET:
        assert t.count(pat.replace("{m}", "<m>")) == 1 and label in t
    assert len(set(mss.KEYS)) == len(mss.KEYS)


def test_the_onboarding_skill_carries_the_list_as_it_is():
    """`onboard-model` shows the table; it is the module's, not a second list."""
    skill = (REPO / ".claude/skills/onboard-model/SKILL.md").read_text()
    assert mss.table() in skill


# --------------------------------------------------------------------------------- the scaffold

def test_the_scaffold_writes_scripts_that_compile_and_keeps_an_existing_one(tmp_path):
    (tmp_path / "models" / "newmod").mkdir(parents=True)
    (tmp_path / "models" / "newmod" / "spec.py").write_text('display_name = "NewMod"\n')
    keep = tmp_path / "tools" / "newmod_evaluate_case.py"
    keep.parent.mkdir()
    keep.write_text("# mine\n")
    assert len(init_adapter.scaffold_model_scripts("newmod", dry_run=True, root=tmp_path)) == 3
    assert not (tmp_path / "scripts").exists()                # a dry run writes nothing
    written = init_adapter.scaffold_model_scripts("newmod", root=tmp_path)
    assert sorted(p.relative_to(tmp_path).as_posix() for p in written) == [
        "scripts/repin_newmod_wiki.py", "scripts/run_newmod_smoke_ensemble.py", "tools/validate_newmod_wiki.py"]
    assert keep.read_text() == "# mine\n"
    for p in written:
        text = p.read_text()
        assert "{{" not in text and "NewMod" in text and "visibility: public" in text
        py_compile.compile(str(p), doraise=True)
    assert init_adapter.scaffold_model_scripts("newmod", root=tmp_path) == []      # a second run writes nothing
    assert [p.name for p in written if mss.MARKER in p.read_text()] == ["validate_newmod_wiki.py"]


def test_every_scaffold_template_is_a_capability_the_set_says_is_scaffolded():
    scaffolded = {pat for _k, _l, pat, _s, core in mss.SCRIPT_SET if core}
    assert set(init_adapter.SCRIPT_SCAFFOLDS.values()) == scaffolded
    for tmpl in init_adapter.SCRIPT_SCAFFOLDS:
        assert (init_adapter.SCRIPT_TEMPLATES / tmpl).is_file()
    for _k, _l, _pat, _s, core in mss.SCRIPT_SET:
        assert core is None or (REPO / core).is_file()


def test_the_evaluator_scaffold_compiles_and_scores_through_the_shared_scorer(tmp_path, monkeypatch):
    (tmp_path / "models" / "newmod").mkdir(parents=True)
    init_adapter.scaffold_model_scripts("newmod", root=tmp_path)
    f = tmp_path / "tools" / "newmod_evaluate_case.py"
    py_compile.compile(str(f), doraise=True)
    import importlib.util
    spec = importlib.util.spec_from_file_location("newmod_evaluate_case", f)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    seen = {}

    def fake(case, targets, backend, method, aggregation):
        seen.update(case=case, targets=targets, backend=backend)
        return 0.5, {"a": 0.5}, {"a": 1.5}
    monkeypatch.setattr(mod, "evaluate_model_case", fake)
    t = tmp_path / "targets.yaml"
    t.write_text("cost_config: {error_method: relative_error, aggregation_method: rmsre}\n"
                 "targets:\n  a: {variable: V, observed: 1.0, reduce: mean, extra_field: 7}\n"
                 "  noted: {observed: 2.0}\n")
    targets = mod.targets_from_yaml(t)
    assert targets == [{"variable": "V", "observed": 1.0, "reduce": "mean", "extra_field": 7, "name": "a"}]
    assert mod.evaluate_newmod_case(tmp_path, targets, backend="B") == (0.5, {"a": 0.5}, {"a": 1.5})
    assert seen["backend"] == "B" and seen["targets"][0]["extra_field"] == 7
    monkeypatch.setattr(mod, "_backend", lambda: "B")
    assert mod._cli([str(tmp_path), "--targets", str(t)]) == 0
    assert mod._cli([str(tmp_path / "nowhere"), "--targets", str(t)]) == 1


def test_the_shared_smoke_entry_finds_a_models_script_by_its_file(tmp_path, monkeypatch):
    (tmp_path / "models" / "newmod").mkdir(parents=True)
    init_adapter.scaffold_model_scripts("newmod", root=tmp_path)
    (tmp_path / "scripts" / "run_older_smoke_ensemble.py").write_text("# its own way, not the shared core\n")
    monkeypatch.setattr(smoke, "REPO", tmp_path)
    assert smoke.own_smoke_script("newmod") == "run_newmod_smoke_ensemble"
    assert smoke.own_smoke_script("older") is None and smoke.own_smoke_script("absent") is None
    assert smoke.own_smoke_script("../x") is None
    assert smoke.model_scripts() == {"newmod": "run_newmod_smoke_ensemble"}
    assert smoke._own_script(["--model", "newmod", "--dry-run"]) == ("run_newmod_smoke_ensemble", ["--dry-run"])


def test_the_adapter_scaffold_keeps_the_concept_names_takes_a_display_name_and_a_dry_run_records_nothing(tmp_path, monkeypatch):
    """Three defects met on the scaffold's first use for a real model: the name rewrite turned the
    RUNTEMPLATE concept into RUN<MODEL>, the display name could not be given, and a dry run made
    the real run skip the scaffold."""
    import shutil
    monkeypatch.setattr(init_adapter, "REPO_ROOT", tmp_path)
    shutil.copytree(REPO / "models" / "_template", tmp_path / "models" / "_template",
                    ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setattr(init_adapter, "TEMPLATE_PATH", tmp_path / "models" / "_template")
    state = init_adapter.State(model="newmod")
    init_adapter.step_1_scaffold(state, "newmod", dry_run=True)
    assert not (tmp_path / "models" / "newmod").exists() and state.get(1).status == "pending"
    init_adapter.step_1_scaffold(state, "newmod", display_name="NEW-MOD")
    spec = (tmp_path / "models" / "newmod" / "spec.py").read_text()
    assert '"RUNTEMPLATE": "A2MC_NEWMOD_RUNTEMPLATE"' in spec and "RUNNEWMOD" not in spec
    assert 'display_name="NEW-MOD"' in spec and state.get(1).status == "completed"
    assert init_adapter.rewrite_names("TEMPLATE Template _template RUNTEMPLATE", "ab") == "AB Ab ab RUNTEMPLATE"
    written = init_adapter.scaffold_model_scripts("newmod", root=tmp_path, display_name="NEW-MOD")
    assert all("NEW-MOD" in p.read_text() and "Newmod" not in p.read_text() for p in written)


# ------------------------------------------------------------------------------ this repository

@pytest.mark.parametrize("model", ["ecosim", "pflotran", "ats"])
def test_this_repositorys_models_have_their_whole_set(model):
    bad = [(label, detail) for status, label, detail in mss.model_rows(model) if status == mss.FAIL]
    assert not bad, bad
