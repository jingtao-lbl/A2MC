# Example input deck for the PFLOTRAN knowledge base

**miniLEO case, contributed by Jianwen Du (janewendu@arizona.edu).**

`pflotran.in` is a byte copy of the input deck of the miniLEO case, scenario 1 on its 0.025 grid (`scenario1_miniLEO/scenario1_miniLEO_0.025grid/pflotran.in` in the case's repository, [github.com/Janewendo/minileo_pflotran](https://github.com/Janewendo/minileo_pflotran)), copied on 2026-10-28. SHA-256 `b26df6e59e7ad431de8bca7f9aac0503007f74deac4447625cb5d090a6c45916`, 13,124 bytes, 659 lines.

## Why it is here

PFLOTRAN has no model-wide parameter file: its parameters exist only as cards in a case's input deck. The knowledge-base builder, `scripts/build_pflotran_rag.py`, reads one deck to record on each parameter node of the graph where that card appears in a real deck (the node's `addresses`, for example `RATE_CONSTANT` under each mineral of `CHEMISTRY/MINERAL_KINETICS`). This copy is that deck, registered as the `param_file` of the profile `pflotran-157a26f7` in `rag/milestones.json`, so every clone builds the same graph from this repository alone. It plays the role `docs/ecosim-knowledge-base/param_surfaces_cb243228/` plays for EcoSIM.

A byte copy is the starting deck of the PFLOTRAN template, `use_cases/PFLOTRAN_template/case_template/pflotran.in`, where a new case begins; `tests/test_pflotran_template_from_example_deck.py` holds the two identical.

It is the deck the committed graph `rag/graphs/pflotran-157a26f7.json` was built from: parsed by `models/pflotran/parameter_parser.py`, it reproduces all 27 of that graph's parameter address lists exactly.

## What it is not

- **Not a runnable case.** The deck names a restart file, mesh region files and a thermodynamic database that belong to the case and are not copied here. The builder reads only this file's text.
- **Not a calibration base.** A calibration runs from its own case's deck, named by that case's config (`A2MC_PFLOTRAN_DECK`); the values here are the miniLEO case's, not model defaults.
- **Not the output surface.** The graph's output nodes come from `../pflotran_output_info_157a26f7.json`, the committed registry of the same case's mass-balance tape.
