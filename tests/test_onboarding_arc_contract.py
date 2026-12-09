"""The onboarding arc's steps 15-17 are one contract, stated in six places that must agree.

visibility: public

`onboard-model` performs the steps, `setup-discipline` is their definition of done, `onboard-case` and
`phase0-design` hand over to them, the getting-started tutorial tells the user about them, and
`tools/check_model_onboarding.py` checks them. A change to one that the others do not follow is the
drift this test exists to catch (`docs/47`). The exact strings the checker MATCHES are held to the
skill that tells an author to WRITE them, so a reworded instruction cannot leave the checker matching
nothing.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import check_model_onboarding as cmo  # noqa: E402

SKILLS = ROOT / ".claude" / "skills"


def text(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_onboard_model_states_steps_15_to_17_with_their_tools():
    t = text(".claude/skills/onboard-model/SKILL.md")
    for needle in ("| 15 |", "| 16 |", "| 17 |", "reference case", "<name>-run-workflow", "add-skill",
                   "tools/backfill_model_template.py", "tools/check_template_site_free.py",
                   "tools/check_model_onboarding.py", "Show the user the path first"):
        assert needle in t, needle


def test_the_strings_the_checker_matches_are_the_ones_the_skill_says_to_write():
    t = text(".claude/skills/onboard-model/SKILL.md")
    assert "**Proven by a test run:**" in t and cmo.PROVEN.search("**Proven by a test run:** 2026-10-20, x")
    assert "After the build: running" in t and cmo.RUN_SECTION.search("## After the build: running X")
    assert "**Proven by a test run:**" in text(".claude/skills/setup-discipline/SKILL.md")


def test_the_definition_of_done_names_every_closing_item_and_its_checker():
    t = text(".claude/skills/setup-discipline/SKILL.md")
    for needle in ("Stage 2 finishes after Stage 3 starts", "tools/check_model_onboarding.py",
                   "tools/backfill_model_template.py", "-run-workflow", "After the build: running"):
        assert needle in t, needle


def test_every_run_skill_the_suite_table_names_exists():
    t = text(".claude/skills/setup-discipline/SKILL.md")
    table = t[t.index("The model's skill suite"):]
    table = table[:table.index("\n\n", table.index("| model |"))]
    named = set(re.findall(r"`([a-z0-9-]+)`", table))
    assert named, "the skill-suite table names no skill"
    missing = sorted(n for n in named if not (SKILLS / n / "SKILL.md").is_file())
    assert not missing, missing
    for key in cmo.adapter_models() + ["fates"]:
        assert cmo.run_skill_name(key) in named, key


def test_the_hand_over_skills_point_at_steps_15_to_17():
    assert "reference case" in text(".claude/skills/onboard-case/SKILL.md")
    assert "steps 15-17" in text(".claude/skills/onboard-case/SKILL.md")
    p0 = text(".claude/skills/phase0-design/SKILL.md")
    assert "steps 15-17" in p0 and "tools/submit_run.py" in p0


def test_the_tutorial_tells_the_user_the_same_arc():
    t = text("docs/tutorial/A2MC_Getting_Started.html")
    assert "tools/backfill_model_template.py" in t and "Steps 15&ndash;17" in t
    assert "run skill and its template case" in t


def test_every_build_guide_ends_with_the_run_section():
    for key in cmo.adapter_models():
        assert cmo.RUN_SECTION.search(text("models/%s/BUILD.md" % key)), key
