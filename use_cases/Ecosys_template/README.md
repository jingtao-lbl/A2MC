# <Site name> - A2MC use case for ecosys

**Location:** <where the site is>
**Model:** ecosys, <one grid cell or a transect of N cells>, <which weather dataset>
**Ecosystem:** <the ecosystem>
**Status:** <planning / set up / round N in progress / complete>

---

## Folder map — and which skill governs each

**Every folder has its own `README.md` naming the skills to use when working in it.** Read that one before touching anything in the folder; this table is only the index.

| folder | purpose | skills that govern it |
|---|---|---|
| [`config/`](config/README.md) | what a session **sources** — site + round configs, the round ledger | `ecosys-run-workflow` · `phase0-design` · `model-evolution` |
| [`parameters/`](parameters/README.md) | per-round parameter lists and sampled design matrices | `phase0-design` · `literature-review` |
| [`validation/`](validation/README.md) | `targets.yaml` — everything scored, and what is deliberately not | `onboard-case` · `phase6-refinement` · `plotting` |
| [`case_template/`](case_template/README.md) | the files staged into every case | `ecosys-run-workflow` · `phase0-design` |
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

<What this case simulates or calibrates, against which observations, and why. The plan, with every choice and the open questions, is `research_plan.md`.>

## Grid cells and plant types

An ecosys deck holds one grid cell or several. The runscript's first line gives the extent (`NHW NVN NHE NVS`), and each cell has its own soil and topography rows. A transect is a row of cells coupled by lateral water flow, so a target says which cell it is read in (`cell` in `validation/targets.yaml`).

The plant types are the plant-type files the plant-management file names for each cell, in its order. Read each type's identity from the type flags on line 1 of its file, never from its file name (`readq.f`; the evergreen shrub of one published deck carries the cold-deciduous phenology flag).

| A2MC `pft` | Plant-type file | Plant type |
|---|---|---|
| 1 | <file> | <name> |

## Targets

`validation/targets.yaml` holds what is scored. An ecosys target names its output column, the output file it is read from (`tape`), the grid cell, and for a plant tape the plant type.

## How a run is made

A run is a copy of the case's BASE deck directory (`A2MC_ECOSYS_BASE_DIR`) with the ensemble member's values written into its plant-type files, run by the archived binary named in the site config as one serial job, with the stack limit raised (`models/ecosys/backend.py:121-144`). The adapter writes plant-type files only (`models/ecosys/backend.py:106-107`); a soil, site or topography setting is changed when the deck is built, with the scripts in `scripts/`. The output-control files every base deck should start from are in `case_template/`. The procedure is the model's run skill.

## Model notes

What every ecosys case meets, found by the model's first transect case and checked in source. The knowledge base's wiki (`docs/ecosys-knowledge-base/ecosys-codebase-wiki-8e15619/`) holds the detail.

### The deck: what is set per cell and what for the whole grid

| setting | file and record | per cell? |
|---|---|---|
| grid extent | runscript, line 1 (`NHW NVN NHE NVS`) | no |
| column width | site file, record 5, one value per column | yes |
| slope, aspect, initial snow depth, soil file | topography file, one two-line block per rectangle of cells | yes |
| soil profile and rooting depth (`NJ`, soil header field 17) | the soil file a topography block names | per soil file |
| lateral exchange (`NCNG`), water table, the 13 boundary values (bottom `RCHGDG`) | site file, records 1, 3 and 4 | no, one value for the grid |
| plant types | the plant-management file: one plant-type file per slot | no: the adapter refuses a slot that reads different files in different cells (`models/ecosys/deck.py:118-129`) |
| weather, options, soil and plant management, output control | one set per scene, named in the runscript | no |

Pages: `02_inputs_and_initialization/runscript_and_file_roles.md`, `site_and_topography_files.md`, `soil_file.md`, `management_files.md`. Record where each deck value came from (the site's data, the model's sample deck, or a choice) in the deck's manifest as the deck is built: values nobody chose deliberately can decide the water balance (the bottom boundary below is one).

### Calendar

A year divisible by 4 has 366 days, with no century rule (`f77src/ecosys_core/reads.f:179-184`), so the daily files of such a year have 366 rows. `tools/ecosys_validate_against_observations.py` places days in months by the same rule.

### Planting

