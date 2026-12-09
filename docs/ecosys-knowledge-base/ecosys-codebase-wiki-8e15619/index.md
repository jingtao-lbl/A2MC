**Source pin:** ecosys commit 8e15619 (master)
**Scope:** the whole wiki: what is documented, where, and how to use it
**Last verified:** 2026-11-27

# ecosys codebase wiki at commit 8e15619

ecosys is Robert Grant's process-based model of terrestrial ecosystem water, energy, carbon, nitrogen and phosphorus, written in Fortran 77 (University of Alberta; maintained on GitHub at `jinyun1tang/ECOSYS`). This wiki documents the model as it is at commit `8e15619314a09668ccac0b515783b023cdb6dab6` (`v1.1-9-g8e15619`, the head of `master` on 2026-11-27), from its source alone. It was written by AI agents reading the source, one section per subsystem, every claim cited to a line, and it has not been reviewed by the model's developers. EcoSIM, ecosys's Fortran 90 descendant, is a different model with its own wiki; nothing here is carried from it.

## Scope

- **In:** `f77src/ecosys_core/` (the model, 98 `.f`, `.h` and `.c` files with the driver) and `f77src/ecosys_driver/` (`main.f`, `soil.f`); the model's own sample case `examples/sample_run/` as evidence of the input formats.
- **Out:** `parallel_run/`, `cmake/`, the other `examples/` folders, and `f77src/ecosys_core/ecosys_Pl_SC.tar` (an archive, not built).
- **Citations** are `(f77src/ecosys_core/<file>.f:<line>)` relative to the repository root, at this commit. `grosub.f` and `redist.f` have CRLF line endings and `grosub.f` begins with a blank line; a line number counted by eye from an unnumbered printout can be off by one.

## Sections

| section | covers | source files |
|---|---|---|
| [`01_overview_and_run_control`](01_overview_and_run_control/index.md) | the build, the program flow and its time steps, grid dimensions and COMMON blocks, weather to hourly drivers, the hourly and daily state resets, canopy radiation, management events, the mass-balance checks | `main.f`, `soil.f`, `exec.f`, `day.f`, `hour1.f`, `wthr.f`, `parameters.h`, `blk*.h` |
| [`02_inputs_and_initialization`](02_inputs_and_initialization/index.md) | every input file, record by record: runscript, site, topography, soil, weather, options, soil and plant management, planting, plant type; soil and plant initialization | `readi.f`, `readq.f`, `reads.f`, `starts.f`, `startq.f` |
| [`03_soil_water_and_energy`](03_soil_water_and_energy/index.md) | surface energy balance, snowpack, vertical water and heat, lateral flow between cells, boundaries, water table and drainage | `watsub.f` |
| [`04_gas_and_solute_transport`](04_gas_and_solute_transport/index.md) | solute advection and diffusion, gas transport and soil-atmosphere exchange, surface and runoff solutes, transport between cells | `trnsfr.f` |
| [`05_salt_transport_and_erosion`](05_salt_transport_and_erosion/index.md) | when the salt and erosion options run, salt solute fluxes, erosion and sediment transport | `trnsfrs.f`, `erosion.f` |
| [`06_state_update`](06_state_update/index.md) | how the hour's fluxes change the state: water, heat and ice, layer geometry, organic matter and litter, solutes, gases and sediment, lateral and boundary fluxes, the balance accounting | `redist.f` |
| [`07_soil_biology`](07_soil_biology/index.md) | organic-matter pools and decomposition, microbial functional groups, N and P transformations, free-living N2 fixation, environmental controls and every rate constant, the plant-soil exchange totals | `nitro.f`, `extract.f` |
| [`08_soil_chemistry`](08_soil_chemistry/index.md) | the initial chemistry, phosphorus sorption and precipitation, ammonium, urea and cation exchange, what runs without the salt option, the equilibrium constants | `solute.f`, `starte.f` |
| [`09a_plant_growth_phenology_and_carbon`](09a_plant_growth_phenology_and_carbon/index.md) | phenology, branches, nodes and canopy, carbon balance and respiration, allocation, storage and reproduction, shoot senescence and litterfall; `grosub.f` to line 5267 | `hfunc.f`, `grosub.f` |
| [`09b_plant_growth_nutrients_roots_and_turnover`](09b_plant_growth_nutrients_roots_and_turnover/index.md) | root growth and mycorrhizae, symbiotic N2 fixation, nutrient limitation and remobilization, senescence and turnover, mortality, disturbance and seed; `grosub.f` from line 5140 | `grosub.f` |
| [`10_plant_exchange`](10_plant_exchange/index.md) | photosynthesis and stomatal resistance, the canopy energy and water balance, root water uptake, root nutrient and O2 uptake | `uptake.f`, `stomate.f` |
| [`11_outputs_and_checkpoints`](11_outputs_and_checkpoints/index.md) | the output-control files, file naming and layout, every daily and hourly column, checkpoints and restart, output on a multi-cell grid | `out*.f`, `fout*.f`, `rout*.f`, `wout*.f`, `split*` |

Each section ends its pages with a table of the hard-coded constants it met, and the plant sections each carry a `parameter_to_process_map.md` from every plant-type field to the process it moves.

Two machine-readable files sit beside this wiki and are kept with it: the field map `../ecosys_input_fields_8e15619.yaml` (every input field: variable, position, type, units, meaning, reading line, constraint) and the output registry `../ecosys_output_info_8e15619.yaml` (every output column: expression, units, temporal meaning, area basis, writing line).

