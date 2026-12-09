#!/usr/bin/env python3
"""Check that a skill naming one adapter model's run skill names every adapter model's run skill.

visibility: public

A skill that routes by model ("EcoSIM: `ecosim-run-workflow`; PFLOTRAN: `pflotran-run-workflow`")
goes stale the day a model is onboarded: nothing fails, and an agent entering from that skill finds
every model but the new one. This reads each skill's body (its `## Changelog` excluded, since that
is history) and reports:

  RUN-SKILLS (exit 1)   a model-agnostic skill names at least one adapter's run skill
                        (`<model>-run-workflow`) and not all of them. Fix by naming the missing
                        one(s), or by naming none and pointing at `python tools/describe_mode.py`.
  MODEL-LISTS (advisory, with --lists)
                        a line names all but one of the adapter models (below). Such a
                        line is often a list written before the last model existed, and sometimes a
                        true statement about those models only; a person decides.

The adapter models are derived, never listed here: a folder under `models/` with a `spec.py` whose
run skill `.claude/skills/<model>-run-workflow/SKILL.md` exists. A model's display name is the
`display_name` of its spec when it has one, else the folder name. A line names a model when it
carries either name, in any case, as a whole word: prose writes "ecosys" where a spec says
`Ecosys`, and a run skill carries the folder name (`dvmdostem-run-workflow`, not DVM-DOS-TEM). A skill that declares a model in
its `modes.scope` (read by `tools/skill_models.py`), and a run skill itself, is about its own model
and is not checked.

What would make it FAIL: a model-agnostic skill whose body names `ecosim-run-workflow` and not
`pflotran-run-workflow` while both models are registered.

Run:
    python3 tools/check_skill_model_lists.py                 # every skill
    python3 tools/check_skill_model_lists.py --skill phase0-design --skill phase5-testing
    python3 tools/check_skill_model_lists.py --lists         # add the advisory line report

Author: Jing Tao with Claude on Perlmutter.
"""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))


def adapters(root: Path) -> dict:
    """{model key: display name} for every adapter model that has a run skill."""
    out = {}
    for spec in sorted((root / "models").glob("*/spec.py")):
        key = spec.parent.name
        if key.startswith("_") or not (root / ".claude/skills" / f"{key}-run-workflow" / "SKILL.md").exists():
            continue
        m = re.search(r"display_name\s*=\s*[\"']([^\"']+)[\"']", spec.read_text(errors="replace"))
        out[key] = m.group(1) if m else key
    return out


def body_of(text: str) -> str:
    return text.split("\n## Changelog", 1)[0]


def check(root: Path, only=None, lists=False):
    import skill_models as sm
    models = adapters(root)
    failures, notes = [], []
    if len(models) < 2:
        return models, failures, notes
    pats = {k: re.compile(r"(?<![A-Za-z0-9-])(?:" + re.escape(d) + "|" + re.escape(k) + r")(?![A-Za-z0-9])",
                          re.IGNORECASE)
            for k, d in models.items()}
    for md in sorted((root / ".claude/skills").glob("*/SKILL.md")):
        name = md.parent.name
        if only and name not in only:
            continue
        if name.endswith("-run-workflow") or sm.skill_models(md) & set(models):
            continue
        body = body_of(md.read_text(errors="replace"))
        named = {k for k in models if f"{k}-run-workflow" in body}
        if named and named != set(models):
            failures.append((name, sorted(named), sorted(set(models) - named)))
        if lists:
            for i, line in enumerate(body.splitlines(), 1):
                hit = {k for k, p in pats.items() if p.search(line)}
                if len(hit) == len(models) - 1 and len(hit) >= 2:
                    notes.append((name, i, models[(set(models) - hit).pop()]))
    return models, failures, notes


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--skill", action="append", help="check only this skill (repeatable)")
    ap.add_argument("--lists", action="store_true", help="also report lines naming all but one model")
    ap.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    a = ap.parse_args()
    models, failures, notes = check(a.root, set(a.skill) if a.skill else None, a.lists)
    print(f"adapter models with a run skill: {', '.join(f'{k} ({d})' for k, d in models.items()) or 'none'}")
    for name, named, missing in failures:
        print(f"RUN-SKILLS  {name}: names {', '.join(f'{k}-run-workflow' for k in named)}; "
              f"missing {', '.join(f'{k}-run-workflow' for k in missing)}")
    for name, line, missing in notes:
        print(f"MODEL-LISTS (advisory)  {name}:{line} names every adapter model but {missing}")
    if failures:
        print(f"FAIL: {len(failures)} skill(s) name some adapter run skills and not all")
        return 1
    print("OK: every model-agnostic skill names all adapter run skills or none"
          + (f"; {len(notes)} advisory line(s)" if a.lists else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
