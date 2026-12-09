"""PhaseLogger's Phase-6 sections render every key a caller passes, and one string is one alternative.

`log_refinement` read a fixed vocabulary for its failed approaches, convergence assessment and
next-iteration strategy, and dropped every other key; `alternatives` given as one string was joined
one character per item. Each test below fails on that renderer. A caller using only the known keys
must get byte-identical output, which the last two tests pin against the old renderer's text.

visibility: public
Run: ~/a2mc_env/bin/python -m pytest tests/test_phase_logger_refinement_sections.py -q
Author: Jing Tao with Claude
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools.phase_logger import PhaseLogger  # noqa: E402


@pytest.fixture
def lg(tmp_path, monkeypatch):
    for v in ("A2MC_SITE_NAME", "A2MC_USE_CASE_DIR", "A2MC_AGENT_MODE"):
        monkeypatch.delenv(v, raising=False)
    return PhaseLogger(site_dir=str(tmp_path / "Model_Case"), site_name="Case")


def test_one_string_is_one_alternative(lg):
    out = lg._render_failed_approaches([dict(approach="A", why_failed="W", alternatives="base 478's set (V4)")])
    assert "- **Alternatives:** base 478's set (V4)\n" in out
    assert "b, a, s, e" not in out


def test_extra_failed_approach_keys_are_kept(lg):
    out = lg._render_failed_approaches([dict(approach="A", why_failed="W", severity="high")])
    assert "- **severity:** high" in out


def test_convergence_keys_outside_the_vocabulary_are_rendered(lg):
    out = lg._render_convergence({"converged": "no: 2 of 6 in band", "route": "rethink_6to3"})
    assert "- **converged:** no: 2 of 6 in band" in out
    assert "- **route:** rethink_6to3" in out
    assert "unknown" not in out


def test_strategy_keys_outside_the_vocabulary_are_rendered(lg):
    out = lg._render_next_strategy({"base": "377_exp_c07V4", "pathway_P1": "trace the N and P division"})
    assert "- **base:** 377_exp_c07V4" in out
    assert "- **pathway_P1:** trace the N and P division" in out


def test_known_convergence_keys_render_as_before(lg):
    ca = {"status": "iterate", "progress": "2 of 6",
          "criteria": {"leaf": {"target": 1, "current": 2, "met": True}}, "recommendation": "go on"}
    old = ("\n---\n\n## Convergence Assessment\n\n**Current Status:** iterate\n\n**Progress:**\n2 of 6\n\n"
           "| Criterion | Target | Current | Met |\n|-----------|--------|---------|-----|\n| leaf | 1 | 2 | ✓ |\n"
           "\n**RECOMMENDATION:** go on\n")
    assert lg._render_convergence(ca) == old
    assert lg._render_convergence({}) == "\n---\n\n## Convergence Assessment\n\n**Current Status:** unknown\n\n"


def test_known_strategy_and_list_alternatives_render_as_before(lg):
    nis = {"focus": "F", "priority_experiments": ["e1"], "parameters_to_hold": ["p1"], "new_hypotheses": ["h1"]}
    old = ("\n---\n\n## Next Iteration Strategy\n\n**Focus:** F\n\n**Priority Experiments:**\n- e1\n\n"
           "**Parameters to Hold Fixed:**\n- p1\n\n**New Hypotheses to Explore:**\n- h1\n")
    assert lg._render_next_strategy(nis) == old
    fa = [dict(approach="A", why_failed="W", alternatives=["x", "y"])]
    assert lg._render_failed_approaches(fa) == (
        "\n---\n\n## Failed Approaches (DO NOT REPEAT)\n\n### A\n- **Why Failed:** W\n- **Alternatives:** x, y\n\n")
