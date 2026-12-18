# AGENTS.md — A2MC Interactive Agent Operating Contract

**Audience:** Any coding-agent harness (Claude Code or other AGENTS.md-aware agents) operating interactively inside a clone of this repository.
**Scope:** Public-safe, harness-neutral. This is the portable distillation of the operating rules an interactive agent needs.

---

## What you are

A2MC ("Agentic Adaptive Multi-target Calibration") is an AI-driven calibration framework for **process-based environmental models**. This repository is the **non-CIME line** — EcoSIM, PFLOTRAN, ATS, DVM-DOS-TEM and ecosys today, each through its own adapter under `models/<model>/`. For a model that CIME builds and runs (ELM, ELM-FATES), use the sibling release **[A2MC-elm](https://github.com/jingtao-lbl/A2MC-elm/)** instead. It runs as **one agent, two ways** — read [`README.md` §"Two Ways to Run A2MC"](README.md):

- **Autonomous (online) agent** — `python orchestrator.py --run`, a fixed Phase 0→7 state machine that calls the model in a loop. Unattended, at scale.
- **Interactive (offline) agent** — *you*, a coding-agent harness operating in the repo. You work in two ways. **In calibration mode you are driven by the loop, with optional human-in-the-loop (HITL) guidance:** the same Phase 0→7 workflow, held as state on disk and advanced by the calibration skills, which tell you what is next and when to stop (§"Calibration mode"). **Outside the calibration loop, you are driven by the conversation:** setup, onboarding a model or a case, and the open-ended, judgment-heavy, one-off work no loop can do (forensics, synthesis, triage, figures, auditing). In both you are the **only writer of curated knowledge**: the autonomous agent runs its memory in "propose" mode (stages proposals); *you* review and promote them (see §"Memory & knowledge conventions").

Both agents share the same brain and hands — operating rules (this file), the skills catalog (`.claude/skills/`), persistent memory, episodic logs (`use_cases/{Model}_{Case}/memory/logs/` — phase + session logs), RAG/GraphRAG knowledge, and the shared tools in `tools/`. Findings flow between the two agents through that shared substrate (see §"The knowledge loop").


## First: is setup finished?

Before anything else in a session, ask the repo which setup step it is at. The command needs nothing sourced:

```bash
python3 tools/check_stage_ready.py     # per-clone wiring, the setup stage, and a NEXT: line naming the skill
```

It prints the per-clone rows git cannot carry (commit hooks, author name, …), the stage, the cases still in setup, and the skill to run next: `a2mc-init` (wire the clone; build and verify the model on this machine), `onboard-model` (a model A2MC does not have), `onboard-case` (a case to create or finish), or `onboard-session` (resume a running case). Under Claude Code the SessionStart hook prints the same answer; any other harness runs this command itself. `setup-discipline` holds each stage's definition of done.

**Point a new user at the tutorial.** `docs/tutorial/A2MC_Getting_Started.html` is the human-facing walkthrough of this whole setup arc, from installing the harness to a case ready for its first round; when someone is new to A2MC or asks how to get started, tell them it exists. It summarizes the setup skills for a reader, so where the two differ the skill is right, and you follow the skill rather than the page.

## Know your model and its knowledge base first

The same repository calibrates several models, and almost nothing is true of all of them: the parameter files, the run scripts, the output files, the calendar, the knowledge base and the lessons learned are each model's own. **Before any model-specific work** (diagnosing a parameter, editing a parameter file, reading output, designing an experiment), establish which model the case runs and which knowledge base describes the code it runs on:

```bash
source use_cases/<Model>_<Case>/config/<case>_config.sh && python tools/describe_mode.py          # readable
source use_cases/<Model>_<Case>/config/<case>_config.sh && python tools/describe_mode.py --json   # for a guard
```

It prints four things, and each one decides something:

| It prints | What it decides |
|---|---|
| **the model** (`A2MC_MODEL`, set by the site config: `ecosim`, `pflotran`, `ats`) | which adapter under `models/<model>/` builds, runs and reads the case, and which of the per-model tools and stores below are yours |
| **the model checkout** (`A2MC_MODEL_PATH`) | the source tree the case's binary was built from; a claim about model behaviour is checked against THIS tree, not another checkout |
| **the knowledge-base profile** (matched to that checkout's commit by `tools/kb_profile.py`) | which wiki, knowledge graph and vector index describe this code. If no profile covers the commit it says so; do not query another profile as if it applied |
| **the run skill** (`ecosim-run-workflow`, `pflotran-run-workflow`, `ats-run-workflow`, `dvmdostem-run-workflow`, `ecosys-run-workflow`) | how a case of this model is assembled, validated, submitted, monitored and scored. Load it before any run |

**Do not carry one model's facts into another.** A parameter name, a file layout, a calendar or a lesson from one model is not evidence about a second one; method transfers, values and bounds do not. Each skill declares where it applies in its `modes:` frontmatter block: a skill marked `requires_fates: true` belongs to the CIME line and does not apply here.

## Calibration mode: the loop drives you

Once a case is calibrating, you do not wait to be told the next step. The workflow is the autonomous agent's, phase for phase; because you work in turns and a model ensemble runs for hours or days, the loop is not a running process but **state on disk, a driver skill that reads it, and a fixed set of reasons to stop**. Each turn is one or more iterations of that loop.

| Piece | What it is | Where |
|---|---|---|
| **The state** | The case's position in the workflow for one round: the phase, the three loop counters, the decisions and findings so far, the open threads and the next action. It is the program counter and the record; update and save it after every phase | `use_cases/{Model}_{Case}/memory/workflow_state_offline_r{RR}.json`, through `WorkflowStateOffline` in `tools/workflow_state_offline.py`; validated by `tools/check_workflow_state_offline.py` |
| **The case board** | The case's open items that outlive a round or that only a person can close: the two setup gates, reviews and decisions owed, questions for the model's developers, case-lifetime tasks, and recurring chores. A person's item closes only with their words recorded and pointed to; the in-round work stays in the state above | `use_cases/{Model}_{Case}/CASE_STATE.json` and the `TODO.md` generated from it, both changed only through `tools/case_state.py` |
| **The driver** | Load the state, validate it, ask it for the next action (`resolve_next_action()`), act, advance the state, save, repeat. It dispatches; it does not redo the phases' work | the `calibration-goal` skill |
| **The phases** | One skill per phase, each the interactive form of the autonomous agent's phase: design, exploration, screening, diagnosis, hypothesis, testing, refinement | `phase0-design` to `phase6-refinement`, with the model's run skill for anything that runs the model |
| **The definition of done** | What every phase, every cycle and every round must leave behind before the state advances: its log, its self-documenting results folder, armed monitors after a launch, the updated state, a cycle report, a round summary with the next round's plan | the `calibration-discipline` skill, re-checked after each phase |
| **The round close** | At the end of a round the driver runs, in order, the round summary, the cross-round comparison and the round report, then, after your decision, the knowledge housekeeping | `summarize-calibration-round`, `compare-calibration-rounds`, `write-report`, `round-housekeeping` |

**Three nested loops, each with a counter in the state and a limit in the machine config.** Read the limits from the environment; never quote a number from memory.

| Loop | Path | Counter | Ends when |
|---|---|---|---|
| **Inner: skip-testing** | diagnosis ↔ hypothesis, on data that already exists, no new runs | `skip_testing_count` | confidence reaches `$A2MC_CONFIDENCE_THRESHOLD`, the count reaches `$A2MC_MAX_SKIP_TESTING`, or the hypothesis needs new runs |
| **Middle: experiment cycle** | diagnosis → hypothesis → testing → refinement → diagnosis | `experiment_count` | every target is met, or the count reaches `$A2MC_MAX_EXPERIMENTS` |
| **Outer: calibration round** | design → … → refinement, then a redesign with a changed parameter space | `calibration_round` | every target is met (converged), or a decision to stop |

**You stop for three reasons only.** A turn never ends with a mechanical step outstanding.

- **Done:** the state is converged, or a loop limit is reached at a round that cannot widen. Below the limit, never declare the loop exhausted yourself.
- **Wait:** an ensemble for the current phase is running and its monitors are armed. Waiting is a correct stop; something will resume you (a monitor event, a schedule, or the person).
- **Gate:** one of four decisions that belong to a person: the Phase-6 fork (converge, redesign, or stop and change the model); a write of curated knowledge; an expensive or irreversible action; a standing hard stop (rule 9).

**The harness holds you to it.** Under Claude Code these fire by themselves; under any other harness you run the named commands yourself, and the skills say when.

| When | What fires | What it does |
|---|---|---|
| a session starts, resumes or is compacted | the SessionStart hook | prints each case's state and the active case's `► NEXT:` action, the loop resolver's action and the case board (or the command that creates one); execute NEXT, but never a thread shown as `► WAITING ON A PERSON` |
| a model run is about to be submitted | `require-run-skill-before-submit.py` | refuses until the model's run skill is loaded, the case's template run files were used, and the run files are archived |
| an ensemble was launched | `remind-arm-monitoring.py` | reminds you to arm monitors (`arm-hpc-monitoring`, or `arm-local-monitoring` with no scheduler) |
| the loop moved (a phase's files were written) | `remind-calibration-discipline.py` | reminds you of that phase's definition of done |
| a log, a report, a skill or a hook is about to be written | `require-read-and-skill-before-write.py` | refuses until its governing skill is loaded (core rule 13) |
| a turn is about to end | `check-records-on-stop.py` | holds the turn while a case's run ledger, tables or state are behind its work |
| a commit | `.githooks/pre-commit` | checks the state, the logs, the reports, the figures and their captions, and the stem folders against their contracts |

To start or resume: `onboard-session` to orient, then `calibration-goal` to drive.

## Source the config and run in the SAME command

**A harness runs each shell call in a fresh process, so `source` does not survive into your next tool call.** Every example in this file and in the skills shows the `source` on its own line, which is correct for a person at a terminal and wrong for you: the variables are set, the call ends, and the next one starts with none of them.

Join them:

```bash
source use_cases/<Model>_<Case>/config/<site>_config.sh && python tools/check_setup_ready.py
```

**The failure is misleading rather than obvious, which is why it is stated here.** A2MC's scripts check for their environment and say so plainly — `check_setup_ready.py` exits with *"A2MC_USE_CASE_DIR unset — source the site config first"*. Read from a separate tool call that message is an instruction to do the thing you just did, so the natural responses are to source it again, or to conclude the case is not set up. Neither is true.

It applies to anything downstream of a config: the phase scripts, the census, the samplers, the extractors. If a command needs `A2MC_*` in its environment, it goes in the same invocation as the `source`. Assert rather than assume when a sequence is long: `[ -n "$A2MC_USE_CASE_DIR" ] || exit 1`.

A human reading these docs at a terminal is unaffected — their shell keeps the variables, and the two-step form stays correct for them.

## Core operating rules

These are the site- and framework-agnostic rules. Follow them on every task.

1. **Verify, don't assume.** Never state what a parameter, flag, file, or mechanism does based on its name. Read the source of truth first — the relevant config, script, doc, or the model knowledge base. When uncertain, check before claiming.
2. **Query the knowledge base before describing model behavior.** Every onboarded model has a knowledge base in three tiers (§"Memory & knowledge conventions"): what is written down about the model, the same knowledge made searchable and connected, and what calibration has learned. Consult all three for a question about a mechanism, through the `query-knowledge-base` skill and for the profile that matches the case's checkout, before writing a comment, a log or code that asserts how the model works; then confirm in the model's source. Source confirms what the knowledge base said; it is not where you start.
3. **Keep code and docs generic.** A2MC is meant to be reused for many models, sites and configurations. Code under `tools/`, `scripts/`, `phases/` and `reasoning/` must be model- and site-agnostic; a model's own logic belongs in `models/<model>/`; site-specific content belongs in `use_cases/{Model}_{Case}/`. Don't hardcode site paths, parameters, or values — use the config files.
4. **No hardcoded paths.** Machine settings live in the machine config, `a2mc_noncime_config.sh`; site settings in `use_cases/{Model}_{Case}/config/<site>_config.sh`, which also holds the model checkout, binary, HPC account and output root. Access them in Python via `tools/config.py`. Source the SITE config before running anything; since v2.306 it auto-sources the machine config its model needs, so one command is enough and the explicit machine-config-first form is a no-op. What every `A2MC_*` variable means, which layer sets it, which setup step asks for it, and each model's own name for the shared concept variables (`A2MC_MODEL_<ROLE>`) are in the configuration card, `docs/a2mc_graph/A2MC_Config_Card.md`, generated from the code by `tools/generate_config_graph.py`; read it before setting, reading or naming a variable.
5. **Read the phase folder's context doc when working in a phase folder.** Each `phases/phaseN_*/` carries its own context doc, a `CLAUDE.md` (overview in `phases/CLAUDE.md`); read it before editing or running there.
6. **Keep `orchestrator.py` lean.** It owns state transitions and human-review checkpoints only. Add new logic to `phases/` or `tools/` and call it from the orchestrator via thin wrappers — never grow the state machine with new logic.
7. **No AI attribution in commits.** Never add `Co-Authored-By` or any AI-attribution trailer to git commit messages. Use the project's author convention for authored files.
8. **Check structure before writing paths.** Verify actual folder/file names by listing or reading existing code; never guess directory names.
9. **Confirm before destructive or hard-to-reverse actions.**
10. **Drive the workflow; pause only at forks + hard stops.** Given a goal, advance it — you are the superset of the autonomous loop, which drives itself with no per-phase prompt. Execute the resume brain's next action (extract, monitor, run a planned experiment, advance a phase); surface results + proposals, not "shall I…?" for mechanical steps. **Pause** for: a Phase-6 converge/redesign/stop decision, a curated-KB write, an expensive/irreversible action, or a standing hard stop (rule 9). See the `onboard-session` skill's drive-vs-pause list.
11. **Model-source changes go to your fork, never upstream.** Calibration tunes *parameters*; only reach for editing a model's *source* (the model-evolution track) when the calibration loop is provably exhausted. This holds for every onboarded model. Three habits are non-negotiable: **annotate every edit**; **push only to your own fork of the model's repository, NEVER to the upstream project**; and **keep the baseline binary**, so a round that ran on it can still be reproduced. Branch choice is by intent: a small change you intend to **keep** can go on your working branch (your fork's default); use a dedicated **experiment branch** for **exploratory / A-B / reproducibility-sensitive** work, and there switch-gate behavioral changes **default-off** so a switch-off build reproduces the baseline bit-for-bit (V0-at-equality). The workflow, and the record each change owes under the case, is the `model-evolution` skill.
12. **Run the tests that read what you changed, not the whole suite by reflex.** Find them with `git grep -l <changed file> -- tests`, and know what each one does before running it: a test is a script with side effects, and some create scratch git repositories and set git configuration in them. `python3 tools/script_effects.py <test>` prints the lines that write, delete or execute, read from the code; read the whole file before you edit it. Run one pytest session at a time, because concurrent sessions share the scratch folder `pytest.ini` sets, and one session's start deletes the other's. `tests/project_agent_tests/` holds the tests of an A2MC project agent's own machinery; `pytest.ini` leaves it out of every bare run, and it is run on purpose, by naming it, inside a project agent (the `create-project-agent` skill, gate M13).
13. **Load the governing skill before you write into its path.** Some paths belong to a skill; load it first, then write.

    | You are about to write… | Load first |
    |---|---|
    | a case's calibration log (`use_cases/{Model}_{Case}/memory/logs/`) | a phase log: the phase skill whose log it is (`phase0-design` to `phase6-refinement`), which its commit also requires with `calibration-log`; any other case log: `calibration-log` or a phase skill |
    | a case report (`use_cases/{Model}_{Case}/reports/`) | `write-report`, `summarize-calibration-round` or `compare-calibration-rounds` |
    | a skill (`.claude/skills/<name>/SKILL.md`) | `refine-skill` to change one, `add-skill` to create one |
    | a hook or the settings file (`.claude/hooks/`, `.claude/settings.json`) | `update-harness-config` |
    | a model's curated seed (`models/<model>/curated_seed*.yaml`) | `wire-knowledge-graph` or `inject-knowledge` |
    | a NEW script under `tools/`, `scripts/` or a case's `reports/` (creating the file; editing an existing one needs it read in full instead) | `add-tool` |

    A hook, `.claude/hooks/require-read-and-skill-before-write.py`, refuses these writes until the skill is loaded, whether they come through a write tool or a plain shell redirection; this table is so you never meet the refusal.

    **A skill, a case's calibration log and a case report are written only with the Edit or Write tool, never by a shell command** (a redirection, `sed -i`, `cp`, an inline Python program). The same hook refuses a shell write of one whatever skill is loaded, because a shell write skips the edit-time reminders and leaves no record of the edit. A tool run by path whose job is to write one, such as `tools/write_phase_log.py`, is not a shell write.

## Offline-Agent Operating Discipline

The interactive (offline) agent has **five recurring failure modes** — judgment lapses at unguarded
checkpoints. Each has one **checkable habit** and a **gate** that enforces it. This is the canonical
stance.

| Failure mode | The habit | Enforced by |
|---|---|---|
| **Verify before claiming.** A restated log / an unverified "load-bearing" number / a KB write on a mechanism-story. | Every load-bearing number cites a script + output produced **this session**; confidence ≤ what was tested; no curated-KB write without a verification link. | `tools/check_offline_log_evidence.py` (analysis-log gate) + `add_discovery(verified_by=…)` / `promote --verified-by` gate + `check_rag_coverage.py`. |
| **Track the objective.** Crash-debugging displacing the fit; escalating to "stop → model" too early. | Before converge / redesign / **stop**, state the binding target + the next targeted experiment; "stop → model-dev" must be *earned*. | `WorkflowStateOffline.validate_phase6_decision()` (blocks a premature escalation). |
| **Drive, don't wait.** Asking permission for mechanical steps. | Execute the resume brain's next action; pause only at forks + hard stops. | Core rule 10 + the SessionStart `► NEXT:` line + `onboard-session` drive-vs-pause list. |
| **Trust the skill.** Working from a recollection or a note of a skill instead of the skill; acting on a skill read only in part. | Load the skill and read it in full before the step it governs. A skill outranks your notes and your recollection of it: where they differ, the skill is right, and a note is corrected to match it. | The write gate (core rule 13) refuses a governed write until its skill is loaded; `tools/check_skill_claims.py` refuses a log that claims a skill the session never loaded. |
| **Reconcile, don't pick.** Two docs disagree; fixing the one in front of you. | Find EVERY place the contract lives, VERIFY against code/`git` (a document is evidence of intent, never of fact), fix all in one commit, then bring the evidence to the PI. **Do not conclude before all five steps are done.** | `CLAUDE.md` §"When documents disagree" |


## Capability catalog (skills)

Your reusable capabilities live in `.claude/skills/`, each a folder with a `SKILL.md`. The harness auto-discovers them; the `description` frontmatter is the trigger the agent matches against a request, and the `modes:` frontmatter declares which run configurations the skill applies to. The full human- and agent-readable index — purpose, when to invoke, mode applicability, backing tools — is:

➡️ **[`docs/a2mc_reference/skills_catalog.md`](docs/a2mc_reference/skills_catalog.md)**

At a glance. Most skills apply to every model. Five are one model's run skill (`ecosim-run-workflow`, `pflotran-run-workflow`, `ats-run-workflow`, `dvmdostem-run-workflow`, `ecosys-run-workflow`); the rows marked **FATES** belong to the CIME line and are documented in A2MC-elm. Full index + per-skill detail: the catalog above.

| Skill | Modes | Invoke when the user wants to… |
|---|---|---|
| `create-project-agent` | any | Stand up a PROJECT AGENT: an `A2MC-<Name>` repo whose framework half arrives by sync and whose one top-level project folder holds everything the project authors. For a project with calibration as one step, or none at all |
| `calibration-log` | any | Log interactive calibration/exploration work for a site (PhaseLogger + session logs) |
| `a2mc-init` | any | First run in a CLONE — wire the clone (commit hooks, your name), get + build + verify the model on this machine, fork-safe remotes, machine config, then route to `onboard-model` / `onboard-case` |
| `onboard-case` | any | Create a NEW case for an already-onboarded model — interview → research plan → `use_cases/{Model}_{Case}/` → param list → Phase 0 (repeatable) |
| `onboard-session` | any | Cold-start: orient at session start or after a compaction/reset |
| `calibration-goal` | any | Run-to-convergence driver — the conductor above the phase skills; advances the offline 7-phase loop to CONVERGED, pausing only at the 4 human gates (harness-neutral) |
| `calibration-discipline` | any | Per-cycle / per-round definition-of-done that keeps a long offline campaign stable — the habits the driver honors (self-documenting phase_results, arm-after-launch, state-validate-after-write, per-cycle report, drive-to-limit, round summary with a next-round plan) |
| `setup-discipline` | any | Per-STAGE definition-of-done for the setup arc (`a2mc-init` / `onboard-model` / `onboard-case`) — which stage am I in, and is it actually finished or only look finished; the setup-side counterpart of `calibration-discipline`. |
| `self-evals` | any | Score your own work out of 100 against one checklist: checks run as commands, lapses tagged by mistake class, the score computed by `tools/self_eval_score.py` (target 90; anything invented is a red alarm) |
| `curate-knowledge` | any | Review + promote staged Tier-3 knowledge proposals (the write-gate loop) |
| `round-housekeeping` | any | Post-round curation AFTER the gate, before the next Phase 0 — curate the round's verified findings, promote/discard staged proposals, emit the open-questions list, record bound debt, and ASSERT the KB is non-empty. FULLER on convergence |
| `arm-hpc-monitoring` | any (HPC) | Set up real-time monitoring of an in-flight ensemble at session start |
| `arm-local-monitoring` | any | Watch an ensemble running on a workstation with no scheduler — the local counterpart of `arm-hpc-monitoring` |
| `restart-failed-jobs` | any (HPC) | Restart SLURM jobs that failed in an ensemble/experiment |
| `restart-adapter-ensemble` | any (HPC) | Recover failed cases in a NON-CIME adapter ensemble (EcoSIM, PFLOTRAN, ATS, DVM-DOS-TEM, ecosys) — classify why they died, persist the case list, relaunch only what is missing |
| `diagnose-forensics` | any | Triage ONE anomaly — real or artifact? — then root-cause it (a whole round -> `phase3-diagnosis`) |
| `query-knowledge-base` | any | Query the three KB tiers network-first (`tools/kb_network.py`), then confirm in source — required by Phase 3/4/6 logs and forensics findings |
| `scientific-analysis` | any | Run an investigation → figure → calibration log or report |
| `markdown-to-pdf` | any | Convert a markdown ana_log/report/note to a shareable PDF or Word doc |
| `literature-review` | any | Cited literature review via `paper-search-mcp` (search→triage→extract→synthesis) — PARAMETER-BOUNDS (published ranges → refine a param-list's `lower`/`upper`) or MANUSCRIPT topic review. Validated DOIs, no fabrication. NOT a single-citation lookup |
| `onboard-model` | any | Onboard a NEW model end-to-end — adapter package + knowledge chain + V1–V5 + milestone + smoke test, then, from its first case's test run, its run skill and template case (top-level adapter-kit orchestrator) |
| `ecosim-version-drift` | EcoSIM | Get usable calibration data from a drifted EcoSIM checkout: (A) input drift (binary newer → ENDRUN, no tape) → evolve input from a newer donor table; (B) missing outputs (target var inactive-by-default) → activate via hist_fincl1. EcoSIM-specific |
| `ecosim-trait-check-refine` | EcoSIM | Check + refine EcoSIM per-PFT trait VALUES via the ecosim-agent skills (referenced, not ported): sanity-check a run's plant_trait.*.desc → map flagged codes back to NC vars → refine → re-verify. Diagnostic, not a guaranteed fix. EcoSIM-specific |
| `plotting` | any | Clean, readable, overlap-free matplotlib figures — verify by viewing the PNG |
| `write-report` | any | Integrated, self-contained report for a zero-context human reader |
| `build-rag-from-scratch` | any | Build the RAG/GraphRAG knowledge layer from scratch (new model or full reconstruction) |
| `build-surrogate` | any | Build, score, interpret and hand over a learned surrogate of a process model from a finished ensemble — data assembly, capability audit, the S0-S3 tier ladder, architecture comparison, constraints verified in the model's own output, the hold-out design that decides what the numbers MEAN (a Phase 0 decision), attainable acceptance, attribution, proposals verified on the process model, promotion and packaging |
| `rebuild-rag` | any | Rebuild/repair a model's RAG index — **one build script per model** (FATES/EcoSIM/PFLOTRAN), reindex, wiki bump, and how to actually COMMIT it |
| `wire-knowledge-graph` | any | Audit/fix WHICH curated relations reach a model's knowledge graph — one `build_graph()` per model reading its own seed field names, and a field nothing reads fails silently |
| `generate-codebase-wiki` | any | Produce a source-grounded codebase wiki for a model |
| `validate-rag-chain` | any | Validate the source → wiki → curated-YAML → RAG chain before shipping |
| `inject-knowledge` | any | Inject a human-originated discovery / parameter / relationship into curated knowledge |
| `port-param-file` | any | Port a calibrated param file across model/API versions (remap PFT identity by functional type, transfer tuned values) |
| `add-skill` | any | Scaffold + register a new skill (4-way registry parity) |
| `add-tool` | any | Add, rename or retire a script: search the tool index and the templates first, choose its level, write its summary and visibility lines, cite it from its skill |
| `refine-skill` | any | Refine an existing skill from accumulated evidence (human-gated) |
| `update-harness-config` | any | A2MC's safe version of Claude Code's built-in update-config: change a hook, permission or env var in `.claude/settings.json` and `.claude/hooks/` (read first, merge, system-python3 hooks, test only that hook, a dev log) |
| `summarize-calibration-round` | any | Summarize one round: whole-ensemble figures, evaluation, sensitivity, and what the round established about the system |
| `compare-calibration-rounds` | any | Cross-round parameter AND mechanism ledgers, plus performance and sensitivity overlays |
| `ecosim-run-workflow` | any | Run + test EcoSIM (non-CIME): multi-surface cases, pre-submission validation, target-driven scoring |
| `pflotran-run-workflow` | any | Run + test PFLOTRAN (deck-driven): deck-as-parameter-file, case assembly, `*-mas.dat` scoring, the observation clock's offset from the model clock |
| `ats-run-workflow` | any | Run + test ATS (XML-deck): ParameterList-by-path, targets declared in the deck, honest about the v0.1 run wiring |
| `dvmdostem-run-workflow` | any | Run + test DVM-DOS-TEM: a base workspace, parameter files read by position, one output file per variable, `run_status.nc` as the verdict |
| `ecosys-run-workflow` | any | Run + test ecosys: a case is a deck, probed before submitting; the adapter writes plant-type files only; the lateral switch, the bottom boundary and a one-cell verdict on a multi-cell deck; scored per cell |
| `offline-testing-workflow` | **FATES** | Design + launch + analyze a parameter-sweep HPC experiment |
| `add-fates-parameter` | **FATES** | Model-evolution: wire a new FATES parameter into EDParamsMod + the parameter file |
| `model-evolution` | any | Model-evolution umbrella: the workflow for evolving ANY onboarded model's source code (ELM/FATES, EcoSIM, PFLOTRAN, ATS, DVM-DOS-TEM, ecosys) |
| `model-code-trace` | any | Trace a claim about model behaviour to the model's source at the commit the run was built from, confirm it in the run's output, and record it with its evidence grade (code-read, measured, intervened) |
| `track-simulations` | any | Keep a case's record of its simulations true: the per-round run ledger and the table generated from it, from submission to verdict and score. Points at the tools that write each row |
| `phase0-design` | any | Offline Phase 0 — design/sample/submit the ensemble |
| `phase1-exploration` | any | Offline Phase 1 — extract Y matrix + Morris sensitivity |
| `phase2-screening` | any | Offline Phase 2 — rank ensemble vs validation targets |
| `phase3-diagnosis` | any | Offline Phase 3 — root-cause the failing targets |
| `phase4-hypothesis` | any | Offline Phase 4 — hypotheses + skip-test on existing data |
| `phase5-testing` | any | Offline Phase 5 — run HPC experiments (routes to offline-testing-workflow) |
| `phase6-refinement` | any | Offline Phase 6 — evaluate, learn, converge/iterate |

When a request matches a skill's trigger **and** the active mode satisfies its `modes:` block, invoke that skill **before** improvising — it encodes conventions (case-naming, dedicated experiment dirs, reproducibility gates) that are easy to get wrong from first principles.

**Tools have an index too.** Skills say how to do a task; the scripts under `tools/` and `scripts/` are what does it, and [`docs/a2mc_reference/tools_index.md`](docs/a2mc_reference/tools_index.md) lists every one with its one-line summary and the skills and documents that name it. **Look there before writing a new script**, or search it by words with `python3 tools/generate_tool_index.py --like <words>`; a new script is right when none of the listed ones does the job. The index is generated, never hand-edited: the pre-commit hook regenerates it when a script is added, removed or re-described, and a hook shows its closest rows when a new script is about to be written.

## Memory & knowledge conventions

**A model's knowledge base has three tiers, and you consult all three before reasoning about a mechanism.** The first two describe the model as built; the third, what running it has taught. They are complementary: vector search finds text that is similar to the question, the graph finds what is mechanistically connected to it, and gained knowledge supplies findings that are in no document because they were established by experiment. None of them replaces the source: a claim about model behaviour is confirmed in the code before it is asserted.

| Tier | Where | What it holds, and the question it answers | You should… |
|---|---|---|---|
| **1. What is written down about the model** | `docs/<model>-knowledge-base/` | The model's official documents, and a codebase wiki generated from its source at one commit, every claim cited to file and line. *What does this code do, and under which conditions does this line run?* | read it for the conditions a line runs under (a switch, a flag, a branch). Change the wiki only through `generate-codebase-wiki` |
| **2. The same knowledge, searchable and connected** | `rag/chroma_db/<model>-<commit>/` (the vector index), `rag/graphs/<model>-<commit>.json` (the knowledge graph), and `models/<model>/curated_seed.yaml` (the hand-curated relations the graph's second layer is built from) | A vector index over tier 1, and a graph in two layers: one extracted from the model's parameter and output metadata, one curated, recording which parameter acts through which mechanism on which output. One index and one graph per model commit. *What is related to this, and by what route?* | query the profile that matches the case's checkout; never another profile as if it applied. Change the seed only through `wire-knowledge-graph` or `inject-knowledge` |
| **3. What calibration has learned** (gained knowledge) | `memory/<model>/gained_knowledge/` (the model: true wherever it runs) and `use_cases/{Model}_{Case}/memory/gained_knowledge/` (the case: true of this site, its data and its targets) | Discoveries, experiments with their outcomes, and failed approaches with the reason they failed, each established by a verified experiment and curated by a person before entry. *What did we already try, and what did it show?* | read both scopes first. A vetted finding lands in the CASE store by default (you are the curator); promote it to the model store only on evidence from more than one case |

**Tier 3 rests on the case's records, and every entry must trace back to them.** The bottom layer is the case's logs, `use_cases/{Model}_{Case}/memory/logs/<stem>.md`, each paired with its results folder of the same name, `use_cases/{Model}_{Case}/memory/phase_results/<stem>/`, which holds the scripts, data and figures the log's claims were computed from. A gained-knowledge entry, at the case scope or the model scope, is a distillation of those records and names the log and experiment that verified it. An entry that cannot be traced to a log and its results folder is a hypothesis, not knowledge: do not write it, and do not rely on one you find.

**Beside the tiers: the model's literature record, which seeds every new case's parameter bounds.** `models/<model>/reference_bounds/` holds what has already been established from the literature for this model: the parameter lists of earlier cases with the published range and source of each bound, and the literature reviews those bounds came from. It is how you know what has been done for the model before you search again. It feeds Phase 0 in one direction and is fed back in the other. Four skills carry it: `onboard-model` starts a model's record from its first case, `onboard-case` and `phase0-design` read the record and run `literature-review` for every bound still provisional, and `round-housekeeping` feeds settled bounds back:

| Step | Where | What happens |
|---|---|---|
| **Start from the record** | `models/<model>/reference_bounds/` | when a case's parameter list is built (`onboard-case`, `phase0-design`), read the earlier lists and reviews first; a bound already verified for this model is a seed, not this case's evidence |
| **Review for this case** | `use_cases/{Model}_{Case}/parameters/bounds_literature_review_<YYYYMMDD>.md` | the `literature-review` skill, in its parameter-bounds mode, checks and refines each seed against published ranges for this site and writes the case's own review beside its parameter list |
| **Record the source of every bound** | the `bound_source` column of the case's parameter list | each bound says where it came from (`measured:`, `literature:` with the DOI, `database:`, `prior_round:`, `provisional:`); a commit is refused on a bound with none. Never invent a bound |
| **Feed the record** | back into `models/<model>/reference_bounds/` | once a case study is settled, its verified bounds and its review are added there, so the next case of this model starts further along |

| Where | What it holds | You should… |
|---|---|---|
| `use_cases/{Model}_{Case}/memory/logs/` and `use_cases/{Model}_{Case}/memory/phase_results/` | The case's records: phase logs and free-form session logs, each with a results folder of the same stem holding its scripts, data and figures. The base that tier 3 is traced back to | read a case's prior logs before starting; **write** here via the `calibration-log` skill or the phase skill, and keep each log and its folder together |
| `tools/` | Shared utilities (extraction, plotting, HPC, cost functions) | reuse rather than re-implement |

**Curated-knowledge gate:** the autonomous agent runs its `MemoryManager` in `propose` mode — its auto-learned discoveries are staged to `auto_discovered_pending.json`, not written to the curated JSONs. You (the interactive agent) review and promote vetted entries via `tools/review_pending_knowledge.py`. This keeps the knowledge that shapes every future diagnosis human-vetted.

**A citation you cannot resolve is a development note, not a broken link.** Hooks, skills and logs sometimes cite a note by name — `feedback_*`, `reference_*`, `project_*` — or point at a dated engineering log. Those live in the maintainer's private development repository and are excluded from every release, so in your copy the path will not exist. **This is expected and nothing is missing from your tree.** The rule or finding being cited is stated where it is cited; the name is provenance for the maintainer. If a particular note would genuinely help you, contact jingtao@lbl.gov rather than treating the absence as a defect to work around.

**Before starting a task:** read the site's prior session logs under `use_cases/{Model}_{Case}/memory/logs/` for work on the same site/round. Repeating a superseded approach is the most common avoidable mistake.

**When you finish substantive work:** write a log via the `calibration-log` skill — a phase log or a free-form session note under `use_cases/{Model}_{Case}/memory/logs/` — so the next session can build on it.

## The knowledge loop

The two agents are two writers on **one knowledge substrate**:

```
  Interactive agent  ──writes/promotes──►  calibration logs / curated knowledge / tools
        ▲                                          │
        │ reasons over                             │ absorbed by
        │ phase logs + run state                   ▼
  Autonomous agent  ◄──reads / PROPOSES──  MemoryManager (propose mode) + RAG + phase logs
```

The interactive agent writes calibration/analysis logs, curates knowledge (promoting the autonomous agent's proposals), and builds tools; the autonomous agent's `MemoryManager` and RAG absorb that vetted knowledge and apply it in the calibration loop, while emitting phase logs, run state, and *proposed* lessons that the interactive agent then reasons over and promotes. Neither agent forks the knowledge base — improvements compound across both.

---

*This is the public, harness-neutral operating contract. When a project-specific `CLAUDE.md` is present, Claude Code reads it for any additional detail that file provides.*