## Where to start

| question | page |
|---|---|
| what a run reads, in what order | [`02_inputs_and_initialization/runscript_and_file_roles.md`](02_inputs_and_initialization/runscript_and_file_roles.md) |
| what each value of a plant-type file is | [`02_inputs_and_initialization/plant_type_file.md`](02_inputs_and_initialization/plant_type_file.md) |
| which plant parameter moves which process | [`09a_plant_growth_phenology_and_carbon/parameter_to_process_map.md`](09a_plant_growth_phenology_and_carbon/parameter_to_process_map.md), [`09b_plant_growth_nutrients_roots_and_turnover/parameter_to_process_map.md`](09b_plant_growth_nutrients_roots_and_turnover/parameter_to_process_map.md), [`10_plant_exchange/parameter_to_process_map.md`](10_plant_exchange/parameter_to_process_map.md) |
| what an output column means and how to reduce it | [`11_outputs_and_checkpoints/soil_daily_columns.md`](11_outputs_and_checkpoints/soil_daily_columns.md), [`11_outputs_and_checkpoints/plant_daily_columns.md`](11_outputs_and_checkpoints/plant_daily_columns.md) |
| the order of work in an hour | [`01_overview_and_run_control/program_flow_and_time_stepping.md`](01_overview_and_run_control/program_flow_and_time_stepping.md) |
| why a run stopped | [`01_overview_and_run_control/program_flow_and_time_stepping.md`](01_overview_and_run_control/program_flow_and_time_stepping.md), [`01_overview_and_run_control/mass_balance_and_diagnostics.md`](01_overview_and_run_control/mass_balance_and_diagnostics.md) |

## A transect deck: what the sections found

A deck of several grid cells coupled by lateral flow is where most of the model's surprises concentrate. Each rule below is established, with its citations, on the page it links to.

1. **Set the erosion option to 2 (or 3) for surface runoff between cells.** The Manning roughness `ZM`, which the runoff velocity divides by, is assigned only when `IERSNG` is 2 or 3; option 2 sets it without running erosion ([`03_soil_water_and_energy/lateral_flow_between_cells.md`](03_soil_water_and_energy/lateral_flow_between_cells.md), [`05_salt_transport_and_erosion/when_salt_and_erosion_run.md`](05_salt_transport_and_erosion/when_salt_and_erosion_run.md)).
2. **Give every cell the same soil layer depths.** Water, solutes and gases are exchanged between cells layer index to layer index, not by depth ([`03_soil_water_and_energy/lateral_flow_between_cells.md`](03_soil_water_and_energy/lateral_flow_between_cells.md), [`04_gas_and_solute_transport/lateral_transport_between_cells.md`](04_gas_and_solute_transport/lateral_transport_between_cells.md)).
3. **Aspect exactly 90 or 270 for a west-east row, and close the north and south runoff edges.** Any other aspect sends runoff north or south, where a one-row grid has no neighbour; every cell of one row lies on both of those edges ([`03_soil_water_and_energy/boundaries_water_table_and_drainage.md`](03_soil_water_and_energy/boundaries_water_table_and_drainage.md)).
4. **Do not uncouple cells with `NCNG=3`; run each cell as its own one-cell deck.** The switch turns off subsurface exchange only, so runoff still passes between cells, and snow drift then divides by lateral distances the switch leaves unset: the state turns NaN in the first snowpack deeper than 0.075 m, flat cells or not, and the run carries on without a word ([`03_soil_water_and_energy/lateral_flow_between_cells.md`](03_soil_water_and_energy/lateral_flow_between_cells.md), [`05_salt_transport_and_erosion/when_salt_and_erosion_run.md`](05_salt_transport_and_erosion/when_salt_and_erosion_run.md)).
5. **Read per-grid output columns with care.** 23 columns are divided by the summed area of all cells, and no column reports flow between cells ([`11_outputs_and_checkpoints/transect_and_multicell_output.md`](11_outputs_and_checkpoints/transect_and_multicell_output.md)).
6. **Check the whole-grid water balance after a run.** Hourly runoff is netted with the direction of the last sub-step only, and interior cells can book snow drift as runoff loss ([`06_state_update/lateral_and_boundary_fluxes_in_the_update.md`](06_state_update/lateral_and_boundary_fluxes_in_the_update.md)).
7. **Scenes must follow one another without a gap.** State carries from one scene to the next only when the day numbers continue; otherwise soil and plant state are rebuilt from the inputs ([`01_overview_and_run_control/program_flow_and_time_stepping.md`](01_overview_and_run_control/program_flow_and_time_stepping.md)).

## How the wiki was made

Workflow A of the A2MC `generate-codebase-wiki` skill: two pilot sections (inputs, outputs) were written and spot-checked first, then the other ten in parallel. Each writer read its source files, cited every claim, re-opened a sample of its citations, and reported the source surprises it met; the integrator re-opened a sample of each section's claims and corrected the cross-section errors the writers reported. The wiki is checked against the source by `tools/validate_wiki_vs_source.py --model ecosys` and `tools/validate_ecosys_wiki.py`. Record: `memory/dev_logs_adapterkit/20261127p_The_Ecosys_Adapter_Reads_And_Writes_Its_Decks_And_Outputs.md` and the dev log that commits the remaining sections.
