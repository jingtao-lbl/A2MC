# Example input deck for the ATS knowledge base

**Hubbard Brook Watershed 1, from Shaheen et al. (preprint), Zenodo [doi:10.5281/zenodo.18793099](https://doi.org/10.5281/zenodo.18793099), CC-BY 4.0.**

`w1_hydrology_only.xml` is the hydrology-only derivation of the deposit's base-case deck, `RTM/base_case/w1_master_v1.6.xml`, made on 2026-11-05 by `scripts/derive_ats_deck.py` from the recorded spec `w1_hydrology_only.spec.yaml` beside it. SHA-256 `fd6ff1492358449b3956cdfb0e77c536a27e569f94d6734960b1442b32921df7`, 80,128 bytes, 1,247 lines.

The spec keeps the `water_balance` branch of the process-kernel tree (canopy water, snow, and coupled surface and subsurface flow), every hydrology evaluator, the forcing, the restart from the paper's hydrology spin-up and the hydrology observations. It drops the reactive-transport branch, its evaluators, aliases, initial conditions and observations. `tools/check_ats_deck.py --hydrology-only` passes it. The spec's header says why dropping chemistry does not change the flow.

## Why it is here

ATS has no model-wide parameter file: a deck is the parameter surface, and a value is set at its ParameterList address in a deck. The knowledge-base builder, `scripts/build_ats_rag.py`, reads one deck for the parameter and output nodes of the graph. The curated seed `models/ats/curated_seed.yaml` keys each parameter by its name and lists the addresses in this deck that are instances of it, one per region where the deck sets it per region, which `tools/check_ats_seed_citations.py` (checks S3 and S4) holds to the copy. It is registered as the `param_file` of the profile `ats-88356cde` in `rag/milestones.json`, so every clone builds the same graph from this repository alone. It plays the role `docs/pflotran-knowledge-base/example_deck_157a26f7/` plays for PFLOTRAN.

The input-file paths are the deposit's own, relative to `RTM/base_case/` (`../../mesh/...`, `../../data/...`, `../../spinup/...`). The case's run deck is the same derivation with those 19 values made absolute; every other line is identical.

## What it is not

- **Not a runnable case.** The mesh, forcing, LAI, soil-temperature and restart files it names belong to the deposit and are not copied here. The builder reads only this file's text.
- **Not a calibration base.** A calibration runs from its own case's deck, named by that case's config (`A2MC_ATS_DECK`); the values here are the Hubbard Brook study's, not model defaults.
- **Not the output registry.** The fields ATS can produce are `../ats_output_info_88356cde.cdl`, built by `scripts/extract_ats_outputs.py`; this deck contributes to that registry the evaluators and observations it declares.
