# Per-model script scaffolds

`scripts/init_adapter.py --model <name>` renders each `*.tmpl` here into the repository as that model's own script, replacing `{{model}}` (the adapter's directory name) and `{{Display}}` (its display name). Only the scripts that are thin entries over a shared part are scaffolded; the rest of a model's script set is written for the model, from a sibling's. The whole set, and which of it a model still lacks, is `python3 tools/model_script_set.py --model <name>`.

| template | becomes | shared part |
|---|---|---|
| `validate_MODEL_wiki.py.tmpl` | `tools/validate_<name>_wiki.py` | `tools/validate_model_wiki.py` |
| `repin_MODEL_wiki.py.tmpl` | `scripts/repin_<name>_wiki.py` | `scripts/repin_model_wiki.py` |
| `run_MODEL_smoke_ensemble.py.tmpl` | `scripts/run_<name>_smoke_ensemble.py` | `scripts/run_smoke_ensemble.py` |
| `MODEL_evaluate_case.py.tmpl` | `tools/<name>_evaluate_case.py` | `tools/model_evaluate_case.py` |

A scaffold that still needs the model's own part carries a line with `SCAFFOLD-TODO`, and the onboarding check fails that row until the part is written and the line removed. A file that already exists is never overwritten.
