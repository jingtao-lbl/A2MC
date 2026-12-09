# ATS adapter (`models/ats/`)

A2MC adapter for **ATS** (the [Advanced Terrestrial Simulator](https://github.com/amanzi/ats)) —
a C++ integrated surface-subsurface hydrology model built on the Amanzi framework.

**Status: v0.1 (standalone-ATS target).** Parameter/output parsing, parameter-file writing,
and version-association are implemented and smoke-tested against real decks. The backend's
run-execution methods are functional-minimal (encode the real `ats <deck>.xml` run shape; the
run-template + observation-injection polish is deferred). Curated seed + RAG index are follow-ups.

## Why ATS is different

ATS breaks A2MC's two ELM-FATES-shaped assumptions:

| | ELM-FATES | ATS |
|---|---|---|
| Parameters | one NetCDF/JSON file, bare names | scattered Teuchos **ParameterList XML**, addressed by path, region-keyed, units-in-name |
| Outputs | NetCDF history tape | **observation files**: delimited-text time series, pre-declared in the deck, which names each file (`.dat`, `.csv`, any suffix) and sets its delimiter |
| Run | CIME `case.submit` | `ats <deck>.xml` (MPI), one workdir per case |
| Source | Fortran | C++ |

## Files

| File | Role |
|---|---|
| `spec.py` | `ATS_SPEC` — identity, param/output regexes + categories, C++ source conventions, version dispatch |
| `parameter_parser.py` | `ATSParameterParser` — flattens an XML deck into `{address: record}`; shared address helpers (`iter_parameters`, `format_address`, `set_parameter_values`) |
| `output_parser.py` | `ATSOutputParser` — reads the deck's `observations` block (primary) or a completed run's observation-file header, whatever the deck named the file |
| `version.py` | `ATSVersion` / `ATSVersionDetector` / `ATSBumpTierClassifier` / `ATSMilestoneMetadata` — `ats-X.Y.Z` tag + git commit |
| `backend.py` | `ATSBackend` — parse/write (complete), create_case/submit/status/extract (v0.1) |
| `prompts.py` | `DOMAIN_SUMMARY` + calibration hints (single source of truth) |
| `datasets.py` | `ATS_DATASETS` — the `ats-88356cde` milestone bundle |
| `tests/fixtures/` | Real input decks (COMPASS oakharbor_{column,transect}, ats-demos priestley_taylor) for parser tests |

## Parameter addressing

A knob is addressed by its full ParameterList path, e.g.:

```
state/evaluators/permeability/value
state/model parameters/WRM parameters/computational domain/van Genuchten alpha [Pa^-1]
```

Region multiplicity is real: the same physical parameter recurs once per mesh region/material,
so the address (not the bare leaf name) is the unique key of a VALUE. `write_parameter_file` sets
values by this address and fails loud on any address not found. The knowledge base keys the
PARAMETER instead, since what is known about it is true of every instance:
`parameter_parser.parameter_name()` gives the name an address is an instance of (the leaf without its
bracketed unit, which the record and the graph node carry in `units`; for an evaluator's constant
`value`, the evaluator's field, `base_porosity`), the curated seed lists each
parameter's addresses under `instances`, and the graph holds one node per parameter with its
addresses attached. A record's `region` is the deepest name on
its address that the deck's `regions` list declares, so a region-keyed Amanzi function
(`base_porosity/function/till/function/function-constant/value`) reports `till`, not its function
type.

## Calibration knobs (physical categories)

`water_retention` (van Genuchten α/n, residual saturation), `permeability`, `porosity`
(+ compressibility), `surface_flow` (Manning), `evapotranspiration` (Priestley-Taylor α,
rooting depth). `ATSParameterParser.calibration_parameters()` returns only these, and within
them never an integer (a count, an index or a switch), an additive evaluator's per-term weight
(judged by the evaluator's type), or a numerical smoothing width.

## Deck tools

| tool | what it does |
|---|---|
| `scripts/derive_ats_deck.py` | derives one deck from another by a recorded YAML spec: keep one branch of the PK tree, drop named evaluators, initial conditions and observation lists, make input paths absolute |
| `tools/check_ats_deck.py` | checks a deck before a run is spent on it: PK tree against PK definitions, input files exist, observation files unique, observed variables producible, `--hydrology-only` |
| `build_scripts/perlmutter_env.sh`, `build_scripts/bootstrap_perlmutter.sh` | the Perlmutter environment and build script; `BUILD.md` has the account |

## Quick check

```python
import models.ats                      # registers the adapter
from models.ats.parameter_parser import ATSParameterParser
from models.ats.output_parser import ATSOutputParser

p = ATSParameterParser().parse("models/ats/tests/fixtures/priestley_taylor.xml")
o = ATSOutputParser().parse("models/ats/tests/fixtures/oakharbor_transect.xml")
```

## Wiki validation

The wiki (`docs/ats-knowledge-base/ats-codebase-wiki-<commit>`) is gated by two tools:

- **Generic V1** — `tools/validate_wiki_vs_source.py --model ats --wiki <dir> --source <ats-anchor-worktree>`:
  every `file:line` citation must resolve. (Its C/D checks report Amanzi out-of-scope refs as
  "unresolved" — see below.)
- **ATS series** — `tools/validate_ats_wiki.py --wiki <dir> --source <ats-anchor-worktree>`: three
  ATS-shaped checks the generic tool can't do — **S1** classifies unresolved refs against the
  spec's Amanzi boundary (`spec.external_symbol_names` / `external_module_patterns`) so the
  verdict is honest; **S2** every page carries a `Source pin` + `Last verified` at the pinned
  commit; **S3** every quoted **factory/type key** exists as a source string literal (catches a
  wrong PK-type string that passes citation checks but breaks an input deck).

`--source` must be the **pinned anchor worktree** (`ats_at_<commit>`), not the sibling `ats/`
checkout — the latter tracks upstream `master` and drifts away from the wiki pin, so validating
against it would silently check the wiki against the wrong tree. See the anchor/worktree layout in
`memory/dev_logs_adapterkitats/20260731a_ATS_Fork_Only_Push_Guard_And_Anchor_Branch_Wired.md`.

Both pass on the current wiki. A **Workflow B semantic audit** (2026-07-27) also verified each
page's prose against source and fixed real defects citation-checking missed (wrong factory keys,
a corrupted class name, an `elm_ats_api` argument inversion) — see
`docs/ats-knowledge-base/wiki_source_validation_42b0e940.md`.

## Next steps (onboard-model arc)

Done at `88356cde`: the wiki (V1 Green, the ATS series PASS), the curated seed (step 7; `tools/check_ats_seed_citations.py` S1 to S6 pass), and the RAG profile and milestone `ats-88356cde` (step 9; every build guard passes). Still open:

- The binary: the build in `build_scripts/` (Amanzi `0fabde95e`, shared libraries), then its archive and `BUILD.md`'s recipe.
- The first case, `use_cases/ATS_HBEF/` (Hubbard Brook Watershed 1, hydrology only): its test run reproduces the published discharge scores and is the adapter's proving run (steps 14 to 17).
- The template backfill from that run, `use_cases/ATS_template/`.
- Coupled ELM-ATS (COMPASS) is phase 2: it reuses this adapter and adds an ELM-namelist path.

The source checkout the build compiles, the ATS submodule of the Amanzi tree, carries the same push guard as the anchor worktree: `origin` push disabled, and the `fork` remote `https://github.com/jingtao-lbl/ats.git`. The Amanzi tree itself has `origin` push disabled and no fork; ATS model-source work goes to the ATS fork.

See `memory/dev_logs_adapterkit/20260727c_Scoping_ATS_Onboarding_Exploration.md`.
