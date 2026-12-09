# <Site name> - A2MC use case for DVM-DOS-TEM

**Location:** <where the site is>
**Model:** DVM-DOS-TEM, community type <CMT number and name>, <which pixel of which driving dataset>
**Ecosystem:** <the ecosystem>
**Status:** <planning / set up / round N in progress / complete>

---

## Folder map — and which skill governs each

**Every folder has its own `README.md` naming the skills to use when working in it.** Read that one before touching anything in the folder; this table is only the index.

| folder | purpose | skills that govern it |
|---|---|---|
| [`config/`](config/README.md) | what a session **sources** — site + round configs, the round ledger | that model's run-workflow skill · `phase0-design` · `model-evolution` |
| [`parameters/`](parameters/README.md) | per-round parameter lists and sampled design matrices | `phase0-design` · `literature-review` |
| [`validation/`](validation/README.md) | `targets.yaml` — everything scored, and what is deliberately not | `onboard-case` · `phase6-refinement` · `plotting` |
| [`case_template/`](case_template/README.md) | the files staged into every case | that model's run-workflow skill · `phase0-design` |
| [`scripts/`](scripts/README.md) | canonical script **TEMPLATES** — copied into a phase folder, never run in place | `plotting` · `calibration-discipline` |
| [`memory/logs/`](memory/logs/README.md) | the phase logs — the 3→4→5→6→3 reasoning chain | **`calibration-log`** · the phase skills |
| [`memory/phase_results/`](memory/phase_results/README.md) | self-documenting artifact folders, one per phase, sharing the log's stem | `plotting` · `calibration-log` |
| [`memory/model_evolution/`](memory/model_evolution/README.md) | changes to the MODEL's source, and which round ran which binary | **`model-evolution`** · `log` |
| [`memory/gained_knowledge/`](memory/gained_knowledge/README.md) | the curated KB — and the human gate in front of it | **`curate-knowledge`** · `inject-knowledge` |
| [`memory/run_records_r01.json`](memory/run_records_r01.json) · [`memory/SIMULATIONS_r01.md`](memory/SIMULATIONS_r01.md) | the RUN LEDGER of this round's test runs, pilots, gates, probes and reruns, one file per round, and its table, which `tools/record_run_status.py` rewrites on every ledger write. A run is registered as it is submitted (`tools/submit_run.py`) and settled to the model's verdict when its job ends. A full config-generated Phase-0 ensemble is NOT recorded here: its record is that round's Phase-0 stem folder | **`phase5-testing`** (step 2c) · `phase0-design` · `round-housekeeping` |
| `memory/workflow_state_offline_r{RR}.json` *(not shipped)* | the offline resume state: position, decisions, open threads. Written by `tools/workflow_state_offline.py` from Phase 0 on, and deliberately ABSENT from a template: the setup-stage router reads its presence as "setup is done", so a shipped one would make a new case look past setup | **`calibration-goal`** · `onboard-session` |
| `CASE_STATE.json` · `TODO.md` *(not shipped)* | the case BOARD and the to-do list generated from it: the open items that outlive a round or that only a person can close (the setup gates, reviews, decisions, questions for the model's developers). Written by `tools/case_state.py`, which `tools/create_use_case.py` runs when the case is created; deliberately ABSENT from a template, which is not a case. Change both only through that tool: it rewrites `TODO.md` from the board on every change, and `python3 tools/case_state.py --case <this case>` lists what is ready | **`onboard-case`** (Step 3) |
| [`reports/`](reports/README.md) | project-team-facing synthesis, tracing back to the logs and artifacts | **`write-report`** · `summarize-calibration-round` |

**Above all of them:** `calibration-goal` drives the loop, and `calibration-discipline` says when a phase is actually finished rather than merely done.

## Overview

<What this case calibrates, against which observations, and why. The plan, with every choice and the open questions, is `research_plan.md`.>

## Plant types

The plant functional types of the case's community type, in the model's order. A2MC numbers them from 1; the model's files and outputs number them from 0. Read them from the header line of the community type's block in `parameters/cmt_calparbgc.txt`, never from another community type.

| A2MC `pft` | Model | Plant type |
|---|---|---|
| 1 | PFT0 | <name> |
| 2 | PFT1 | <name> |

## Targets

`validation/targets.yaml` holds what is scored. A DVM-DOS-TEM target names its output variable, the `tape` it is read from (time step and run stage), and where they apply the plant type and the compartment. `scripts/make_targets_from_model_file.py` writes the file from the developers' own calibration targets in the model repository, for a community type that has an entry there.

## How a run is made

A run needs a workspace holding `config/`, `parameters/` and a run mask. A case has one BASE workspace, made once by `case_template/make_base_dir.sh` with the model's own tools. Each run is a copy of it with perturbed parameter files, made by A2MC's backend, and runs the archived binary named in the site config as one serial job. The procedure, with what the first case learned, is the `dvmdostem-run-workflow` skill.

## Where to read next

| | |
|---|---|
| The plan and the open questions | `research_plan.md` |
| The model: how it was built, and its knowledge base | `models/dvmdostem/BUILD.md`, `docs/dvmdostem-knowledge-base/README.md` |