- **A plant type is planted once, by the scene that names its planting file.** A plant-management file pairs each plant-type file with a planting file or `NO`, and a scene whose list says `NO` plants nothing (`f77src/ecosys_core/readq.f:616`). A planting date `DDMM9999` means the year of the scene that reads it (`readq.f:676`), so a run that names the planting files in its first scene only plants once, in its first year.
- **A perennial that dies is replanted the next day** at the planting density (`f77src/ecosys_core/grosub.f:9402-9416`), so planting can recur without the files saying so. A graminoid's shoot carbon falling to near zero every winter is leaf-off, not a death: its root carbon stays.
- **Read a plant type's identity from the type flags on line 1 of its file**, never from the file name (`02_inputs_and_initialization/plant_type_file.md`).

### Multi-cell and transect runs

- **Every target names its cell** on a deck of more than one cell; the backend refuses one that does not (`models/ecosys/backend.py:288-292`).
- **Do not uncouple a multi-cell deck with `NCNG` 3.** The distances between cells are then left unset (`f77src/ecosys_core/starts.f:662`, `:688`) while snow drift divides by them (`f77src/ecosys_core/watsub.f:2941`), so the state goes NaN once a snowpack is deeper than 0.075 m (`watsub.f:77`). Build an uncoupled twin as one one-cell deck per cell instead: `scripts/split_deck_into_one_cell_decks.py`.
- **The bottom of the soil column is closed when `RCHGDG` (site record 4, value 13) is 0**, as in the model's sample: the model multiplies the bottom layer's drainage by it (`f77src/ecosys_core/watsub.f:3987-3988`, `:4150-4155`), and it is one value for the whole grid. Water then leaves a cell only by evapotranspiration, surface runoff, lateral flow to a neighbour, or an open grid edge. With the bottom closed, cutting the roots or adding rock to a soil makes it wetter, not drier: rock removes pore space, not water. Decide `RCHGDG` deliberately (`03_soil_water_and_energy/boundaries_water_table_and_drainage.md`).
- **Layers are paired by index across cells** (`03_soil_water_and_energy/lateral_flow_between_cells.md`), so every soil file of a deck has the same layer depths, and a rooting depth falls on a layer bottom: `scripts/set_rooting_depth_and_fixation.py` picks the nearest one.
- **Lateral flow needs the erosion option `IERSNG` at 2 or 3**, which sets the overland flow's roughness, and in a one-row transect every cell's aspect at 90 or 270 degrees, or part of each cell's runoff has no neighbour to go to (same page).
- **23 output columns are per whole grid**, among them `RUNOFF`, `DISCHG` and the subsurface solute fluxes: divided by the area of all cells, so one cell's value is a fraction of its own (`11_outputs_and_checkpoints/transect_and_multicell_output.md`, and `area_basis: landscape` in the output registry).
- **The model names cells 1 to 9 per axis** in its output file names, and the adapter refuses others (`models/ecosys/output_parser.py:109-113`).
- **Coupling costs little compute but serialises it.** Five coupled cells take about as much compute as the five cells run one after another, but as one job, where the separate cells can run in parallel; size a transect ensemble's walltime from a short run.

### Outputs

- **The model's sample output control writes soil water for layers 1 to 4 only.** `case_template/dw` switches on every layer; see `case_template/README.md`.
- **`N_STRESS` on the plant nitrogen tape is the leaf N:C ratio**, not a stress; `SNOWPACK` on the daily water tape is a depth, the hourly tape's is water equivalent; `ACTV_LYR` reads about -9999 when no layer is frozen (`docs/ecosys-knowledge-base/ecosys_output_info_8e15619.yaml`).
- **A plant row is written only while its plant type is present** (the registry's `plant_rows_only_when_alive`), so a slot with no plants adds nothing to a sum over slots and a window over its absent days holds no value.

### Files

The model's sample files, and decks built from published configurations, can end their lines with carriage returns. Edit them as bytes, as the scripts here do, so the line endings survive.

## Where to read next

| | |
|---|---|
| The plan and the open questions | `research_plan.md` |
| The model: how it was built, and its knowledge base | `models/ecosys/BUILD.md`, `docs/ecosys-knowledge-base/README.md` |
| The output-control files every base deck starts from | `case_template/README.md` |
| The deck-building and comparison script templates | `scripts/README.md` |
