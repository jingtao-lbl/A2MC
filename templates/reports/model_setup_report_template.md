# The model setup of <the case, in words>

<!--
TEMPLATE: the model setup report every case writes at setup, before its first ensemble design.
Copy to use_cases/<Model>_<Case>/reports/<YYYYMMDDx>_Model_Setup_<Topic>/<name>_report.md and write it
under the `write-report` skill; do its literature review under `literature-review`. The folder name
must contain `_Model_Setup`: `tools/check_setup_report.py` finds the report by it, and a hook refuses
Phase 0 sampling, materializing and the case board's move to calibration until it passes.

Rules (from `write-report`): a zero-context scientific reader; no em dashes; one paragraph per line;
`**Author:** Jing Tao with A2MC`; every number names the file that holds it, close to the number
(pre-commit check 47). READ EVERY VALUE BACK FROM THE CASE'S OWN INPUT FILES AND ITS FIRST RUNS, never
from a log, a plan or memory: a small script in the report folder that reads the inputs into tables
is the reliable way (worked example below).

When the report is written, record its setup fingerprint beside it:
`source <the case's config> && python tools/setup_fingerprint.py --case use_cases/<Model>_<Case> --write`.
It hashes every input the model's spec declares as setup (`setup_inputs`); a later change to any of
them makes the report stale until it is updated (section 14).

Every section is required. Where an item does not apply to this model or case, write one sentence
saying so and why; never drop the heading, and never leave an item out because it is at its default.
Use THIS MODEL'S own names for its settings; the generic words below name what to cover, not what the
model calls it. The model's case template and its run skill list that model's own settings.

Delete this comment when the report is written.
Worked example: use_cases/Ecosys_Kougarok/reports/20261201a_Model_Setup_Of_The_Kougarok_Transect/.
-->

**Status:** <the setup as of which runs; whether a calibration has started>.<br>
**Date:** <YYYY-MM-DD><br>
**Author:** Jing Tao with A2MC<br>
**Case:** `use_cases/<Model>_<Case>`<br>
**Companion:** <the research plan and any earlier report this one complements>

## Outline

<numbered list of the sections below>

## 1. Executive summary

<The whole setup in a few paragraphs: what is simulated, at what resolution, driven by what, started from what state and how it was spun up, what the runs are compared with, and the setup decisions still open. Quantified.>

## 2. What is simulated, and what the runs are compared with

- The research goal in one paragraph, and whether it is under revision.
- **For each comparison or target, how model output is matched to the observation:** the output variable and the file it is read from, the spatial unit and plant group or other component summed, the time window and reduction, any conversion and whether it is assumed (a carbon fraction, a depth), and the record that is scored. Say which observations are shared between model units.
- **What the simulated unit represents against the observation plots**: the vegetation, soil or landscape position each model unit stands for, and how well the plots match it.
- **Any observation used as an INPUT** (a prescribed series, a boundary condition, an initial state), and the target it therefore cannot be. Write "none" if none.

## 3. Domain and spatial resolution

- The domain: one column, a transect or a grid; the size of each unit; its slope, aspect and elevation where the model uses them, and where each came from.
- **Grid coupling**: which units exchange what with which (surface runoff, subsurface flow, snow, heat, solutes, gases), the setting that turns each exchange on and its value, and how the exchange is computed where that matters (the flow law, the distance between units). Whether the case also runs its units uncoupled for comparison, and how; a model that cannot uncouple a multi-unit grid is stated as such.
- **Boundary conditions, on every face of the domain** (each lateral edge, the bottom, and the top where the model has one beyond the forcing), **for every quantity the model bounds** (water, heat, solutes, gases): a prescribed groundwater or water level, a drainage, seepage or free-flow boundary, a deep heat flux or temperature, a fixed concentration or flux. For each: its value, its source, and whether it is on. A boundary left closed, off or at its default is stated as such, never omitted.
- **How the boundaries meet the initial state**, where they do (for example, layers below a prescribed water level starting saturated), cross-referenced from section 7.
- Any departure of the represented geometry from the measured one (a profile, a map), quantified.

## 4. Vertical resolution

- The layers: how many, their depths, which are read from inputs and which the model generates, and how the generated ones get their properties.
- The depth the measurements reach against the depth simulated, and what fills the difference.
- Where the model has roots or an equivalent active zone, how deep it reaches and where that depth came from.

## 5. Time: the time step, the simulated period, the calendar and the output

- The model's time step and any sub-steps, with the source lines or settings that set them.
- The simulated period, and how it is divided into scenes, stages or restarts.
- **The calendar**: its leap-year rule, how forcing of a different calendar is reconciled, and **where the scored window falls in model years**, checked in a run's own output.
- **The output**: its frequency, and which files, variables and layers are switched on. Name any quantity a comparison needs that the output control does not write.

