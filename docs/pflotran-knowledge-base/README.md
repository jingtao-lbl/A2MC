# PFLOTRAN Knowledge Base

Source-grounded knowledge inputs for the A2MC **PFLOTRAN** adapter (`models/pflotran/`). PFLOTRAN is a massively parallel subsurface flow and reactive-transport model (upstream [bitbucket.org/pflotran/pflotran](https://bitbucket.org/pflotran/pflotran)).

This knowledge base is **commit-pinned**: every claim in the codebase wiki cites `path/File.F90:NNN` at one model commit, and the profile `pflotran-157a26f7` in `rag/milestones.json` ties that commit to the wiki, the curated seed (`models/pflotran/curated_seed.yaml`), the vector index (`rag/chroma_db/pflotran-157a26f7/`) and the knowledge graph (`rag/graphs/pflotran-157a26f7.json`). Build and update it with `scripts/build_pflotran_rag.py` (the `rebuild-rag` skill, Step 1b).

## Current working version of the model

| | |
|---|---|
| **Model** | PFLOTRAN at upstream commit [`157a26f7`](https://bitbucket.org/pflotran/pflotran/commits/157a26f73e4c939a22ffe6eb60155fb9a3d36ff9), the commit the miniLEO case's build was compiled from; not upstream master |
| **Knowledge-base profile** | `pflotran-157a26f7`: base commit `157a26f7`, no patches, so the knowledge base describes **`157a26f7`** |

Check it live rather than trusting this table:

```bash
python tools/kb_profile.py --model pflotran --list
```

## Contents

| Path | What it is |
|---|---|
| `pflotran-codebase-wiki-157a26f7/` | Commit-pinned codebase wiki at `157a26f7`, validated against source |
| `pflotran-official-docs/` | The upstream PFLOTRAN documentation sources |
| `pflotran_output_info_157a26f7.json` | The committed registry of the mass-balance output surface (332 columns), extracted from the miniLEO case's tape by `scripts/extract_pflotran_outputs.py`; deck-scoped, read when no case tape is set |
| `example_deck_157a26f7/` | An example input deck, from the miniLEO case contributed by Jianwen Du (janewendu@arizona.edu): the milestone's `param_file`, read for each parameter node's deck addresses so every clone builds the same graph. See its `README.md` |

## Update history

Newest first. One row per change to what the knowledge base describes or how it is built. The model commit is what the knowledge base described **after** the change.

| Date | A2MC version | Profile | Model commit described | Workflow | Change |
|---|---|---|---|---|---|
| 2026-11-18 | v2.701 | `pflotran-157a26f7` | `157a26f7` | graph | The graph builder gives a parameter that affects one column of a cumulative and rate pair the same edge to the other, marked `derived_from` (PI): PFLOTRAN writes each quantity crossing a coupler under one name as an accumulated column and a rate column, and a case scored rate columns no parameter reached. 35 edges added (181 to 216), no node or edge lost or changed; the seed, the wiki and the index are unchanged |
| 2026-10-28 | v2.598 | `pflotran-157a26f7` | `157a26f7` | docs | The example deck's note names its byte copy, the PFLOTRAN template's starting deck `use_cases/PFLOTRAN_template/case_template/pflotran.in`; nothing the knowledge base is built from changed |
| 2026-10-28 | v2.595 | `pflotran-157a26f7` | `157a26f7` | inputs | The miniLEO input deck committed as `example_deck_157a26f7/pflotran.in` and registered as the milestone's `param_file` (PI): the builder reads it before any case's `$A2MC_PFLOTRAN_DECK`, so a clone without the case bundle builds the same graph instead of one whose 27 parameter nodes lack their deck addresses. It reproduces all 27 committed address lists exactly. This README written; the graph and index are unchanged |
| 2026-11-19 | — | `pflotran-157a26f7` | `157a26f7` | graph page | The graph's interactive page generated for the first time, `graph_html/pflotran-157a26f7_knowledge_graph.html`; the graph itself is unchanged. Onboarding now requires the page of every model |
| 2026-11-18 | v2.711 | `pflotran-157a26f7` | `157a26f7` | wiki | Four wiki passages corrected after the new `tools/validate_pflotran_wiki.py` checked every deck word the wiki prints against the source: the default of `REACTION_TEMPERATURE_DEPENDENCE` is the internal value `RT_TEMPERATURE_FOLLOW_FLOW`, which no deck word sets (two places); the boundary type's deck word is `MEMBRANE_FILTER`; and PETSc's DMDA is no longer written as a deck word (two pages). The index was updated for the four changed pages; the graph is unchanged |
| 2026-09-30 | — | `pflotran-157a26f7` | `157a26f7` | index | The vector index rebuilt and its segment folders tracked again (`bfc8ec79`) |
| 2026-08-07 | — | `pflotran-157a26f7` | `157a26f7` | index | The vector index rebuilt so the curated seed's chunks are in it (`b9bdf7d7`); the 2026-08-01 rebuild had not committed the index |
| 2026-08-06 | — | `pflotran-157a26f7` | `157a26f7` | registry | The output registry `pflotran_output_info_157a26f7.json` committed, so a build without the case bundle keeps its 332 output nodes (`323122e2`) |
| 2026-08-01 | — | `pflotran-157a26f7` | `157a26f7` | seed | The curated seed drafted, rejected by a verification fan-out, then rewritten with source citations (v0.2), and the graph built from it (`e68f1dda`, `822afa10`, `bd82ff94`) |
| 2026-07-31 | — | `pflotran-157a26f7` | `157a26f7` | new profile | The codebase wiki generated at `157a26f7` and validated, the profile registered, the vector index built and tracked (`55507a3c`, `a74d93bd`, `74311002`) |
