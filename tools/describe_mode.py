#!/usr/bin/env python3
"""
describe_mode.py — print the active A2MC run configuration ("mode").

A thin reuse of the existing mode-aware machinery (NOT new logic): it resolves the
current `ConfigMode` via `tools.config.config.MODE` (`ConfigMode.from_env()`, enriched by
the case dir) and prints `ConfigMode.to_prompt_block()` — the same human-readable summary
the orchestrator injects into Phase 3/4 prompts.

The interactive (offline) agent and the `.claude/skills/` call this to learn the case's
configuration before doing mode-specific work: model family (ELM with or without FATES),
PARTEH / nutrient cycling, nutrient competition pathway (ECA vs RD), FATES feature flags,
and the active RAG milestone (FATES/ELM API). See docs/25_Offline_Interactive_Agent_Mode_Plan.md.

For a non-CIME adapter model (`A2MC_MODEL` set by the site config to anything but `fates`) none of
those fields exist. It prints instead what identifies that run: the model, the checkout its binary
came from, the knowledge-base profile `tools/kb_profile.py` matches to that checkout's commit, and
the model's run skill.

Usage (source the SITE config in the same command; it loads the machine config its model needs):
    source use_cases/<Model>_<Case>/config/<case>_config.sh && python tools/describe_mode.py
    python tools/describe_mode.py --json     # structured fields (for guards)
    python tools/describe_mode.py --step param_list   # for an adapter model: what the capability map
                                                      # holds for that step (or stage) and THIS model
    python tools/describe_mode.py --gaps              # every step with no tool, a broken tool or an
                                                      # untested one, for THIS model

`--step` and `--gaps` read the capability index (`tools/generate_capability_index.py`), which a
development copy of the repository holds; where it is absent they say so and change nothing else.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict, is_dataclass
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


def resolve_mode():
    """Return the active ConfigMode, or None if it cannot be resolved."""
    from tools.config import config
    return config.MODE  # ConfigMode.from_env(); may raise if unconfigured


def adapter_configuration(model: str) -> dict:
    """What identifies a run of a non-CIME adapter model (EcoSIM, PFLOTRAN, ATS, ...): the model, the
    checkout its binary came from, the knowledge-base profile that describes that checkout's commit,
    and the model's run skill. The ELM/FATES mode fields do not exist for such a model."""
    from tools import kb_profile
    path = os.environ.get("A2MC_MODEL_PATH", "")
    out = {"model": model, "family": "non-CIME adapter", "model_path": path,
           "kb_profile": None, "kb_profile_via": None, "kb_commit": None, "kb_profile_note": ""}
    try:
        r = kb_profile.resolve(model, model_path=path or None)
        out.update(kb_profile=r.profile, kb_profile_via=r.via, kb_commit=r.kb_commit)
    except Exception as e:           # no registered profile covers this commit: say so, do not guess
        out["kb_profile_note"] = str(e).strip().splitlines()[0] if str(e).strip() else type(e).__name__
    skill = f"{model}-run-workflow"
    out["run_skill"] = skill if (_REPO_ROOT / ".claude" / "skills" / skill / "SKILL.md").is_file() else None
    return out


def print_adapter(cfg: dict) -> None:
    print("Active run configuration (non-CIME adapter model)")
    print(f"- Model: {cfg['model']}")
    print(f"- Model checkout (A2MC_MODEL_PATH): {cfg['model_path'] or '(unset)'}")
    if cfg["kb_profile"]:
        how = {"base": "its base commit", "patch": "a patch commit", "default": "the default; no checkout was given"}
        print(f"- Knowledge-base profile: {cfg['kb_profile']} "
              f"(matched on {how.get(cfg['kb_profile_via'], cfg['kb_profile_via'])}; "
              f"its knowledge base describes commit {str(cfg['kb_commit'] or '?')[:12]})")
    else:
        print(f"- Knowledge-base profile: NONE covers this checkout ({cfg['kb_profile_note']})")
        print(f"  See: python tools/kb_profile.py --model {cfg['model']} --list")
    if cfg["run_skill"]:
        print(f"- Run skill: {cfg['run_skill']}")
    print("- The ELM/FATES mode fields (bgc mode, PARTEH, nutrient pathway) do not apply to this model.")


