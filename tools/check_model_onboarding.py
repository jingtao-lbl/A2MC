#!/usr/bin/env python3
"""Check that a model's onboarding finished: proven by a test run, with its run skill, template and build guide.

visibility: public

WHAT "FINISHED" MEANS (`onboard-model` steps 14-17, `docs/47`). A model is onboarded when a real case
of it has completed a test run, and three things were made from that run: the model's run skill
`<model>-run-workflow`, its template case `use_cases/<Prefix>_template/`, and the closing section of
its build guide that records the proving run and points at the rest. Each row below is one of those:

  model config in TEMPLATE   use_cases/TEMPLATE/config/<model>_template_config.sh (step 14), or the
                             model's own template, so its first case can be scaffolded
  proving run                models/<model>/BUILD.md carries a "**Proven by a test run:**" line
  run skill                  .claude/skills/<model>-run-workflow/SKILL.md (step 15)
  case template              use_cases/<Prefix>_template/, structurally site-free, its config pointing
                             only at run files it ships (step 16; `check_template_site_free.py`)
  build guide run section    models/<model>/BUILD.md has "## After the build: running" (step 17)
  knowledge-graph page       every current profile of the model in rag/milestones.json has its
                             interactive page, <knowledge_base_dir>/graph_html/<profile>_knowledge_graph.html
                             (step 9; written by tools/render_kg_html.py, kept in step with the graph
                             by tools/check_kg_html_current.py)
  script: <capability>       one row per capability of the per-model script set (its validators,
                             its evaluator, its extractors, ...): the model's own file exists, is
                             past its scaffold and is named by a skill, or the model declares the
                             capability not needed. The set and its rules are
                             `tools/model_script_set.py`; an INFO row there never fails

The setup router (`tools/check_stage_ready.py --model <m>`) prints these rows from THIS module, and
the submission hook finds a model's run skill through `run_skill_for_case()` here, so the three
cannot disagree about what a model's run skill is called or whether it exists.

    python3 tools/check_model_onboarding.py [--model <m> ...]      # default: every adapter model

Exit 0 when every row passes, 1 otherwise. Python 3.6-safe: the router and a hook import it under the
system `python3`.

Author: Jing Tao with Claude on Perlmutter
"""
import argparse
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

PASS, FAIL = "PASS", "FAIL"
BUILTIN = {"fates": "ELM-FATES"}                 # the built-in path, not a models/ adapter
EXCEPTION_SKILL = {"fates": "offline-testing-workflow"}   # the one model whose run skill predates the naming
PROVEN = re.compile(r"^\*\*Proven by a test run:\*\*\s+\S", re.M)
RUN_SECTION = re.compile(r"^## After the build: running", re.M)
_NOT_A_MODEL = {"_template", "__pycache__"}


def adapter_models(root=ROOT):
    """Models with a registered adapter package (`register_model(` in its __init__.py)."""
    d = os.path.join(root, "models")
    out = []
    for name in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        init = os.path.join(d, name, "__init__.py")
        if name in _NOT_A_MODEL or not os.path.isfile(init):
            continue
        with open(init, encoding="utf-8", errors="replace") as fh:
            if "register_model(" in fh.read():
                out.append(name)
    return out


def model_prefix(key, root=ROOT):
    """The model's case prefix: its ModelSpec display_name, read without importing the spec."""
    if key in BUILTIN:
        return BUILTIN[key]
    spec = os.path.join(root, "models", key, "spec.py")
    if not os.path.isfile(spec):
        return None
    with open(spec, encoding="utf-8", errors="replace") as fh:
        m = re.search(r"display_name\s*=\s*[\"']([A-Za-z0-9._-]+)[\"']", fh.read())
    return m.group(1) if m else None


def run_skill_name(key):
    return EXCEPTION_SKILL.get(key, "%s-run-workflow" % key)


def run_skill_exists(key, root=ROOT):
    return os.path.isfile(os.path.join(root, ".claude", "skills", run_skill_name(key), "SKILL.md"))


def run_skill_for_case(case, root=ROOT):
    """(model key, run skill name or None if the model has none yet, is a registered adapter).

    (None, None, False) when the case belongs to no known model."""
    prefixes = {model_prefix(k, root): k for k in list(BUILTIN) + adapter_models(root)}
    for p in sorted((p for p in prefixes if p), key=len, reverse=True):
        if case.startswith(p + "_"):
            key = prefixes[p]
            return key, (run_skill_name(key) if run_skill_exists(key, root) else None), key not in BUILTIN
    return None, None, False


