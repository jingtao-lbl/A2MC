---
**Source pin:** ATS commit `88356cde` (`ats-1.5.0-41-g88356cde`)
**Last verified:** 2026-11-05
---

# ATS Codebase Wiki — `88356cde`

Source-grounded codebase reference for the **Advanced Terrestrial Simulator (ATS)** at commit `88356cde` (`ats-1.5.0-41-g88356cde`, 2025-07-11), the build the Hubbard Brook Watershed 1 study ran (its spin-up log reads `ATS version 1.6-dev_88356cde, Amanzi version 1.6-dev_0fabde95e`). Carried forward on 2026-11-05 from the wiki at `42b0e940` (`ats-1.7-dev-22`), which was generated 2026-05-06 at `b044298a` by A2MC's Workflow A (greenfield) and re-verified against `42b0e940` on 2026-07-27.

## What changed from `42b0e940`

`88356cde` is an ANCESTOR of `42b0e940`: this wiki moves back to an older build. Between them are 462 changed files, 407 of them from ATS's clang-format commit, so most line numbers moved while the code did not.

**How the citations were carried.** `scripts/repin_ats_wiki.py` mapped each of the 460 `file:line` citations through a whitespace-blind token alignment of the two versions of its file: 222 cite identical lines, 232 moved only by the reformat, and 6 were flagged for review (2 whose cited code changed, 4 whose cited lines or file do not exist at `88356cde`). Ten bare "(line N)" references, which name their file only in the sentence, were mapped the same way by hand.

**What was rewritten by hand.** Only 11 of the 146 cited files differ beyond whitespace between the two commits, and every claim citing one of them was re-read against `88356cde`:

| page | what is different at `88356cde` |
|---|---|
| `01_overview/testing.md` | the newest input converter is `xml-1.5-master.py`; it became `xml-1.5-1.6.py` later |
| `03_bgc_transport_deform/surface_balance.md` | the three-component surface energy balance has an empty partial-derivative body and a numerical-difference override, not the later `IsDifferentiableWRT` switch |
| `03_bgc_transport_deform/transport.md` | `SedimentTransport_PK` is a standalone explicit PK, not a `Transport_ATS` subclass, with no plant-drag keys; the biomass evaluator sits under `src/pks/mpc/`; the organic-matter type string is `"organic matter rate"` (also wrong at `42b0e940`) |
| `04_pk_base_mpc/mpc.md` | `Morphology_PK` derives from `PK_MPCSubcycled_ATS`; `MPCFlowTransport` has no member flags and no `CommitStep` override |
| `07_executables_elm_ats_api/elm_ats_api.md` | the C API does not initialize or finalize Kokkos |
| `07_executables_elm_ats_api/ats_driver.md` | bare line references in `main.cc` re-pinned |

