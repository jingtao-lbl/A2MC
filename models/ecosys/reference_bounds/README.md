# ecosys reference bounds

The model's record of literature bounds for the plant-type file, the surface an ecosys parameter list samples. A case reads this before choosing a bound: a bound verified here is a seed for that case, not its evidence (`onboard-case` Step 4b). Every window is in plant-type FILE units, the number typed in the file before the transformations applied on read.

| File | What it holds | Date | State of the bounds |
|---|---|---|---|
| `bounds_literature_review_20261128.md` | the review: what each file value means in ecosys's code, four joint checks on a sampled set, what was and was not taken from EcoSIM and why, findings about the shipped plant types, and the parameters with no measurable counterpart | 2026-11-28 | 43 of the 91 real fields have a literature window; 48 are provisional, each with its reason |
| `bounds_literature_review_20261128_A_optics_canopy.md` to `..._E_ecosim_citation_audit.md` | the five detailed parts the review summarizes: A leaf optics and canopy geometry, B photosynthesis, C root uptake, D stoichiometry, growth yields and seed, E an audit of the EcoSIM claims considered for reuse | 2026-11-28 | every DOI validated in Crossref; abstract-only values marked |
| `ecosys_plant_parameter_reference.csv` | one row per real field: record, units, the documentation's value, the shipped range, the window, central value, `bound_source` and a note | 2026-11-28 | checked by `tools/check_bound_source.py` |
| `shipped_plant_type_values.tsv` | every field's value in the eight shipped plant types: the five of the first ecosys case's base deck and the model's three sample files | 2026-11-28 | the model's own choices, not measurements |

The record is model-level, so its windows span plant functional types. A case's list has one row per plant slot (`scripts/model_generate_bounds.py --model ecosys` drafts it from the case's base deck), and the case's own review narrows these windows to its plant types and site, beside the list it justifies.
