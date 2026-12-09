# [Site Name] - A2MC ATS Use Case

**Location:** [City/Region, Country]
**Coordinates:** [Lat, Lon]
**System:** [e.g., headwater catchment, hillslope, column]
**Status:** [Planning / Active / Complete]

ATS (the Advanced Terrestrial Simulator) is a **standalone C++ binary built inside Amanzi** (non-CIME), driven by an XML ParameterList **deck**: the deck IS the parameter file, and a parameter is addressed by its path in it. No ADSP/RGSP/TRANS phases, no `elm_options`, no PFT axis: its grouping axis is the mesh **region**. ATS writes no history tape; the outputs are the delimited-text observation files the deck's `observations` block names. See `models/ats/` for the adapter, `models/ats/BUILD.md` for the build, and `docs/ats-knowledge-base/` for the source-grounded wiki. **Time:** ATS counts model time from the deck's own start, so the calendar date of model day 0 is a fact of the case, stated on each target as `model_start_date`; its visualization output writes times in years of 365.25 days. ATS was proven by a first case's test run: `models/ats/BUILD.md` records it, and `ats-run-workflow` is how a case is run.

---

## Folder map — and which skill governs each

**Every folder has its own `README.md` naming the skills to use when working in it.** Read that one before touching anything in the folder; this table is only the index.

| folder | purpose | skills that govern it |
|---|---|---|
| [`config/`](config/README.md) | what a session **sources** — site + round configs, the round ledger | `ats-run-workflow` · `phase0-design` · `model-evolution` |
| [`parameters/`](parameters/README.md) | per-round parameter lists and sampled design matrices | `phase0-design` · `literature-review` |
| [`validation/`](validation/README.md) | `targets.yaml` — everything scored, and what is deliberately not | `onboard-case` · `phase6-refinement` · `plotting` |
| [`case_template/`](case_template/README.md) | the files staged into every case | `ats-run-workflow` · `phase0-design` |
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

---

## Overview

Brief description of the system and calibration goals.

---

## Model setup

- **Mesh / regions:** [the mesh file, and the regions the observations are reduced over, e.g. `external_sides` for an outlet flux]
- **Process kernels:** [the deck's PK tree, e.g. coupled surface-subsurface flow with snow and canopy water]
- **Forcing:** [the meteorological forcing file, its time axis and its calendar]
- **Initial state:** [a spin-up chain, or a restart checkpoint, and how it was made]

---

## Validation Targets

`validation/targets.yaml` targets name an observation by `variable` and `region`, the two fields the deck's `observations` block declares; ATS has no `PFT<id>_<vartype>` bare-key convention, which is FATES-only. A daily outlet discharge series is scored with `reduce: discharge_series` (`models/ats/backend.py`), which converts the time-integrated molar flux to a depth per day and needs the start date of the model clock, the catchment area and the observation unit stated on the target. Read `models/ats/backend.py`'s `reduce_derived` before using any other reduce.

| Target | Variable | Region | Reduce | Metric | Source |
|---|---|---|---|---|---|
| `[name]` | `surface-water_flux` | `[region]` | discharge_series | KGE (NSE and rescaled KGE reported) | [Citation] |

---

## Data Sources

- **Observations:** [Source/Citation, gauge, period]
- **Forcing:** [Source]
- **Mesh / geometry:** [Source]

---

## Configuration

Key site-specific settings (see `config/ats_<case>_config.sh`, sourced after `a2mc_noncime_config.sh`, **not** `a2mc_config.sh`, which is for the CIME-driven models):

```bash
export A2MC_SITE_NAME="[Site Name]"
export A2MC_MODEL_PATH="[path to the ATS checkout at the binary's commit]"
export A2MC_ATS_BINARY="[path to the archived ats binary]"
export A2MC_MODEL_BINARY="${A2MC_ATS_BINARY}"   # the shared name A2MC reads, set on the next line
export A2MC_ATS_DECK="[path to the case deck, with absolute input paths]"
```

---

## Key Findings

Document discoveries and lessons learned during calibration.

### Discovery 1: [Name]

**Description:** ...

**Mechanism:** ...

**Affected parameters:** ...

---

## Files

| File | Description |
|------|-------------|
| `config/ats_<case>_config.sh` | Site configuration (sourced after `a2mc_noncime_config.sh`) |
| `config/calibration_rounds.yaml` | Per-round record (parameters, ensembles, outcome) |
| `parameters/*.csv` | Morris/Sobol parameter list, each parameter by its deck address |
| `validation/targets.yaml` | Calibration targets + reduce + cost config. See `docs/24_Generic_Obs_Comparison_Plan.md` |

---

## References

- [Relevant publications]
- [Data sources]