## 6. Forcing

- The source product, its version, and the grid point or station used, with its distance from the site.
- **The processing chain, step by step**: time zone, time step and how the model interpolates or divides it, unit codes, gap filling, and every factor applied.
- **What each forcing variable means inside the model**: the model variable it feeds, the conversion, and whether the model adds it to an internal value or replaces that value with it.
- The atmospheric composition and deposition, and how CO2 changes over time.
- **The forcing against an independent record**: mean and spread of each variable used, by period, against a station or a measurement at or near the site. "Not checked" is a legitimate entry, and goes to section 13.

## 7. Prescribed inputs and the initial state

- **Every input the model is given, with its value, its source and how it was chosen**: site settings, soils, vegetation or other components, management, and the parameter files. A value nobody chose deliberately is stated as such.
- **Each component's identity, read from the model's own flags or registry**, never from a file name.
- **The initial state**: what each state variable starts at (soil temperature, water, ice, organic matter, vegetation), as the model sets it from these inputs.
- **The model's own record of what it read**, per parameter surface: which echo, dump or check was compared with the input files, or that none was.
- **How each time-varying input is indexed during recycled years**: by model year or by forcing year, and so whether management, planting or CO2 replay with the forcing.
- **The input format version**: which model version the inputs were written for, and every conversion made to read them.

## 8. Spin-up and run stages, as done

- **The model's own published practice** for spin-up and initialization, cited, and how this case follows or departs from it. A design taken from another model is a departure.
- **The table of stages or scenes**: for each, its model years, the forcing years it replays and how many times, and why those years.
- **The process switches per stage**, where the model turns processes on and off by stage.
- **What has and has not settled** by the start of the compared years (carbon, nutrients, heat, ice, water, vegetation), and how that was checked. An unchecked state is stated as unchecked.

## 9. The model build

- The model, its commit and the fork it lives in; the compilers and build options; the archived binary with its hash, and where it is.
- Any change to the model's source, or that there is none (the case's model-evolution record).
- The knowledge-base profile that describes this source.
- **Known model limits that forced a setup choice** (an abort, a missing option, a fixed array size).

## 10. The runs made with this setup

- Every run so far, grouped by purpose, each with its difference from the setup described here, from the case's run ledger.
- The cost of a run: wall time and core count, and how it scales.
- What the runs showed about the setup's sensitive choices, with a figure where one setting moved a result.

## 11. Literature: the model at similar sites, and the site with any model

**Required, under `literature-review`.** What has been studied with this model at sites or questions like this one, and what has been studied at this site, or sites like it, with any model or by measurement. Each work read, in full or as its abstract, its DOI validated; extraction notes in the report folder. End with what the literature implies for this setup.

## 12. Differences from the published configuration

**Required only when a publication uses this model, or its direct predecessor, at this site.** Otherwise write one sentence saying none was found and how that was searched.

A table of every aspect (geometry, period, forcing, soils and other inputs, initial state, spin-up, boundaries, model version), with the publication's value, this case's, and whether the difference is the same, forced, chosen or unknown. List what the publication does not give, and how its absence was checked: every relevant text searched with a positive control, and every hit read.

## 13. Open setup decisions

| # | Decision | What would settle it | What it blocks |
|---|---|---|---|
| 1 | <the decision> | <the run, the data or the person> | <the result or step that waits on it> |

## 14. Setup by round

**The setup is frozen within a round.** A setup alternative tried mid-round is a Phase 5 experiment, not a setup change; one that wins is adopted at the round boundary, through the round report's next-round plan and the next round's `changes_from_previous` in `config/calibration_rounds.yaml`. A setup error found mid-round is recorded, the baseline is rerun on the corrected setup, and the round is restarted or closed; the base is never patched in place.

**At each round boundary** (`round-housekeeping`), the body above is updated in place to describe the new setup, a row is added here, and the fingerprint is recorded again (`source <the round's config> && python tools/setup_fingerprint.py --case use_cases/<Model>_<Case> --write`). Before the round's ensemble design, `tools/check_setup_report.py` requires the row for the round being designed and an unchanged fingerprint.

| Round | Setup as of (report commit) | What changed from the previous round | Why (the log, experiment or decision) | Results comparable with the previous round? |
|---|---|---|---|---|
| R1 | <commit> | first setup | <the setup decisions above> | not applicable |

## Skills and memory invoked

- **Skills:** `write-report`, `literature-review`, <others actually invoked>
- **Memory:** <memory slugs actually followed>
- **Gaps / misfires:** <or "None">

## Provenance

<The scripts and commands that wrote the report's tables and figures, the inputs they read, and the repository commit.>

## References

<One entry per work cited, each with its DOI. Omit the section when nothing published is cited.>

## Cross-references

<The research plan, the logs and the reports this one draws on.>