**What was added at `88356cde`.** `05_constitutive_relations/parameter_keys.md` is new, written from source at this commit, not carried: no page of the `42b0e940` wiki documented the land-cover parameter keys (the four Priestley-Taylor alphas, rooting, stomatal pressures, albedos, emissivity, Beer's-law coefficients, snow transition depth), snow melt rate, pore compressibility, dessicated zone thickness or the minimum relative permeability, nor the evaporation, transpiration and snowmelt output fields, though they are the parameters a hydrology calibration adjusts. `tools/yaml_wiki_validator.py --model ats` found the gap: 24 of the curated seed's 48 parameters and 7 of its 13 outputs had no wiki row.

The other changed files (`richards_ti.cc`, `eos_evaluator.{hh,cc}`, `transport_ats.hh`, `transport_ats_pk.cc`) change nothing a claim says: a debug-name list, a later dependency hook, and reformatting around unchanged cited code. Every other page is carried over with its citations re-pinned and its text unchanged.

## Scope

Documents the ATS source tree only. ATS is built as part of [Amanzi](https://github.com/amanzi/amanzi), which provides mesh, data structure, multi-physics APIs, and math libraries. Amanzi internals are out of scope.

What ATS solves: integrated surface-subsurface coupled hydrology. Richards equation in subsurface plus surface (overland, Manning) flow. Optional thermal (incl. ice for permafrost), ET, surface energy exchange, snow, ground deformation, and reactive transport via the Alquimia interface. Mimetic finite differences on unstructured prismatic meshes.

For the universal context block injected into every topic, see [`UNIVERSAL_CONTEXT.md`](UNIVERSAL_CONTEXT.md).

## Topic map

| # | Topic | Files | Lines | Description |
|---|---|---|---|---|
| 01 | [`01_overview/`](01_overview/index.md) | 5 | ~676 | Scope, build, regression-test layout, citation map |
| 02 | [`02_flow_energy/`](02_flow_energy/index.md) | 7 | ~1227 | Flow PKs (Richards, surface, permafrost), energy PKs (TwoPhase, ThreePhase), thermal-Richards coupling, snow |
| 03 | [`03_bgc_transport_deform/`](03_bgc_transport_deform/index.md) | 6 | ~1071 | Biogeochem (Alquimia), transport, ground deformation, surface balance, test PKs |
| 04 | [`04_pk_base_mpc/`](04_pk_base_mpc/index.md) | 7 | ~1188 | PK base classes, Multi-Process Coupler taxonomy, BC factory, chem helpers |
| 05 | [`05_constitutive_relations/`](05_constitutive_relations/index.md) | 7 | ~1275 | EOS, water retention (lives under `pks/flow/`), surface-subsurface fluxes, generic and column evaluators, the calibratable parameter keys |
| 06 | [`06_operators/`](06_operators/index.md) | 5 | ~471 | Mimetic FD div-grad, advection (donor upwind), upwinding strategies, deformation operators |
| 07 | [`07_executables_elm_ats_api/`](07_executables_elm_ats_api/index.md) | 7 | ~1590 | ATS driver, Coordinator, mesh factory, **ELM-ATS C API (14 functions)**, registration files, test programs |
| **Total** | | **44** | **~7498** | |

## Entry-point cheat sheet

For ECRP / methodology purposes, these are the highest-leverage citation points.

| Concept | First citation |
|---|---|
| ELM-ATS C API surface | `src/executables/elm_ats_api/elm_ats_api.h:35-126` (14 `extern "C"` functions) |
| `ats_create` / `ats_delete` lifecycle | `src/executables/elm_ats_api/elm_ats_api.cc:20,26` |
| `ats_advance` (per-step coupling driver) | `src/executables/elm_ats_api/elm_ats_api.cc:34` |
| Permafrost MPC (Painter 2016 model) | `src/pks/mpc/mpc_permafrost.hh:23` |
| Coupled water (Coon 2020 surface-subsurface) | `src/pks/mpc/mpc_coupled_water.hh:36` |
| Coupled transport (Molins 2022) | `src/pks/mpc/mpc_coupled_transport.hh:12` |
| Permafrost PK (inherits from Richards) | `src/pks/flow/permafrost_pk.cc` (only ~98 lines override) |
| Five WRM permafrost models (FPD, implicit Painter, McKenzie, SUTRA-Ice, Interfrost) | `src/pks/flow/constitutive_relations/wrm/wrm_*` |
| Single functional deformation strategy | `src/pks/deform/volumetric_deformation.cc` (`"average"` only; `MSTK` and `GLOBAL_OPTIMIZATION` throw) |
| Coordinator (top-level PK driver) | `src/executables/coordinator.cc/hh` |
| Single advection scheme (donor upwind) | `src/operators/advection/advection_factory.cc:29` |

## What changed at this commit (notes for future regen)

- Both `testing/ats-regression-tests/` and `docs/.../ats_demos/` are git submodules and **empty** in this checkout. Run `git submodule update --init --recursive` to populate.
- Five output fields in the ELM-ATS API (`soil_pressure`, `soil_psi`, `sat_ice`, `net_subsurface_fluxes`, `net_runon`) accept pointer arguments but are **never written**. Documented in [`07_executables_elm_ats_api/elm_ats_api.md`](07_executables_elm_ats_api/elm_ats_api.md).
- The Fortran wrapper (`ats.f90`) is materially out of sync with the C header (`elm_ats_api.h`).
- `ats_get_mesh_info` hard-codes lat/lon to Toledo, OH (placeholder).
- `Indexer.hh` is unused.
- The ELM API test suite is disabled in the build (`add_subdirectory(test)` commented out).

These are the kinds of structural facts that the ECRP narrative methodology section can lean on: they show the existing direct-coupling pathway is genuinely under-developed at the API layer, which sharpens the case for an AI/ML emulator-bridged approach.

## How to use this wiki

Start with [`01_overview/index.md`](01_overview/index.md) for orientation, then jump to the topic relevant to your question. Every substantive claim in every file carries a `(path/Module.{cc|hh}:NNN)` citation back to the source. If you find a claim that doesn't verify, please flag it; this wiki is regenerable per the A2MC roadmap.

## Provenance

- Generation method: A2MC `codebase_wiki_generation_roadmap.md` Workflow A (greenfield), 7 parallel `general-purpose` Sonnet subagents.
- Dispatch plan: `/Users/jingtao/Documents/Grant/2026_DOE_ECRP/Full-proposal/Memory/20260506a_ATS_RDycore_Wiki_Dispatch_Plan.md`
- Verification: spot-checks on 5 random `(file:line)` citations all verified exactly.

## Validation status

Validated against `88356cde` on 2026-11-05 (the anchor worktree `ats_at_88356cde`; re-run after `parameter_keys.md` was added, against the Amanzi build tree's `src/physics/ats` submodule at the same commit):

| check | result |
|---|---|
| `tools/validate_wiki_vs_source.py --model ats`: file-citation existence | **482/482** Green |
| line-bound validity | **482/482** Green |
| routine-reference presence | **152/152** Green |
| module-file presence | **317/317** Green |
| `tools/validate_ats_wiki.py`: S1 Amanzi boundary, S2 pins, S3 the deck's factory keys | PASS, PASS, PASS |

Reports: [`../wiki_source_validation_88356cde.md`](../wiki_source_validation_88356cde.md), [`../ats_wiki_validation_88356cde.md`](../ats_wiki_validation_88356cde.md). The wiki this one was carried from has its own records at `42b0e940`.

**Verdict.** Every `(file:line)` citation in this wiki resolves to a real file with a valid line number. Safe to cite from in downstream documents.

**The 28 D5 residuals are all legitimate non-source-tree references that the wiki annotates intentionally:**
- 14 per-category `ats_*_registration.hh` files are **CMake-generated** (`HEADERFILE` directives in `src/*/CMakeLists.txt`).
- `ats_version.hh` is **CMake-generated** from `tools/cmake/ats_version.hh.in`.
- `MatrixMFD.hh`, `MatrixMFD_Coupled_Surf.hh`, `pk_factory_ats.hh`, `pk_physical_base.hh` are **Amanzi-side headers** (not in ATS source); the ATS `.cc` files include them from the Amanzi include path.
- `INSTALL_ATS.md`, `codebase_wiki_generation_roadmap.md` are **cross-repository references**.
- `ISO_Fortran_binding.h` is the **Fortran standard library header**.
- `richards.cc`, `overland_pressure.cc`, `overland_conductivity_model.cc`, `my_pk_registration.hh` appear in the wiki's own "Known issues" annotation prose explaining that those bare names are wrong; the real citations elsewhere in the wiki use the correct file names.
