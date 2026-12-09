# DVM-DOS-TEM Wiki Validator Series — `dvmdostem-codebase-wiki-a0d37bcb` vs `dvm-dos-tem`

Expected commit `a0d37bcb` · 60 pages · 177 source files

## Summary

| Check | Result | Detail |
|---|---|---|
| S1 boundary | ✅ PASS | 0 genuinely-unresolved |
| S2 pins | ✅ PASS | 0 issues |
| S3 input names | ✅ PASS | 0 parameter file(s) without a page, 0 label(s) missing, 0 output(s) unnamed, 0 untrue name(s) |

**Overall: PASS**

## S1 — Boundary resolution

- Unresolved routines: 2 external-expected, **0 genuinely unresolved**
- Unresolved module files: 9 external-expected, **0 genuinely unresolved**
- Named only on a line that says the name is gone, and not in the source: 0

All unresolved references are declared external. ✓

<sub>Classified external-expected: asInt, system · File.cpp, File.h, Soil_bgc.cpp, TEM.py, _Bgc.cpp, post_run.py, run_mads_sensitivity.py, validate_dvmdostem_wiki.py, validate_wiki_vs_source.py</sub>

## S2 — Pin-header completeness

- Pages: 59 · expected commit: `a0d37bcb`
- Missing `Source pin`: 0 · Pin names no commit: 0 · Missing `Last verified`: 0 · Wrong commit: 0

Every page carries a Source pin + Last verified at the expected commit. ✓

## S3 — Parameter labels, output variables and command-line options

- Parameter files: 8, labels in all: 198 · files with no reference page of their name: **0**
- Labels a file's own page does not name: **0**
- Output variables of `config/output_spec.csv`: 131 · named by no page: **0**
- Options `src/ArgHandler.cpp` and the shipped Python tools declare: 184
- Names listed that the checkout does not have: **0**
