#!/usr/bin/env python3
"""Before a step starts: the procedure, templates, memories and checks that govern it, and the mistakes this case made in steps like it.

visibility: public

WHY. Everything that says how a step is done right already exists, as knowledge the agent must go
and fetch: the skills, the memories bound to path shapes, the case's template index, the numbered
checks. The checks fire at the END, at commit time, and the edit-time reminder fires at the FIRST
file written, keyed on that file's path. Nothing put the step's definition of done in front of the
agent when the step began, so a known mistake was made and then caught, repeatedly: one site's ten
self-review firings caught the same uncaptioned-figure mistake on two separate occasions. This
assembles that knowledge for a KIND of step, plus what this case's own self-review logs caught in
steps of that kind, so the lesson arrives before the step instead of after it.

    python3 tools/step_preflight.py --kind figure --case use_cases/EcoSIM_Lusignan
    python3 tools/step_preflight.py --kind job    --case use_cases/EcoSIM_Lusignan --stem 20261023b_x
    python3 tools/step_preflight.py --list                     # the kinds and the mistake classes

A PHASE STEM GETS A PHASE BLOCK. When `--stem` is a PhaseLogger stem
(`YYYYMMDDx_phase{N}_{name}_r{RR}...`), the output also lists, for that phase: the skills its log's
commit will require, read from `tools/check_calibration_log_conformance.py` (C11 and C13) rather than
copied, each marked loaded, STALE or not invoked against this session's newest context compaction by
`tools/check_skill_claims.py::invoked_skills`; the capability index's nearest phase scripts and case
templates for the case's model (`tools/capability_lookup.py`); and, for Phase 3, the earlier-work
search to run before a cause in the model's structure is named. The commit checks enforce those same
requirements at the end of the step; this puts them at its start.

EVERY KIND MARKS ITS OWN SKILLS TOO. Each kind names the skills its artifacts are judged against
(`load` in `KINDS`; `{model}` is the case's model, so a job's or a source read's run skill is the
model's own), and each is marked loaded, STALE or not invoked the same way, except those a phase
stem's block already lists. A self-review's log is a calibration log, so `calibration-log` is among
them: a review written after a compaction otherwise claims a skill whose text is gone, and only the
commit's skill-claims check (check 12) noticed.

THE MISTAKE CLASSES are defined here, once (`CLASSES`). A self-review log tags each finding with one
of them in backticks (`calibration-discipline`, self-review log); this counts them per case. A new
kind of mistake is added HERE, so the vocabulary has one source.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

#: The mistake classes a self-review finding is tagged with, and each one's DEDUCTION from a
#: 100-point self-evaluation (`tools/self_eval_score.py`, the `self-evals` skill). One source of
#: truth: the skills point here rather than carrying their own copy. Weights by consequence:
#: an invention is a red alarm; skipping the KB, a skill or a check undermines everything after it;
#: a reasoning or evidence lapse costs a claim; a presentation lapse costs a reader's time.
CLASSES = {
    # red alarm: something stated that does not exist or was never derived
    "invented": ("a number, skill, memory, script, citation or result stated that does not exist "
                 "or was never derived", 30),
    # the process that should have prevented the rest
    "kb-skipped": ("model source read, or a mechanism reasoned about, without first consulting the knowledge-base "
                   "tiers the question needs: all three for a mechanism (the documents and wiki for the conditions "
                   "a code line runs under, the RAG index and knowledge graph for the route, the gained knowledge "
                   "for what past experiments showed); the tier that answers it for a narrow lookup", 10),
    "skill-not-invoked": ("a step done without its governing skill or memory, or with it invoked only "
                          "after a hook, a checker or the PI caught the misbehavior", 10),
    "check-cannot-fail": ("a check, the review's own included, that could not detect what it was meant to", 10),
    # reasoning and evidence
    "existing-script-not-reused": ("a new script written for a job that a tool in the tools library or a "
                                   "model- or case-level script template already did (a new script is right "
                                   "when none does, recorded as `Template: none (first use)`)", 5),
    "logic-flow-incomplete": ("an argument missing a link: analysis, discussion, conclusion or re-verification", 5),
    "claim-without-evidence": ("a claim not supported by data, or a number cited with no script that derives it", 5),
    "stated-from-recall": ("a number or fact written from memory instead of read from its source", 5),
    "unchecked-assumption": ("a constraint or claim asserted without checking it against the model's output", 5),
    "generalised-early": ("a finding stated as general while part of its evidence was still out", 5),
    "scope-not-applied": ("an instruction's scope applied to the work but not to the agent's own commands", 5),
    # presentation and housekeeping
    "label-not-from-data": ("a title, label or caption claim that does not follow what the figure or table shows", 3),
    "uncaptioned-figure": ("a figure committed or left without its own caption", 3),
    "work-left-behind": ("finished work uncommitted, a 'Pending' heading, a placeholder cell", 3),
}

#: Who caught a finding, and WHEN, scales its deduction. Tag the finding's class with one of these:
#:   `by-self`   the agent, in the course of the work, before any gate, commit or report   x0.5
#:   `by-gate`   a hook or a checker, BEFORE the mistake reached a commit or a report       x1
#:   (untagged)  it REACHED a commit or a report, and the review (or the agent) caught it   x1
#:   `by-pi`     the PI                                                                      x2
#: An `invented` finding is a RED ALARM exactly when it reached a commit or a report: untagged or `by-pi`.
CAUGHT_BY = {"by-self": 0.5, "by-gate": 1.0, "by-review": 1.0, "by-pi": 2.0}
REACHED_THE_RECORD = ("by-review", "by-pi")

#: What each kind of step is governed by. `paths` are representative files the step writes, so the
#: numbered checks that gate them can be asked of the harness; `{stem}` is filled from --stem.
#: `load` names the skills, by directory name, whose state against the newest compaction is printed;
#: `{model}` is filled with the case's model.
KINDS = {
    "figure": {
        "load": ["plotting"],
        "skills": ["plotting", "calibration-discipline (item 2)"],
        "do": [
            "pick the case template by READING scripts/README.md's index; copy it into phase_results/{stem}/, "
            "adapt it there, and name it on a `Template:` line",
            "save with save_figure from tools/figure_provenance.py, then finish its caption draft: the finding, "
            "what it shows, how to read it",
            "a label naming the data's source (reference, window, protocol, arm) is computed from the argument "
            "that selects it, and checked against the run's arguments, not only against the CSV",
            "view the PNG after every savefig; embed it in the log (empty alt text, bold **Figure N.** caption)",
        ],
        "classes": ["uncaptioned-figure", "label-not-from-data", "existing-script-not-reused", "skill-not-invoked",
                    "stated-from-recall"],
        "templates": r"plot|figure|draw",
        "paths": ["memory/phase_results/{stem}/fig.png", "memory/phase_results/{stem}/fig.caption.md",
                  "memory/phase_results/{stem}/make_fig.py"],
    },
    "job": {
        "load": ["{model}-run-workflow", "arm-hpc-monitoring"],
        "skills": ["the model's run skill (ecosim-run-workflow, pflotran-run-workflow, ...)", "arm-hpc-monitoring"],
        "do": [
            "read the case's case_template/README.md; archive the job script into submit_scripts/ before submitting",
            "submit with tools/submit_run.py --stem {stem}, so its settle names the figures it wrote",
            "list the figures and files the job will write, before it runs",
            "arm the three monitoring layers: watcher with a state file, Monitor on its log, heartbeat check",
            "when it ends: settle it, view and caption every figure it wrote, commit and push",
        ],
        "classes": ["uncaptioned-figure", "work-left-behind", "check-cannot-fail", "skill-not-invoked"],
        "templates": r"job|submit|watch|monitor|settle",
        "paths": ["memory/phase_results/{stem}/run_job.sh", "memory/run_records_r01.json"],
    },
    "log": {
        "load": ["calibration-log"],
        "skills": ["calibration-log"],
        "do": [
            "record the finding in the offline state BEFORE writing the log (the reasoning chain is baked in)",
            "read every number from the artifact that holds it; never quote one from memory",
            "say which subset a finding rests on and what is still to come",
            "embed every figure the stem holds; close with Skills and memory invoked, with an honest Gaps line",
        ],
        "classes": ["invented", "claim-without-evidence", "logic-flow-incomplete", "stated-from-recall",
                    "generalised-early", "work-left-behind"],
        "templates": r"payload|log",
        "paths": ["memory/logs/20260101a_Topic.md"],
    },
    "report": {
        "load": ["write-report"],
        "skills": ["write-report", "markdown-to-pdf"],
        "do": [
            "check each claim against the log and the stem it cites, not against memory",
            "each figure copied with its source mapped in figure_sources.tsv",
            "no em dash; one paragraph per line; empty-alt figures with bold captions",
        ],
        "classes": ["invented", "claim-without-evidence", "logic-flow-incomplete", "label-not-from-data",
                    "stated-from-recall", "generalised-early"],
        "templates": r"report|summary",
        "paths": ["reports/20260101a_topic/report.md"],
    },
    "source": {
        "load": ["query-knowledge-base", "{model}-run-workflow"],
        "skills": ["query-knowledge-base", "the model's run skill"],
        "do": [
            "query the knowledge base first, in the tiers the question needs: for a mechanism (how a parameter "
            "reaches an output, an experiment's design, a diagnosis) all three -- the codebase wiki and documents "
            "for the conditions a code line runs under, the RAG index and knowledge graph for the route "
            "(tools/kb_network.py queries all three), and the model- and case-level gained knowledge for what "
            "past experiments showed; for a narrow lookup, the tier that answers it",
            "go to the source only to CONFIRM what the KB said, at the file:line it gave",
            "verify a parameter's or output variable's meaning in source, never from its name or units",
            "cite every mechanism claim as file:line; a claim the source does not show is a hypothesis",
        ],
        "classes": ["kb-skipped", "unchecked-assumption", "invented", "claim-without-evidence"],
        "templates": r"$^",
        "paths": [],
    },
    "check": {
        "skills": ["(A2MC development) build a validator for the pitfall"],
        "do": [
            "name what would make the check FAIL before writing it",
            "prove each guard: disable it and watch its test turn red",
            "measure what the check actually sees, and say what it does not cover",
        ],
        "classes": ["check-cannot-fail"],
        "templates": r"check|validate",
        "paths": [],
    },
    "self-review": {
        "load": ["calibration-discipline", "self-evals", "calibration-log"],
        "skills": ["calibration-discipline", "self-evals", "calibration-log (the self-review log is a calibration log)"],
        "do": [
            "invoke the skills; run each check as a command and know what each command covers",
            "read this campaign's earlier self-review logs; a class seen there is a repeat",
            "write the self-review log: each check's command and result, each finding with its class, the fix and its commit",
            "a repeat owes a reflection and the mechanism that prevents it; then drive the loop on",
        ],
        "classes": list(CLASSES),
        "templates": r"$^",
        "paths": [],
    },
}

_TAG = re.compile(r"`([a-z]+(?:-[a-z]+)*)`")


def findings(text: str):
    """Yield (line, [(class, caught_by), ...]) for each FINDING line of a self-review log.

    A finding is a class tag in a table row or a list item, AFTER the finding's description. A list
    item or table row that BEGINS with a class (a legend, a summary of repeats) and a prose sentence
    that names a class are not findings. A `by-self` or `by-pi` tag qualifies the class tag just before it,
    so one table row can carry findings caught by different hands; an unqualified class was caught by
    the review.
    """
    for line in text.splitlines():
        s = line.lstrip()
        if not s.startswith(("|", "-", "*")):
            continue
        if re.match(r"[-*]\s*`[a-z]+(?:-[a-z]+)*`", s):     # begins with a class: a legend or a summary,
            continue                                          # never a finding (its class FOLLOWS its description)
        if re.match(r"\|\s*`[a-z]+(?:-[a-z]+)*`\s*\|", s):
            continue
        pairs = []                                # (class, caught_by): a by- tag qualifies the class before it
        for tag in _TAG.findall(line):
            if tag in CLASSES:
                pairs.append([tag, "by-review"])
            elif tag in CAUGHT_BY and pairs:
                pairs[-1][1] = tag
        if pairs:
            yield line, [tuple(p) for p in pairs]


def past_mistakes(case_dir: Path) -> Counter:
    """How many FINDINGS of each class the case's self-review logs tag."""
    counts = Counter()
    for log in sorted((Path(case_dir) / "memory" / "logs").glob("*_Self_Review_*.md")):
        for _line, pairs in findings(log.read_text(errors="replace")):
            counts.update(c for c, _by in pairs)
    return counts


