# [Site Name] - A2MC ATS Use Case

**Location:** [City/Region, Country]
**Coordinates:** [Lat, Lon]
**System:** [e.g., headwater catchment, hillslope, column]
**Status:** [Planning / Active / Complete]

ATS (the Advanced Terrestrial Simulator) is a **standalone C++ binary built inside Amanzi** (non-CIME), driven by an XML ParameterList **deck**: the deck IS the parameter file, and a parameter is addressed by its path in it. No ADSP/RGSP/TRANS phases, no `elm_options`, no PFT axis: its grouping axis is the mesh **region**. ATS writes no history tape; the outputs are the delimited-text observation files the deck's `observations` block names. See `models/ats/` for the adapter, `models/ats/BUILD.md` for the build, and `docs/ats-knowledge-base/` for the source-grounded wiki.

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
| `CASE_STATE.json`, `TODO.md` | The case board (open items that outlive a round or that only a person can close) and the to-do list generated from it, written by `tools/case_state.py` when the case is created; change both only through that tool |

---

## References

- [Relevant publications]
- [Data sources]
