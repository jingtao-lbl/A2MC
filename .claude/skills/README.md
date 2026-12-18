# A2MC Project Skills

This directory holds **reusable workflow skills** for the A2MC project — operational patterns distilled from prior session experience so future Claude Code sessions can invoke them by natural-language match rather than reassembling from scattered dev_logs.

## What is a skill?

A skill is a folder under `.claude/skills/` containing a `SKILL.md` with YAML frontmatter:

```yaml
---
name: <skill-name>
visibility: public | private
category: phase | calibration | model-dev | meta | kb-build | authoring
description: <when to use this skill — Claude reads this to decide if it's relevant>
modes:                       # which run configurations this skill applies to
  requires_fates: false      # true => only meaningful when use_fates
  nutrient_pathway: any      # any | eca | rd
  scope: [hpc]               # tags: hpc | analysis | logging | experiment
  summary: "<one-line applicability note>"
gates:                       # optional: the checkers that judge this skill's steps
  - tool: tools/check_x.py   # the checker script
    when: commit             # commit | build | submit | source-read | turn-end | edit
    blocks: true             # whether it refuses
    args: --staged           # optional: the arguments the wiring passes
---

# Skill body — action-oriented instructions
```

A2MC is **model-aware**: it calibrates several models, each with its own adapter, run scripts and
knowledge base. Before model-specific steps a skill should establish the active model, its checkout
and the matching knowledge-base profile (`python tools/describe_mode.py`, after sourcing the case's
site config) and honor its own `modes:` block — skip or branch when the case doesn't satisfy it.

When Claude Code starts in this repo, the skills are auto-discovered. The `description` field is what Claude uses to decide whether to invoke the skill for a given user request — write it as a triggering description, not a summary.

**Frontmatter schema (`name` + `visibility` + `category` required and enum-validated by `tools/check_skill_registry.py`; `description` + `modes` as above):**

| Field | Values | What it means / drives |
|---|---|---|
| `name` | = the skill dir name | the `/<name>` invocation; must match the directory |
| `visibility` | `public` \| `private` | **`private` = A2MC-dev-only, excluded from the public demo** — each sync leg derives its exclude list from this field (a new private skill needs no sync edit), and the skill's registry rows must be wrapped in a private-comment block (stripped from the shipped registries by `filter_private`). `public` ships to the demo. Today's private skills: `log`, `manuscript-writing-style`. |
| `category` | `phase` \| `calibration` \| `model-dev` \| `meta` \| `kb-build` \| `authoring` | machine-readable grouping (mirrors the `skills_catalog.md` groups): `phase` = the 7 offline phase skills; `calibration` = calibration-support utilities; `model-dev` = ELM/FATES source-change skills; `meta` = skill/session management (`add-skill`, `refine-skill`, `onboard-session`, `a2mc-init`); `kb-build` = the RAG/wiki construction pipeline; `authoring` = doc/report/log writing. |
| `gates` (optional) | a list of `tool`, `when`, `blocks`, optional `args` | **the checkers that judge this skill's steps, and when each runs**, so the agent can run the checker on its own work before the gate fires. `when` is the moment something runs it: `commit` = a numbered block in `.githooks/pre-commit`; `build` = a `scripts/build_*` script; `submit`, `source-read`, `turn-end`, `edit` = an agent hook in `.claude/hooks/` registered in `.claude/settings.json` for that event. The field runs nothing. `tools/check_skill_registry.py` (class GATES) refuses a gate whose checker is missing or is not run at the declared moment, and reports a checker the harness runs that no skill declares, against `docs/a2mc_graph/audit_baseline.json`. |

(The schema mirrors the memory-bucket frontmatter idea — metadata worth adding because something reads it: `visibility` drives the sync, both are validated by the drift check.)


## Current skills

Each skill declares a `modes:` block (see below) so the agent can check it against the active
run configuration (`python tools/describe_mode.py`). Most skills are mode-agnostic (`any`); the
FATES Morris-ensemble analysis skill `offline-testing-workflow` is `requires_fates: true` — the
gate keeps it out of ELM-only mode. `summarize-calibration-round` and `compare-calibration-rounds`
were `requires_fates: true` until 2026-08-24 and are now generic: their CONTRACT is model-agnostic
and only the figure/screen BACKEND is per model. This paragraph and the three other registry
surfaces still said FATES for those two until 2026-09-05, so a reader had no way to learn from the
docs that an adapter model could run them.

