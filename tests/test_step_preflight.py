"""tools/step_preflight.py: a step's definition of done, and the case's past mistakes in steps like it.

visibility: public

The counting rule is what makes the case history trustworthy: a finding is a class tag in a table row
or a list item, while the class legend, a summary row keyed on a class and a prose sentence naming a
class are not findings. Each test names what would make it fail.
"""
import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools import step_preflight as preflight  # noqa: E402

LOG = """# Self-review

**Classes used:**
- `uncaptioned-figure`: a figure without its caption
- `stated-from-recall`: a number from memory

| # | findings | fix |
|---|---|---|
| 1 | two figures uncaptioned (`uncaptioned-figure`), a run time from memory (`stated-from-recall`) | fixed |
| 2 | another (`uncaptioned-figure`) | fixed |

- a scan outside scope (`scope-not-applied`)

| class | firings | repeat? |
|---|---|---|
| `uncaptioned-figure` | 1, 2 | yes |

`stated-from-recall` has no mechanism, said in prose.
"""


def _case(tmp_path, text=LOG):
    case = tmp_path / "use_cases" / "Model_Case"
    (case / "memory" / "logs").mkdir(parents=True)
    (case / "memory" / "logs" / "20261023a_Self_Review_Test.md").write_text(text)
    return case


def test_past_mistakes_counts_findings_only(tmp_path):
    counts = preflight.past_mistakes(_case(tmp_path))
    assert counts == {"uncaptioned-figure": 2, "stated-from-recall": 1, "scope-not-applied": 1}


def test_a_class_outside_the_vocabulary_is_not_counted(tmp_path):
    counts = preflight.past_mistakes(_case(tmp_path, "| 1 | something (`made-up-class`) | x |\n"))
    assert counts == {}


def test_render_carries_the_procedure_and_the_case_history(tmp_path, monkeypatch):
    case = _case(tmp_path)
    monkeypatch.setattr(preflight, "case_templates", lambda *a: [])
    monkeypatch.setattr(preflight, "governing_checks", lambda *a: [])
    monkeypatch.setattr(preflight, "bound_memories", lambda *a: [])
    out = preflight.render("figure", case, "20261023b_x")
    assert "Definition of done:" in out and "save_figure" in out
    assert "uncaptioned-figure, 2 finding(s)" in out and "stated-from-recall, 1 finding(s)" in out
    assert "scope-not-applied 1" in out                                  # listed under other kinds


def test_render_says_when_the_case_has_no_self_review_log(tmp_path, monkeypatch):
    case = tmp_path / "use_cases" / "Empty_Case"
    (case / "memory" / "logs").mkdir(parents=True)
    for f in ("case_templates", "governing_checks", "bound_memories"):
        monkeypatch.setattr(preflight, f, lambda *a: [])
    assert "no self-review log yet" in preflight.render("job", case)


def test_every_kind_names_only_known_classes():
    for kind, spec in preflight.KINDS.items():
        assert set(spec["classes"]) <= set(preflight.CLASSES), kind


def test_the_skill_points_at_this_vocabulary_rather_than_copying_it():
    text = (REPO / ".claude/skills/calibration-discipline/SKILL.md").read_text()
    assert "tools/step_preflight.py" in text


def _hook():
    sys.path.insert(0, str(REPO / "tools"))
    spec = importlib.util.spec_from_file_location("rgc", REPO / ".claude/hooks/remind-governing-checks.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_edit_hook_names_the_preflight_for_the_first_file_of_a_new_stem(tmp_path, monkeypatch):
    hook = _hook()
    case = _case(tmp_path)
    monkeypatch.setattr(hook, "ROOT", str(tmp_path))
    lines = hook.preflight_lines("use_cases/Model_Case/memory/phase_results/20261023b_new/plot_x.py")
    assert "tools/step_preflight.py --kind figure" in lines[0]
    assert "uncaptioned-figure (2)" in lines[1]
    (case / "memory" / "phase_results" / "20261023b_new").mkdir(parents=True)
    assert hook.preflight_lines("use_cases/Model_Case/memory/phase_results/20261023b_new/plot_x.py") == []
