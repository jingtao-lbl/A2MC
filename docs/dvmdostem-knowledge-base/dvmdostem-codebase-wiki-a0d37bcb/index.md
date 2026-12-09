**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Top-level index of the DVM-DOS-TEM codebase wiki: what the wiki is, how it was written, its ten topics, and the findings a reader should know before using the model.
**Last verified:** 2026-11-19

# DVM-DOS-TEM codebase wiki

DVM-DOS-TEM (the Dynamic Vegetation, Dynamic Organic Soil, Terrestrial Ecosystem Model) is a process-based model of carbon, nitrogen, water and energy in high-latitude ecosystems, written in C++ and developed at the University of Alaska Fairbanks (`uaf-arctic-eco-modeling/dvm-dos-tem`). This wiki documents its source at one commit, `a0d37bcb002c0ab74eecf46f1124a26d446bea27` on the `develop` branch (`git describe`: `v0.8.4-76-ga0d37bcb`), for the A2MC calibration framework and anyone calibrating the model with it.

## How it was written, and what that means for a reader

- **From source, at the pinned commit.** Every page was written by reading the C++ source, the parameter files, `config/output_spec.csv` and the model's own Python tools at this commit, and cites what it states as `path/File.cpp:NNN`, relative to the source root. This is a greenfield wiki (Workflow A of `generate-codebase-wiki`): no earlier wiki of this model was used.
- **Written by an AI agent, not reviewed by the model's developers.** The citations were checked by tools (`tools/validate_wiki_vs_source.py --model dvmdostem`, `tools/validate_dvmdostem_wiki.py`); the readings of the code were not checked by a person who works on the model.
- **A reading of the code, not a record of runs.** Where a page says an output is always zero or a parameter has no effect, that is what the code at this commit does on reading. Unless a page says a run confirmed it, no run was used.
- **The model's user guide was not the source.** Where the code and a comment, a help string or the documentation disagree, the pages report both and say which the code does.

`UNIVERSAL_CONTEXT.md` is the shared preamble the topic writers were given: the repository layout, the citation rule and the vocabulary.

## Topics

| Topic | Pages | What it covers |
|---|---|---|
| [`01_overview_and_run_control/`](01_overview_and_run_control/index.md) | 5 | the main program, the five run stages (pre-run, equilibrium, spin-up, transient, scenario), the command line, `config/config.js`, the driving data, and the run-status record |
| [`02_parameters/`](02_parameters/index.md) | 10 | the format of `parameters/cmt_*.txt` and how the model reads a block by position; one reference page per parameter file, naming every line, the member it is read into and where it is used; the lines that are read and never used |
| [`03_vegetation_bgc/`](03_vegetation_bgc/index.md) | 6 | gross and net primary production, respiration, allocation, litterfall, plant nitrogen uptake and limitation, phenology; a page tracing each vegetation parameter to the outputs it reaches |
| [`04_cohort_and_time_stepping/`](04_cohort_and_time_stepping/index.md) | 5 | the `Cohort` object that holds one pixel, the order of the daily, monthly and yearly steps, the adaptive integrator of the pools, the data containers and their naming |
| [`05_soil_bgc/`](05_soil_bgc/index.md) | 5 | soil carbon pools and decomposition, soil nitrogen, the vertical distribution over layers; a page tracing each soil parameter to the outputs it reaches |
| [`06_ground_structure/`](06_ground_structure/index.md) | 5 | the ground column and its layer classes, the dynamic organic layers, snow layers and freezing fronts, the parameters of `cmt_dimground.txt` |
| [`07_soil_physics_and_environment/`](07_soil_physics_and_environment/index.md) | 6 | soil temperature and freeze-thaw, soil hydrology, snow, the canopy environment, and the parameters of `cmt_envcanopy.txt` and `cmt_envground.txt` |
| [`08_fire/`](08_fire/index.md) | 3 | fire occurrence and its effects on vegetation and soil, the parameters of `cmt_firepar.txt`, the fire outputs |
| [`09_output_variables/`](09_output_variables/index.md) | 8 | the output system and `config/output_spec.csv`; a reference entry for each of the 131 output variables with the code that fills it; the variables the developers calibrate against |
| [`10_restart_and_calibration/`](10_restart_and_calibration/index.md) | 5 | restart files, the model's own calibration mode, `calibration/calibration_targets.py`, and the developers' staged calibration procedure |

## Where to start, by question

| Question | Page |
|---|---|
| How do I run it, and how do I know a run succeeded? | `01_overview_and_run_control/program_flow_and_run_stages.md`, `command_line_options.md` |
| What does a parameter do? | its file's page in `02_parameters/`, then `03_vegetation_bgc/parameters_to_outputs.md` or `05_soil_bgc/parameters_to_outputs.md` |
| Which code fills an output variable, and in which units? | the alphabetical list in `09_output_variables/index.md` |
| Which parameters do the developers calibrate, against what, in which order? | `10_restart_and_calibration/developers_calibration_procedure.md`, `09_output_variables/calibration_target_variables.md` |
| In what order do processes run within a day, month and year? | `04_cohort_and_time_stepping/time_step_order.md` |

## Findings to know first

Each is stated with its citation on the page named.

- **A parameter block is read by position, not by name.** The label in the comment of a line is for people; the model takes the k-th data line of a community type's block as the k-th variable its reader routine assigns. A file with a line missing or out of order is read without error into the wrong variables (`02_parameters/parameter_file_format_and_reader.md`).
- **36 of the 196 parameter lines of a community type are read and never used** at this commit, 26 of them in `cmt_envground.txt` (`02_parameters/index.md`). Sampling one changes nothing.
- **The allocation fractions must sum to one, and the initial pools must agree with them.** The model checks both at start and stops otherwise (`02_parameters/cmt_calparbgc.md`, `cmt_bgcvegetation.md`).
- **Nitrogen parameters act only when the nitrogen feedback is on**, and the developers' own procedure calibrates the first parameter, `cmax`, with it off (`10_restart_and_calibration/developers_calibration_procedure.md`).
- **An output is written only when the case's output table switches it on**, one NetCDF file per variable, time step and run stage (`09_output_variables/output_system.md`).
- **A run's own verdict is `run_status.nc`**, one value per pixel: 100 for a pixel that ran, a negative value for one that failed or timed out (`01_overview_and_run_control/program_flow_and_run_stages.md`).
- **Several yearly fire outputs are written from a container that was already cleared**, so they read zero (`08_fire/fire_parameters_and_outputs.md`). A reading of the code, not confirmed by a run.

## Not covered

The Python packages for pre- and post-processing (`pyddt/`) beyond the tools the run recipe uses, the web-based calibration viewer, the Docker build files, and the model's documentation sources. The build and run recipe on NERSC Perlmutter is in `models/dvmdostem/BUILD.md`, not here.