| Skill | Modes | Triggers when |
|---|---|---|
| [create-project-agent](create-project-agent/SKILL.md) | any | Stand up a PROJECT AGENT: an `A2MC-<Name>` repo whose framework half arrives by sync and whose one top-level project folder holds everything the project authors. Use for a project where calibration is one step among others, or where there is none at all. |
| [calibration-log](calibration-log/SKILL.md) | any | Log interactive calibration/exploration work for a site (PhaseLogger phase logs + free-form session logs). |
| [a2mc-init](a2mc-init/SKILL.md) | any | First run in a CLONE — greet, wire the clone (commit hooks, your name), get + build + verify the model on this machine, offer fork-safe remotes, write the machine config, then route to `onboard-model` / `onboard-case` ("set up A2MC", "get started", "wire up my clone"). |
| [onboard-case](onboard-case/SKILL.md) | any | Create a NEW case/project for an ALREADY-onboarded model — interview → research plan → `use_cases/{Model}_{Case}/` from that model's template → parameter list → preflight → Phase 0 ("set up a new case", "add a site", "calibrate <model> at <site>"). Repeatable. |
| [onboard-session](onboard-session/SKILL.md) | any | Cold-start runbook — orient at session start or after a compaction/reset ("catch up", "where did we leave off"). |
| [calibration-goal](calibration-goal/SKILL.md) | any | The run-to-convergence DRIVER — conductor above the phase skills; advances the offline 7-phase loop to CONVERGED, pausing only at the human gates ("run the calibration", "drive to convergence"). Harness-neutral (docs/43). |
| [calibration-discipline](calibration-discipline/SKILL.md) | any | The per-cycle / per-round DEFINITION OF DONE that keeps a long offline campaign stable — the habits `calibration-goal` must honor (self-documenting `phase_results/{stem}/`, arm-after-launch, state-validate-after-write, per-cycle report, drive-to-limit, and a round summary that proposes the next-round plan). |
| [setup-discipline](setup-discipline/SKILL.md) | any | Per-STAGE definition-of-done for the setup arc (`a2mc-init` / `onboard-model` / `onboard-case`) — which stage am I in, and is it actually finished or only look finished; the setup-side counterpart of `calibration-discipline`. |
| [self-evals](self-evals/SKILL.md) | any | Score your own work out of 100 against ONE checklist: each check run as a command, every lapse tagged with its mistake class (a new script where an existing one did the job, a skill invoked late, an incomplete argument, a claim without data, the knowledge base skipped, anything invented), the score computed by `tools/self_eval_score.py`; target 90, and a red alarm on anything invented |
| [curate-knowledge](curate-knowledge/SKILL.md) | any | Review + promote staged Tier-3 knowledge proposals (the human-in-the-loop half of the memory write gate). |
| [round-housekeeping](round-housekeeping/SKILL.md) | any | POST-ROUND curation, after the Phase-6 gate and before the next Phase 0: curate the round's verified findings, promote or discard staged proposals, emit the open-questions list, record bound debt, and ASSERT the KB is non-empty. FULLER on convergence. |
| [arm-hpc-monitoring](arm-hpc-monitoring/SKILL.md) | any (HPC) | Session starts (or resumes after compaction) while an HPC ensemble is in flight. |
| [arm-local-monitoring](arm-local-monitoring/SKILL.md) | any | Watch an ensemble running on a WORKSTATION with no scheduler — the local counterpart of `arm-hpc-monitoring`; Monitor on the dispatcher log, liveness from the process table, and which of the HPC watcher contract does NOT transfer |
| [restart-failed-jobs](restart-failed-jobs/SKILL.md) | any (HPC) | Jobs failed in an ensemble/experiment and need restart (or archive if model failure). |
| [restart-adapter-ensemble](restart-adapter-ensemble/SKILL.md) | any (HPC) | Recover failed cases in a NON-CIME adapter ensemble (EcoSIM, PFLOTRAN, ATS, DVM-DOS-TEM, ecosys) — classify why they died, persist the case list, relaunch only what is missing. The non-CIME counterpart to `restart-failed-jobs`, whose scripts hardcode ELM's restart glob and CIME's submission path. |
| [diagnose-forensics](diagnose-forensics/SKILL.md) | any | Triage ONE anomaly/outlier/too-good "best" case — real or artifact? — then root-cause it. Reactive and single-case; a whole round's failing targets belong to `phase3-diagnosis`. |
| [query-knowledge-base](query-knowledge-base/SKILL.md) | any | Query the three-tier knowledge base (technical docs and codebase wiki; RAG and the two-layer graph; the two-layer adaptive memory) network-first with `tools/kb_network.py`, then confirm in source. The USE side of the KB; required by Phase 3, 4 and 6 logs and by forensics findings. |
| [scientific-analysis](scientific-analysis/SKILL.md) | any | Manuscript-supporting investigation → figure → free-style calibration log or report (question → data → statistic → figure → evidence). |
| [markdown-to-pdf](markdown-to-pdf/SKILL.md) | any | Convert a markdown ana_log/report/note to a shareable PDF or Word `.docx` via pandoc. Prose, not slide decks (use Marp). |
| [literature-review](literature-review/SKILL.md) | any | Cited literature review via `paper-search-mcp` (search → triage → extract → synthesis). PARAMETER-BOUNDS mode (published value ranges → refine a param list's `lower`/`upper`) or MANUSCRIPT topic review. Validated DOIs, no fabrication. NOT a single-citation lookup. |
| [onboard-model](onboard-model/SKILL.md) | any | Onboard a NEW model (EcoSIM, CLM, ATS, TEM…) end-to-end — questionnaire → `models/<name>/` adapter package → knowledge chain (delegates to build-rag-from-scratch) → V1–V5 → milestone → smoke test → (after the first case's test run) its run skill and template case. Invoke on "onboard/couple/adapt <model> to A2MC", "fork A2MC for my model". |
| [ecosim-version-drift](ecosim-version-drift/SKILL.md) | EcoSIM | Get usable calibration data from a drifted/current EcoSIM checkout — two failure modes: (A) input drift (binary newer than input → ENDRUN, no tape) → evolve the input from a newer donor table; (B) missing outputs (run finished but a target var is inactive-by-default) → activate via hist_fincl1. Invoke on "no tape"/"IEBTYP ENDRUN", after rebuilding EcoSIM, or evaluate/extract KeyError on a target var. EcoSIM-specific. |
| [ecosim-trait-check-refine](ecosim-trait-check-refine/SKILL.md) | EcoSIM | Check + refine EcoSIM per-PFT trait VALUES (appropriateness, not missing vars — that's version-drift) via the developer's ecosim-agent skills (referenced by $MODEL path, NOT ported): run the sanity-check on a run's plant_trait.*.desc → interpret ERROR/WARN → map flagged codes back to the NC vars → refine → re-verify by run. Invoke on a dead/stunted/botanically-wrong plant or vetting a pft input. Diagnostic, not a guaranteed fix. EcoSIM-specific. |
| [plotting](plotting/SKILL.md) | any | Clean, readable, overlap-free matplotlib figures — verify by viewing the saved PNG. |
| [write-report](write-report/SKILL.md) | any | Integrated, self-contained report for a zero-context human reader (facts-first, embedded figures, provenance). |
| [build-rag-from-scratch](build-rag-from-scratch/SKILL.md) | any | Construct the RAG/GraphRAG knowledge layer from scratch (for a new model or a fresh build). |
| [build-surrogate](build-surrogate/SKILL.md) | any | Build, score, interpret and hand over a learned surrogate of a process model from a finished ensemble — data assembly, a capability audit, the S0-S3 tier ladder, architecture comparison, constraints verified in the model's own output, the hold-out design that decides what the numbers MEAN (a Phase 0 decision), the attainability of the acceptance bar, attribution, proposals verified by running the process model, promotion and packaging. Covers BOTH use modes, `offline_search` (calibration accelerator) and `online_inference` (emulator), which gate on different criteria. |
| [rebuild-rag](rebuild-rag/SKILL.md) | any | Rebuild/repair a model's RAG index — **one build script per model** (FATES/EcoSIM/PFLOTRAN), reindex, wiki bump, and how to actually COMMIT it. |
| [wire-knowledge-graph](wire-knowledge-graph/SKILL.md) | any | Audit/fix WHICH curated relations reach a model's knowledge graph — one `build_graph()` per model reading its own seed field names, and a field nothing reads fails silently. |
| [generate-codebase-wiki](generate-codebase-wiki/SKILL.md) | any | Generate a source-grounded codebase wiki for a model. |
| [validate-rag-chain](validate-rag-chain/SKILL.md) | any | Validate the RAG chain with the three validators, in order. |
| [inject-knowledge](inject-knowledge/SKILL.md) | any | Inject curated domain knowledge into the KB via the curated-YAML overlay. |
| [port-param-file](port-param-file/SKILL.md) | any | Port a calibrated/tuned param file across model/API versions (e.g. api-31 `.nc` → api-43 `.json`) — remap PFT identity by functional type, transfer overlapping tuned values. Invoke on "port/migrate/convert params to api-XX". |
| [add-skill](add-skill/SKILL.md) | any | Scaffold + register a new skill (frontmatter + ## Changelog + both registries + drift check). |
| [add-tool](add-tool/SKILL.md) | any | Add, rename or retire a script (a tool, a pipeline, a model or case script): search the tool index and the templates first, choose its level, write its summary and visibility lines, cite it from the skill that owns its step. |
| [refine-skill](refine-skill/SKILL.md) | any | Refine an existing skill from accumulated evidence, human-gated (propose → approve → apply). |
| [update-harness-config](update-harness-config/SKILL.md) | any | A2MC's safe version of Claude Code's built-in update-config: add, change or remove a hook, permission or env var in `.claude/settings.json` and `.claude/hooks/` (read first, merge, system-python3 hooks, test only that hook, a dev log). |
| [summarize-calibration-round](summarize-calibration-round/SKILL.md) | any | One-round summary: ensemble figures + evaluation + sensitivity + the round's MECHANISM inventory → markdown/PDF. |
| [compare-calibration-rounds](compare-calibration-rounds/SKILL.md) | any | Cross-round PARAMETER and MECHANISM ledgers (R1…RN) + performance/sensitivity overlays; required from R1. |
| [ecosim-run-workflow](ecosim-run-workflow/SKILL.md) | any | Run + test EcoSIM (non-CIME): three parameter surfaces, the 4096-byte namelist cliff, validate before submitting, score via the target's own reduce. The EcoSIM counterpart to offline-testing-workflow. |
| [pflotran-run-workflow](pflotran-run-workflow/SKILL.md) | any | Run + test PFLOTRAN (deck-driven): the input deck IS the parameter file, case assembly around an already-written deck, scoring against `*-mas.dat` columns. |
| [ats-run-workflow](ats-run-workflow/SKILL.md) | any | Run + test ATS (XML-deck): a nested Teuchos ParameterList addressed by path, targets declared in the deck's `observations` block; proven by one case's test run, and says which half of the adapter is still v0.1. |
| [ecosys-run-workflow](ecosys-run-workflow/SKILL.md) | any | Run + test ecosys: a case is a deck, built or derived and probed before submitting; the adapter writes plant-type files only; the multi-cell traps (the lateral switch, the bottom boundary, a verdict that reads one cell); scored per cell; proven by one transect case's test runs. |
| [dvmdostem-run-workflow](dvmdostem-run-workflow/SKILL.md) | any | Run + test DVM-DOS-TEM: a base workspace made with the model's tools, a folder of parameter files read by position, one NetCDF file per output variable, `run_status.nc` as the verdict; proven by one case's baseline and corner runs. |
| [offline-testing-workflow](offline-testing-workflow/SKILL.md) | FATES | Design + launch + analyze an offline HPC parameter-sweep experiment on a Morris base case. |
| [add-fates-parameter](add-fates-parameter/SKILL.md) | FATES | Model-evolution: wire a new FATES parameter into EDParamsMod + the parameter file (experiment branch, default-off, V0-at-equality). |
| [model-evolution](model-evolution/SKILL.md) | any | Model-evolution umbrella: the workflow for evolving ANY onboarded model's source — ELM/FATES, EcoSIM, PFLOTRAN, ATS, DVM-DOS-TEM, ecosys (branch, preserve the baseline binary, default-off, paired verify, fork-only push, then bring the knowledge base along). |
| [model-code-trace](model-code-trace/SKILL.md) | any | Trace a claim about model behaviour to the model's source at the commit the run was built from, confirm it in the run's output, and record it with its evidence grade (code-read, measured, intervened). Use before a statement about model behaviour goes into a log, a diagnosis, a caption or a knowledge entry. |
| [track-simulations](track-simulations/SKILL.md) | any | Keep a case's record of its simulations true: the per-round run ledger and the table generated from it, from submission to verdict and score. Points at the tools that write each row. Use when a run is submitted, ends, is cancelled or resubmitted. |
| [phase0-design](phase0-design/SKILL.md) | any | Offline Phase 0 — design/sample/submit the ensemble (analog of `_run_design`). |
| [phase1-exploration](phase1-exploration/SKILL.md) | any | Offline Phase 1 — extract Y matrix + Morris sensitivity. |
| [phase2-screening](phase2-screening/SKILL.md) | any | Offline Phase 2 — rank ensemble vs targets; best/most-targets cases. |
| [phase3-diagnosis](phase3-diagnosis/SKILL.md) | any | Offline Phase 3 — root-cause the failing targets (analog of `reasoning.diagnose`). |
| [phase4-hypothesis](phase4-hypothesis/SKILL.md) | any | Offline Phase 4 — hypotheses + skip-test on existing data. |
| [phase5-testing](phase5-testing/SKILL.md) | any | Offline Phase 5 — run HPC experiments (routes to offline-testing-workflow). |
| [phase6-refinement](phase6-refinement/SKILL.md) | any | Offline Phase 6 — evaluate, learn, converge/iterate. |

## Skills vs dev_logs

| | Skill (`.claude/skills/`) | Dev log (`memory/dev_logs/`) |
|---|---|---|
| Purpose | Reusable WORKFLOW (HOW to do something) | Forensic RECORD (WHY/WHAT happened in one session) |
| Audience | Future Claude sessions (auto-discovered) | Human + future Claude reading session history |
| Tone | Action-oriented; bash blocks ready to paste | Narrative; chronological |
| Lifetime | Long-lived; updated as the workflow evolves | Immutable; written once per session |
| Cross-reference | Skill cites the originating dev_logs for forensic context | Dev_log cites the skill when the workflow was first formalized |

When the same workflow is invoked multiple times across sessions, both records grow:
- The skill accumulates refinements (better filters, anti-patterns learned from new bugs).
- New dev_logs accumulate each session's specific events (which cases failed, which cohort, what was the operator decision).

If a skill's behavior changes substantively (anti-pattern discovered, new step added), record the change in the next session's dev_log AND update the SKILL.md in the same commit.

## Adding a new skill

1. Look for a pattern across ≥ 2 dev_logs that would benefit from consolidation (mention by previous Claude session, repeated bash recipes, scattered decision criteria).
2. Create `<.claude/skills/<kebab-name>/SKILL.md` with YAML frontmatter (`name`, `description`).
3. Body: decision tree → recipes (numbered, with ready-to-run bash) → anti-patterns → cross-references.
4. Add an entry to the `Current skills` table above.
5. Commit on the appropriate branch (per CLAUDE.md Rule #11 — verify branch first).
6. Write a brief dev_log noting why the skill was extracted and from which source logs.

## Skills are branch- and mode-scoped

This `.claude/` directory is tracked in git, so each branch carries its own skill set, and skills must be **mode-aware** rather than assume one model configuration. A manuscript working branch may pin a specific stack (e.g. FATES at one API with one nutrient scheme); `main` is generic and runs many configurations. Don't blindly copy a skill across branches or assume a stack — declare the skill's `modes:` applicability and re-evaluate its recipes against the active tooling and the resolved run configuration (`tools/describe_mode.py`).

## Anti-patterns

- **Do NOT** write a skill that just paraphrases existing CLAUDE.md content. Skills should add value beyond the master context file — typically by capturing operational recipes that don't belong in the always-loaded CLAUDE.md.
- **Do NOT** add a skill for a one-off recipe used in a single session. Wait until the pattern repeats; otherwise the skill rots.
- **Do NOT** put binary blobs (scripts, configs) in `SKILL.md` itself. If a skill needs an accompanying script, add it as a sibling file in the same folder and reference it.
- **Do NOT** make skills depend on session-local Claude state (e.g., specific task IDs, specific Monitor task names). Skills must be reproducible from a cold session.
