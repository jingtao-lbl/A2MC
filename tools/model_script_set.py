#!/usr/bin/env python3
"""The set of scripts every onboarded model has, and whether one model has each of them.

visibility: public

A2MC's workflow is shared; whatever reads a model's own files is a script per model, in parallel
(`scripts/build_ecosim_rag.py`, `scripts/build_pflotran_rag.py`, `scripts/build_ats_rag.py`). This
module is the ONE list of those capabilities (`SCRIPT_SET`): what each is, the file name it has for
a model, the `onboard-model` step that produces it, and whether `scripts/init_adapter.py` can
scaffold it from a shared part. `tools/check_model_onboarding.py` prints a row per capability from
here, so a model missing a counterpart is a failed onboarding row, and `onboard-model` points here
instead of keeping a second list.

For one model, each capability is one of:

  present      the file exists at its pattern (or at the path the model declares), carries no
               scaffold marker, and, unless it is a test, some skill names it in its body
  declared     `models/<model>/script_set.json` says `{"<key>": {"not_needed": "<reason>"}}`: the
               model has no such step (a model with no input deck has no deck to derive). The
               reason is at least 20 characters
  FAIL         anything else, with the sibling script to copy from

`models/<model>/script_set.json` may also give a capability another file:
`{"<key>": {"path": "scripts/<file>.py"}}`.

What makes a row FAIL: the file is absent with no declaration; a declaration has no real reason
or names a path that does not exist; the file still carries the scaffold marker `SCAFFOLD-TODO`;
or no skill's body names the script, so an agent doing the step would not find it.

An INFO row lists a model's root scripts whose option defaults name one of its cases: such a
default works for the case that wrote it and misleads the next. It never fails.

Usage:
    python3 tools/model_script_set.py [--model <m> ...]     # each model's rows; exit 1 on a FAIL
    python3 tools/model_script_set.py --list                # the capabilities, as a markdown table

Python 3.6-safe and standard library only: the setup router imports it under the system python3.

Author: Jing Tao with Claude on Perlmutter
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

PASS, FAIL, INFO = "PASS", "FAIL", "INFO"
MARKER = "SCAFFOLD-TODO"
MIN_REASON = 20
EXCEPTIONS_FILE = "script_set.json"
REFERENCE_MODELS = ("ecosim", "pflotran", "ats")      # whose scripts a new model's are copied from

# key, what it is, file pattern, the onboard-model step that produces it, scaffolded from
SCRIPT_SET = (
    ("output_registry", "output registry extractor", "scripts/extract_{m}_outputs.py", "5-6", None),
    ("wiki_validator", "wiki validator (names against source)", "tools/validate_{m}_wiki.py", "4",
     "tools/validate_model_wiki.py"),
    ("wiki_repinner", "wiki re-pinner to another commit", "scripts/repin_{m}_wiki.py", "4",
     "scripts/repin_model_wiki.py"),
    ("seed_citations", "seed citation check", "tools/check_{m}_seed_citations.py", "7", None),
    ("kb_builder", "knowledge-base builder", "scripts/build_{m}_rag.py", "9", None),
    ("e2e_test", "offline end-to-end test", "tests/test_{m}_e2e.py", "13", None),
    ("tested_params", "sampled parameters are in the knowledge base",
     "tools/check_{m}_tested_params_in_kb.py", "14", None),
    ("ensemble_validator", "ensemble validator (nothing else was written)",
     "scripts/validate_{m}_ensemble.py", "14", None),
    ("smoke", "two-case smoke run at the list's corners", "scripts/run_{m}_smoke_ensemble.py", "14",
     "scripts/run_smoke_ensemble.py"),
    ("worklist", "cases still to run", "scripts/{m}_worklist.py", "14", None),
    ("case_evaluator", "one case's score from the command line", "tools/{m}_evaluate_case.py", "14",
     "tools/model_evaluate_case.py"),
    ("trajectory_extractor", "per-case series behind each score",
     "scripts/extract_{m}_trajectories.py", "15", None),
    ("validation_comparison", "comparison with the case's validation series, over the shared driver",
     "tools/{m}_validate_against_observations.py", "15", None),
)
KEYS = tuple(r[0] for r in SCRIPT_SET)


def pattern_path(key, model):
    for k, _label, pat, _step, _core in SCRIPT_SET:
        if k == key:
            return pat.replace("{m}", model)
    raise KeyError(key)


def exceptions(model, root=ROOT):
    """(the model's declarations, a problem reading them or None)."""
    f = os.path.join(root, "models", model, EXCEPTIONS_FILE)
    if not os.path.isfile(f):
        return {}, None
    try:
        with open(f, encoding="utf-8") as fh:
            d = json.load(fh)
    except (ValueError, OSError) as exc:
        return {}, "models/%s/%s does not parse: %s" % (model, EXCEPTIONS_FILE, exc)
    if not isinstance(d, dict):
        return {}, "models/%s/%s is not a mapping of capability to declaration" % (model, EXCEPTIONS_FILE)
    unknown = sorted(k for k in d if k not in KEYS)
    if unknown:
        return d, "models/%s/%s names no known capability: %s" % (model, EXCEPTIONS_FILE, ", ".join(unknown))
    return d, None


def skill_bodies(root=ROOT):
    """The text of every skill, without its changelog (which does not ship and guides no step)."""
    d = os.path.join(root, ".claude", "skills")
    out = []
    for name in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        f = os.path.join(d, name, "SKILL.md")
        if os.path.isfile(f):
            with open(f, encoding="utf-8", errors="replace") as fh:
                out.append((name, fh.read().split("\n## Changelog", 1)[0]))
    return out


def naming_skills(path, bodies):
    base = os.path.basename(path)
    return [name for name, text in bodies if base in text]


def _read(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def model_cases(model, root=ROOT):
    """The case names of a model's real cases (the part after the model's prefix)."""
    spec = os.path.join(root, "models", model, "spec.py")
    if not os.path.isfile(spec):
        return []
    m = re.search(r"display_name\s*=\s*[\"']([A-Za-z0-9._-]+)[\"']", _read(spec))
    d = os.path.join(root, "use_cases")
    if not m or not os.path.isdir(d):
        return []
    pre = m.group(1) + "_"
    return sorted(n[len(pre):] for n in os.listdir(d)
                  if n.startswith(pre) and not n.endswith("_template") and len(n) > len(pre) + 2)


def case_defaults(path, cases):
    """Lines of a script that give an option a default naming one of the model's cases."""
    hits = []
    for i, line in enumerate(_read(path).splitlines(), 1):
        if "default" not in line or line.lstrip().startswith("#"):
            continue
        for c in cases:
            if re.search(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(c), line, re.I):
                hits.append((i, c))
                break
    return hits


def model_rows(model, root=ROOT):
    """One row per capability for a model, as (PASS|FAIL|INFO, label, detail). Every row, every time."""
    exc, problem = exceptions(model, root)
    bodies = skill_bodies(root)
    cases = model_cases(model, root)
    rows, defaults = [], []
    if problem:
        rows.append((FAIL, "script set declarations", problem))
    for key, label, _pat, step, core in SCRIPT_SET:
        label = "script: " + label
        decl = exc.get(key) if isinstance(exc.get(key), dict) else {}
        reason = str(decl.get("not_needed", "")).strip()
        if "not_needed" in decl:
            ok = len(reason) >= MIN_REASON
            rows.append((PASS if ok else FAIL, label, ("not needed: " + reason) if ok else
                         "models/%s/%s declares it not needed with no real reason (at least %d characters)"
                         % (model, EXCEPTIONS_FILE, MIN_REASON)))
            continue
        rel = decl.get("path") or pattern_path(key, model)
        full = os.path.join(root, rel)
        if not os.path.isfile(full):
            siblings = [pattern_path(key, r) for r in REFERENCE_MODELS if r != model
                        and os.path.isfile(os.path.join(root, pattern_path(key, r)))]
            how = ("scaffold it: python scripts/init_adapter.py --model %s --scripts-only (from %s)"
                   % (model, core)) if core else ("copy from " + (siblings[0] if siblings else "a sibling model's"))
            rows.append((FAIL, label, "%s absent (`onboard-model` step %s); %s, or declare it in models/%s/%s"
                         % (rel, step, how, model, EXCEPTIONS_FILE)))
            continue
        text = _read(full)
        if MARKER in text:
            line = next(l.strip() for l in text.splitlines() if MARKER in l)
            rows.append((FAIL, label, "%s is a scaffold not yet adapted: %s" % (rel, line[:110])))
            continue
        if not rel.startswith("tests/") and not naming_skills(rel, bodies):
            rows.append((FAIL, label, "%s is named by no skill's body: cite it at the step that runs it "
                                      "(`add-tool` step 4)" % rel))
            continue
        rows.append((PASS, label, rel))
        if not rel.startswith("tests/"):
            defaults += ["%s:%d (%s)" % (rel, i, c) for i, c in case_defaults(full, cases)]
    if defaults:
        rows.append((INFO, "case names in script defaults",
                     "%d option default(s) name one of this model's cases: %s"
                     % (len(defaults), "; ".join(defaults[:6]) + (" ..." if len(defaults) > 6 else ""))))
    return rows


def table():
    out = ["| capability | file for a model `<m>` | `onboard-model` step | scaffolded from |", "|---|---|---|---|"]
    for _key, label, pat, step, core in SCRIPT_SET:
        out.append("| %s | `%s` | %s | %s |" % (label, pat.replace("{m}", "<m>"), step,
                                                ("`%s`" % core) if core else "written for the model"))
    return "\n".join(out)


def _models(root=ROOT):
    sys.path.insert(0, HERE)
    from check_model_onboarding import adapter_models
    return adapter_models(root)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", action="append", default=[], help="a model key (repeatable); default every adapter")
    ap.add_argument("--list", action="store_true", help="print the capabilities as a markdown table")
    a = ap.parse_args(argv)
    if a.list:
        print(table())
        return 0
    fails = 0
    for key in a.model or _models():
        print("%s:" % key)
        for status, label, detail in model_rows(key):
            fails += status == FAIL
            print("  %s %-58s %s" % ({PASS: "✓", FAIL: "✗"}.get(status, "ℹ"), label, detail))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