def completed_run_cases(key, root=ROOT):
    """Real cases of this model with a `completed` record in their run ledger (the model's verdict)."""
    prefix = model_prefix(key, root)
    out = []
    for f in sorted(glob.glob(os.path.join(root, "use_cases", "%s_*" % prefix, "memory", "run_records_r*.json"))):
        case = f.split(os.sep)[-3]
        if case.endswith("_template"):
            continue
        try:
            with open(f, encoding="utf-8") as fh:
                recs = json.load(fh).get("records", [])
        except (ValueError, OSError):
            continue
        if any(r.get("status") == "completed" for r in recs):
            out.append(case)
    return sorted(set(out))


def graph_page_row(key, root=ROOT):
    """(PASS|FAIL, label, detail): each current profile of the model has its knowledge-graph page.

    A profile is the model's when its name starts with `<key>-`; one marked `legacy` is frozen and
    is not asked for a page. FAIL when the model has no current profile, or a profile has no page."""
    label = "knowledge-graph page"
    try:
        with open(os.path.join(root, "rag", "milestones.json"), encoding="utf-8") as fh:
            ms = json.load(fh).get("milestones", {})
    except (ValueError, OSError):
        ms = {}
    mine = sorted(n for n, m in ms.items() if n.startswith(key + "-") and not m.get("legacy"))
    if not mine:
        return (FAIL, label, "no current profile named %s-<commit> in rag/milestones.json: `onboard-model` step 9" % key)
    pages = ["%s/graph_html/%s_knowledge_graph.html" % (ms[n].get("knowledge_base_dir", "docs"), n) for n in mine]
    missing = [q for q in pages if not os.path.isfile(os.path.join(root, q))]
    if missing:
        return (FAIL, label, "%s absent: render it with `python tools/render_kg_html.py --profile %s`"
                % (missing[0], os.path.basename(missing[0]).replace("_knowledge_graph.html", "")))
    return (PASS, label, ", ".join(os.path.basename(q) for q in pages))


def model_rows(key, root=ROOT):
    """The onboarding-finished rows for one model, as (PASS|FAIL, label, detail). Every row, every time."""
    from check_template_site_free import check as site_free
    prefix = model_prefix(key, root) or key
    rows = []
    tpl = os.path.join(root, "use_cases", "%s_template" % prefix)
    cfg14 = os.path.join(root, "use_cases", "TEMPLATE", "config", "%s_template_config.sh" % key)
    rows.append((PASS if os.path.isfile(cfg14) or os.path.isdir(tpl) else FAIL, "model config in TEMPLATE",
                 "" if os.path.isfile(cfg14) or os.path.isdir(tpl) else
                 "use_cases/TEMPLATE/config/%s_template_config.sh absent: `onboard-model` step 14" % key))

    build = os.path.join(root, "models", key, "BUILD.md")
    text = open(build, encoding="utf-8").read() if os.path.isfile(build) else ""
    m = PROVEN.search(text)
    if m:
        line = text[m.start():].splitlines()[0]
        rows.append((PASS, "proving run", line.replace("**Proven by a test run:**", "").strip()[:90]))
    else:
        done = completed_run_cases(key, root)
        rows.append((FAIL, "proving run", (
            "a test run completed in %s: `onboard-model` steps 15-17 are due" % ", ".join(done)) if done else
            "waits on the first case's test run (`onboard-case`, then `phase0-design`); BUILD.md then "
            "records it as a \"**Proven by a test run:**\" line"))

    skill = run_skill_name(key)
    rows.append((PASS if run_skill_exists(key, root) else FAIL, "run skill",
                 skill if run_skill_exists(key, root) else
                 ".claude/skills/%s/SKILL.md absent: `onboard-model` step 15 writes it from the test run" % skill))

    if os.path.isdir(tpl):
        found = site_free(tpl)
        rows.append((FAIL if found else PASS, "case template",
                     "use_cases/%s_template/" % prefix if not found else
                     "%d finding(s), first: %s: %s" % (len(found), found[0][0], found[0][2])))
    else:
        rows.append((FAIL, "case template", "use_cases/%s_template/ absent: `onboard-model` step 16 builds it "
                                            "with tools/backfill_model_template.py" % prefix))

    rows.append((PASS if RUN_SECTION.search(text) else FAIL, "build guide run section",
                 "" if RUN_SECTION.search(text) else
                 "models/%s/BUILD.md lacks \"## After the build: running %s\": `onboard-model` step 17" % (key, prefix)))
    if key not in BUILTIN:              # the built-in path is not an adapter and has no per-model set
        rows.append(graph_page_row(key, root))
        from model_script_set import model_rows as script_rows
        rows += script_rows(key, root)
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", action="append", default=[], help="a model key (repeatable); default every adapter")
    a = ap.parse_args(argv)
    fails = 0
    for key in a.model or adapter_models():
        print("%s:" % key)
        for status, label, detail in model_rows(key):
            fails += status == FAIL
            print("  %s %-26s %s" % ({PASS: "✓", FAIL: "✗"}.get(status, "ℹ"), label, detail))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