def case_templates(case_dir: Path, pattern: str) -> list[tuple[str, str]]:
    """The case's script templates whose summary line matches `pattern`."""
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        import case_script_index as I
        found = I.templates(Path(case_dir), ROOT, "scripts")
    except Exception:
        return []
    rx = re.compile(pattern, re.I)
    out = []
    for p in found:
        try:
            s = I.summary_of(p) or ""
        except Exception:
            s = ""
        if rx.search(p.name) or rx.search(s):
            out.append((p.name, s))
    return out


def governing_checks(case_dir: Path, paths: list[str]) -> list[str]:
    """The numbered checks whose gates match the step's representative files."""
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        import harness_query as Q
    except Exception:
        return []
    rel_case = Path(case_dir).resolve().relative_to(ROOT.resolve()).as_posix() if Path(case_dir).is_absolute() \
        else Path(case_dir).as_posix()
    seen = []
    for p in paths:
        for num, tool, gate in Q._gate_hits(f"{rel_case}/{p}"):
            if gate != "always" and (num, tool) not in seen:
                seen.append((num, tool))
    return [f"({n}) tools/{t}.py" for n, t in seen]


def bound_memories(case_dir: Path, paths: list[str]) -> list[str]:
    """The memories the edit-time hook binds to the step's representative files."""
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("rgc", ROOT / ".claude/hooks/remind-governing-checks.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
    except Exception:
        return []
    rel_case = Path(case_dir).as_posix().rstrip("/")
    out = []
    for p in paths:
        for line in m.memory_lines(f"{rel_case}/{p}"):
            if line.strip().startswith("REMEMBER") and line not in out:
                out.append(line.strip())
    return out


def phase_of(stem: str):
    """(phase number, phase name) of a PhaseLogger stem, or None; the stem pattern is the log checker's."""
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        import check_calibration_log_conformance as C
    except Exception:
        return None
    m = C._PHASE_STEM.match(stem if stem.endswith(".md") else stem + ".md")
    return (int(m.group("phase")), m.group("name")) if m else None


def phase_skills(phase: int) -> list[str]:
    """The skills a phase log's commit will require (checks C11 and C13), read from that checker."""
    import check_calibration_log_conformance as C
    need = [C._ALWAYS_SKILL]
    if C._PHASE_SKILL.get(phase):
        need.append(C._PHASE_SKILL[phase])
    if phase in C._KB_QUERY_PHASES:
        need.append(C._KB_QUERY_SKILL)
    need.append(C._FIGURE_SKILL)          # required when the log has a figure
    return need


def skill_states(skills) -> dict:
    """{skill: state} against this session's newest compaction, from the skill-claims check's reading."""
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        import check_skill_claims as S
        invoked, pos, boundary, n = S.invoked_skills()
    except Exception:
        return {s: "unknown (no session transcript read)" for s in skills}
    if not n:
        return {s: "unknown (no session transcript read)" for s in skills}
    out = {}
    for s in skills:
        if s not in invoked:
            out[s] = "NOT INVOKED this session: load it now"
        elif boundary >= 0 and pos.get(s, -1) < boundary:
            out[s] = "STALE: last invoked before the newest compaction, so its text is gone; reload it now"
        else:
            out[s] = "loaded since the newest compaction"
    return out


def model_of_case(case_dir: Path):
    """The model key of a case folder, from its prefix (`tools/create_use_case.py`), or None."""
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        import create_use_case as cuc
        prefix = Path(case_dir).name.split("_", 1)[0]
        return next((m for m in cuc.known_models() if cuc._read_prefix(m) == prefix), None)
    except Exception:
        return None


def phase_tools(case_dir: Path, phase: int, name: str, k: int = 5) -> list[str]:
    """The capability index's nearest phase scripts and templates for this phase and model."""
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        import capability_lookup as L
        idx = L.load_index()
        model = model_of_case(case_dir)
        model = model if model in idx.get("models", []) else None
        syn, case = L.load_synonyms(), Path(case_dir).name
        # The case's and the model's templates first (figure and analysis scripts to copy and adapt),
        # then the A2MC-level phase scripts; one ranking lets the many generic scripts crowd out the
        # case's own templates.
        hits = L.lookup("phase %d %s figure analysis" % (phase, name), idx["entries"], model=model, case=case,
                        kinds={"case_template", "model_template"}, k=k, synonyms=syn)
        hits += L.lookup("phase %d %s" % (phase, name), idx["entries"], model=model, case=case,
                         kinds={"phase_script"}, k=2, synonyms=syn)
        return [L.line(r, model) for r in hits]
    except Exception:
        return []


def phase_block(case_dir: Path, stem: str) -> list[str]:
    """The lines a phase stem adds: the skills its commit will require, the phase's tools, Phase 3's search."""
    ph = phase_of(stem)
    if not ph:
        return []
    phase, name = ph
    lines = ["Phase %d (%s): the commit will require these skills on the log's Skills line (checks C11 and C13, "
             "tools/check_calibration_log_conformance.py). Load each NOW, not when the log is written:" % (phase, name)]
    for s, state in skill_states(phase_skills(phase)).items():
        lines.append("  - %s%s: %s" % (s, " (when the log has a figure; load before the first savefig)"
                                        if s == "plotting" else "", state))
    tools = phase_tools(case_dir, phase, name)
    if tools:
        lines.append("Tools and templates for this phase (tools/capability_lookup.py, nearest tier first):")
        for t in tools:
            lines += ["  " + x for x in t.splitlines()]
    if phase == 3:
        lines.append("Before naming a cause in the model's structure (a layer, a clamp, a switch), search earlier work:")
        lines.append("  - ~/a2mc_env/bin/python tools/prior_art.py <the mechanism's nouns> --site %s --all-streams "
                     "(it also reads every same-model case's model-evolution records)" % Path(case_dir).name)
    return lines


def kind_skills(kind: str, case_dir: Path, stem: str = "<stem>") -> list[str]:
    """The kind's `load` skills that exist, `{model}` filled; those a phase stem's block lists are left out."""
    out, model = [], None
    for s in KINDS[kind].get("load", []):
        if "{model}" in s:
            model = model or model_of_case(case_dir)
            if not model:
                continue
            s = s.replace("{model}", model)
        if (ROOT / ".claude" / "skills" / s / "SKILL.md").is_file() and s not in out:
            out.append(s)
    ph = phase_of(stem)
    if ph:
        covered = set(phase_skills(ph[0]))
        out = [s for s in out if s not in covered]
    return out


def load_block(kind: str, case_dir: Path, stem: str = "<stem>") -> list[str]:
    """The kind's own skills, each marked against this session's newest compaction."""
    want = kind_skills(kind, case_dir, stem)
    if not want:
        return []
    lines = ["Load these NOW, before the step's first file (a log's Skills line is judged against this "
             "session's loads, check 12, tools/check_skill_claims.py):"]
    lines += ["  - %s: %s" % (s, state) for s, state in skill_states(want).items()]
    return lines


def render(kind: str, case_dir: Path, stem: str = "<stem>") -> str:
    k = KINDS[kind]
    paths = [p.replace("{stem}", stem) for p in k["paths"]]
    lines = [f"PREFLIGHT -- a {kind} step in {case_dir}", "", "Procedure (skills): " + ", ".join(k["skills"]),
             "Definition of done:"]
    lines += [f"  - {d.replace('{stem}', stem)}" for d in k["do"]]
    lines += phase_block(case_dir, stem)
    lines += load_block(kind, case_dir, stem)
    tpl = case_templates(case_dir, k["templates"])
    if tpl:
        lines.append("Start from these case templates (scripts/):")
        lines += [f"  - {n}: {s}" for n, s in tpl]
    mems = bound_memories(case_dir, paths)
    if mems:
        lines.append("Memories bound to this kind of file:")
        lines += [f"  - {m}" for m in mems]
    chk = governing_checks(case_dir, paths)
    if chk:
        lines.append("Checks that will refuse the commit: " + ", ".join(chk))
    past = past_mistakes(case_dir)
    if past:
        mine = [(c, past[c]) for c in k["classes"] if past[c]]
        rest = [(c, n) for c, n in past.most_common() if c not in k["classes"]]
        lines.append("This case's self-reviews already caught, in steps like this one:")
        lines += [f"  - {c}, {n} finding(s): {CLASSES[c][0]}" for c, n in mine] or ["  - none of this kind's classes"]
        if rest:
            lines.append("  and in other kinds of step: " + ", ".join(f"{c} {n}" for c, n in rest))
    else:
        lines.append("This case has no self-review log yet.")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--kind", choices=sorted(KINDS))
    ap.add_argument("--case", type=Path, help="use_cases/<Model>_<Case>")
    ap.add_argument("--stem", default="<stem>", help="the phase_results stem the step writes into")
    ap.add_argument("--list", action="store_true", help="list the kinds and the mistake classes")
    a = ap.parse_args(argv)
    if a.list or not a.kind:
        print("kinds: " + ", ".join(sorted(KINDS)))
        print("mistake classes:")
        for c, (d, w) in CLASSES.items():
            print(f"  {c} (-{w}): {d}")
        return 0
    if not a.case or not (ROOT / a.case).is_dir() and not a.case.is_dir():
        ap.error("--case must name a case folder, e.g. use_cases/EcoSIM_Lusignan")
    print(render(a.kind, a.case, a.stem))
    return 0


if __name__ == "__main__":
    sys.exit(main())