CAPABILITY_INDEX = "docs/a2mc_graph_private/capability_index.json"
OPEN_STATUSES = ("none", "broken", "untested")


def map_cells(model: str, step: str | None = None, gaps: bool = False, root: Path = _REPO_ROOT):
    """The capability map's cells for one model (and the steps every model shares), optionally only
    those of one step or stage, or only the open ones. None when this copy holds no capability index."""
    path = root / CAPABILITY_INDEX
    if not path.is_file():
        return None
    cells = [e for e in json.loads(path.read_text())["entries"]
             if e.get("kind") == "map" and e.get("model") in (model, "generic")]
    if step:
        want = step.lower()
        cells = [e for e in cells if e.get("step", "") == want or e.get("step", "").startswith(want + ".")
                 or want in e.get("stage", "").lower()]
    if gaps:
        cells = [e for e in cells if e.get("status") in OPEN_STATUSES]
    return cells


def print_cells(model: str, cells, what: str) -> int:
    if cells is None:
        print(f"No capability map in this copy of the repository ({CAPABILITY_INDEX} is absent).")
        return 1
    if not cells:
        print(f"The capability map holds nothing for {what} and the model {model}.")
        return 1
    print(f"Capability map, {what}, for the model {model}:")
    for e in cells:
        tool = e["path"] if e["path"].endswith((".py", ".sh", ".md")) and "capability_map" not in e["path"] else "(no tool)"
        print(f"- {e.get('step')}: {e.get('status', '?').upper():<14} {tool}")
        print(f"    {e.get('title', '').split(': ', 1)[-1]}"
              + (f"  [skill: {e['skill']}]" if e.get("skill") else ""))
        if e.get("status") in OPEN_STATUSES or e.get("status") == "not_applicable":
            note = e.get("use", "") if tool == "(no tool)" else e.get("text", "")
            if note:
                print(f"    {note[:300]}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Print the active A2MC run configuration (mode).")
    ap.add_argument("--json", action="store_true",
                    help="Emit structured ConfigMode fields instead of the human summary.")
    ap.add_argument("--step", help="An adapter model: the capability map's rows for this step or stage.")
    ap.add_argument("--gaps", action="store_true",
                    help="An adapter model: every step with no tool, a broken tool or an untested one.")
    args = ap.parse_args()

    model = os.environ.get("A2MC_MODEL", "").strip().lower()
    if model and model != "fates":
        if args.step or args.gaps:
            what = (f"step {args.step}" if args.step else "every step") + (", open cells only" if args.gaps else "")
            return print_cells(model, map_cells(model, args.step, args.gaps), what)
        cfg = adapter_configuration(model)
        if args.json:
            print(json.dumps(cfg, indent=2, default=str))
        else:
            print_adapter(cfg)
        return 0
    if args.step or args.gaps:
        print("--step and --gaps apply to a non-CIME adapter model; source that case's site config first.",
              file=sys.stderr)
        return 2

    try:
        mode = resolve_mode()
    except Exception as e:
        print(
            "Could not resolve the active configuration. Source the case's SITE config in the same\n"
            "command (it loads the machine config its model needs):\n"
            "  source use_cases/<Model>_<Case>/config/<case>_config.sh && python tools/describe_mode.py\n"
            "With no A2MC_MODEL set, the built-in ELM/FATES path is assumed, and it needs a bgc mode.\n"
            f"(reason: {e})",
            file=sys.stderr,
        )
        return 2

    if args.json:
        data = asdict(mode) if is_dataclass(mode) else dict(getattr(mode, "__dict__", {}))
        data["rag_milestone"] = os.environ.get("A2MC_RAG_ACTIVE", "")
        print(json.dumps(data, indent=2, default=str))
    else:
        print(mode.to_prompt_block())
        milestone = os.environ.get("A2MC_RAG_ACTIVE", "")
        if milestone:
            print(f"- RAG milestone (model API): {milestone}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
