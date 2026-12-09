# ATS Knowledge Base

Source-grounded knowledge inputs for the A2MC **ATS** adapter (`models/ats/`). ATS is the
[Advanced Terrestrial Simulator](https://github.com/amanzi/ats) — a C++ integrated
surface-subsurface hydrology model built on the Amanzi multiphysics framework.

## Contents

| Path | What it is |
|---|---|
| `ats-codebase-wiki-88356cde/` | **The current wiki**, pinned to ATS `88356cde`, the build the first ATS case (Hubbard Brook Watershed 1) runs. Carried from the `42b0e940` wiki by `scripts/repin_ats_wiki.py`; its `index.md` says what changed |
| `wiki_source_validation_88356cde.md`, `ats_wiki_validation_88356cde.md` | its wiki-to-source validation records (`tools/validate_wiki_vs_source.py --model ats`, `tools/validate_ats_wiki.py`) |
| `ats_output_info_88356cde.cdl` | the output registry at the same commit (`scripts/extract_ats_outputs.py`) |
| `graph_html/` | the knowledge graph of `ats-88356cde` as a browsable page (`tools/render_kg_html.py`); its `README.md` says what it draws |
| `example_deck_88356cde/` | the deck the knowledge graph is built from and the curated seed is keyed to: the hydrology-only Hubbard Brook W1 deck, with its derivation spec; its `README.md` says what the copy is and is not |
| `ats-codebase-wiki-42b0e940/` | the earlier wiki, at a later ATS commit (`ats-1.7-dev-22`); kept as the record, not the current knowledge base |
| `wiki_source_validation_42b0e940.md`, `ats_wiki_validation_42b0e940.md` | its validation records |

## Current working version of the model

| | |
|---|---|
| **Model** | ATS [`88356cde`](https://github.com/amanzi/ats/commit/88356cde248b3e6dacd53557271eb7bfb30c7ee3) (`ats-1.5.0-41-g88356cde`), built inside Amanzi `0fabde95e`, which pins it as its `src/physics/ats` submodule; fork `jingtao-lbl/ats` |
| **What it is** | the build the Shaheen et al. Hubbard Brook Watershed 1 study ran, read from that study's own run logs; 15 commits before `ats-1.6.0`, with no A2MC change to the source |
| **Who runs it** | the first ATS case, Hubbard Brook Watershed 1 (hydrology only), once its binary is built (`models/ats/build_scripts/`, `models/ats/BUILD.md`) |
| **Knowledge-base profile** | `ats-88356cde`: base commit `88356cde`, no patches, so the knowledge base describes **`88356cde`** |
| **In step with the model?** | **yes**: the profile describes `88356cde`, the commit the case's build compiles |

- **Wiki generated:** 2026-05-06 at `b044298a`; re-verified at `42b0e940` 2026-07-27; carried to `88356cde` 2026-11-05
- **Upstream:** https://github.com/amanzi/ats
- **Coupled workspace:** https://github.com/amanzi/COMPASS-ELM-ATS (ELM-ATS via CIME)

## Notes

- ATS is built as part of Amanzi; this wiki documents **ATS source only** (Amanzi internals are out of scope).
- Start at `ats-codebase-wiki-88356cde/index.md`; `UNIVERSAL_CONTEXT.md` is the shared preamble.
- The `07_executables_elm_ats_api/elm_ats_api.md` topic documents the ELM→ATS C API (the calibratable soil-hydrology knobs pass through it) and is the key entry point for coupled ELM-ATS work.

## Provenance

Relocated into the repo from `~/Desktop/Work/ELM-ATS-RDycore/ATS-knowledge-base/` on 2026-07-27
as Step 3 of the `onboard-model` arc for ATS. See
`memory/dev_logs_adapterkit/20260727c_Scoping_ATS_Onboarding_Exploration.md`.

## Update history

| date | ATS commit | what |
|---|---|---|
| 2026-05-06 | `b044298a` | wiki generated (Workflow A) |
| 2026-07-27 | `42b0e940` | re-verified, content unchanged |
| 2026-11-05 | `88356cde` | carried back to the Hubbard Brook study's build: citations re-pinned through a token alignment, claims citing the 11 files that differ beyond whitespace re-read and 6 pages corrected (`memory/dev_logs_adapterkit/20261105g_ATS_Wiki_Carried_To_The_Papers_Build.md`) |
| 2026-11-05 | `88356cde` | `graph_html/ats-88356cde_knowledge_graph.html` rendered from the committed graph: the 78 nodes with an edge and all 346 edges |
| 2026-11-05 | `88356cde` | first RAG profile, `ats-88356cde` (1,135 chunks, 413 graph nodes, 346 edges), from this wiki, the example deck, the output registry and `models/ats/curated_seed.yaml`; new page `05_constitutive_relations/parameter_keys.md`, written from source, documents the land-cover, surface-balance and constitutive parameter keys no page covered (`memory/dev_logs_adapterkit/20261105h_ATS_Knowledge_Base_Built_And_A_Seed_Citation_Into_An_Unused_Model_Caught.md`) |
| 2026-11-06 | `88356cde` | updated in place: the curated seed v0.3 keys each parameter by its name with its deck addresses under `instances`, so the graph holds one node per calibratable parameter (30, each listing its addresses, regions and defaults) instead of one per address, and the deck's structure, numerics and constants leave the graph (290 nodes, 238 edges; 38 chunk texts re-embedded). The 153 nodes and 273 edges this removed are retired in `retired.yaml`; every removed edge is present on its parameter's node. The page in `graph_html/` is re-rendered (`memory/dev_logs_adapterkit/20261106e_The_ATS_Graph_Holds_One_Node_Per_Parameter.md`) |
| 2026-11-06 | `88356cde` | updated in place: a parameter's name drops its bracketed unit (`van Genuchten alpha`, units `Pa^-1`), so 23 of the 30 parameter nodes are renamed with every other attribute kept; the 23 old nodes and their 130 edges are retired in `retired.yaml`, each naming its replacement; 29 chunk texts re-embedded; the page in `graph_html/` re-rendered (`memory/dev_logs_adapterkit/20261106g_ATS_Parameter_Names_Carry_No_Unit.md`) |
| 2026-11-06 | `88356cde` | updated in place: the curated seed's links made per parameter, as EcoSIM's are, each read in ATS source: every parameter has its own calibration note and `code_location`, links to the fields it reaches directly and to the storage and flow outputs it reaches indirectly (13 intermediate fields added as outputs, 26 in all), and `related_to` links to the parameters it acts with in one formula (52, both directions); `surface-porosity` is declared inert, and the `Manning exponent` citation moved to the reader this deck runs. 290 nodes, 363 edges (was 238); 22 links copied from a mechanism and not reached are retired in `retired.yaml`; 62 chunk texts re-embedded; the page in `graph_html/` re-rendered (`memory/dev_logs_adapterkit/20261106h_ATS_Seed_Links_Made_Per_Parameter_From_Source.md`) |
| 2026-11-06 | `88356cde` | updated in place: every parameter the example deck sets is in the seed and the graph, not only the 30 calibratable ones (PI): 63 more, each with a `role` and tied to a mechanism, including 13 new mechanisms for the processes the deck runs (canopy and snow water balances, water sources, liquid properties and reference pressure, prescribed temperatures, incident shortwave on slopes, the leaf-on period, initial state, the outlet seepage face, run control, and one time-integration mechanism per process kernel for the solver settings). Five more are recorded inert: four solver keys for which no reader exists at these commits (the deck spells three of them differently from the key the code reads), and the subsurface temperature, which no evaluator this deck builds reads. 374 nodes, 729 edges; nothing lost; 29 chunks added and 174 re-embedded; the page in `graph_html/` re-rendered (`memory/dev_logs_adapterkit/20261106i_The_ATS_Graph_Holds_Every_Deck_Parameter.md`) |
| 2026-11-06 | `88356cde` | updated in place: the curated seed's two storage rules applied to every parameter. Water content and liquid saturation are one subsurface state, so a parameter that reaches either reaches both (12 links added); every water store drains through the coupled surface water balance to the outlet, so a parameter that reaches a store reaches runoff, `surface-water_flux` (30 links added, among them the rooting, stomatal, radiation and soil-resistance parameters, which act on discharge through evapotranspiration and were unreachable from it). 374 nodes, 771 edges; nothing lost or changed; 40 chunk texts re-embedded; the page in `graph_html/` re-rendered (`memory/dev_logs_adapterkit/20261106k_The_ATS_Seed_Links_Every_Water_Store_To_Runoff.md`). |
| 2026-11-25 | `88356cde` | updated in place: the leaf-on period reaches discharge. The mechanism `Leaf_On_Period` gains `water_content`, `saturation_liquid` and `surface-water_flux`, the outputs its two parameters already reached, and a note read in source (all transpiration is gated by the period, a negative day means evergreen, the time of year is model time modulo the `year duration`); `05_constitutive_relations/parameter_keys.md` documents `leaf on time [doy]` and `leaf off time [doy]`, which no page named, with the period test, the evergreen rule and the leap-day drift. Found by the `ATS_HBEF` round-1 knowledge-base check, since both are in its parameter list. 374 nodes, 774 edges (3 added); nothing lost or changed; 6 chunks added and 33 re-embedded; the page in `graph_html/` re-rendered (`memory/dev_logs_adapterkit/20261125f_ATS_HBEF_Setup_Gaps_Closed_Round_Record_Gate_One_And_The_Leaf_Season.md`) |
