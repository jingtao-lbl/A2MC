# Adapter Conformance Validator — ecosys

**Adapter path:** `models/ecosys`
**Timestamp:** 2026-11-28T01:54:40+00:00
**Overall verdict:** **Yellow**

## Dimension summary

| Dim | Name | Pass | Total | Ratio | Verdict |
|-----|------|------|-------|-------|---------|
| 1 | Required files present | 11 | 11 | 100% | PASS |
| 2 | ModelSpec registered | 2 | 2 | 100% | PASS |
| 3 | ModelBackend conformance | 10 | 10 | 100% | PASS |
| 4 | TODO(adapter-kit) markers resolved | 27 | 37 | 73% | WARN |
| 5 | parameter_parser produces non-empty output | 1 | 1 | 100% | PASS |
| 6 | output_parser produces non-empty output | 1 | 1 | 100% | PASS |
| 7 | Datasets registered | 1 | 1 | 100% | PASS |

## Verdict scheme

- **PASS** if dimension's pass-ratio ≥ 90%
- **WARN** if 70–90%
- **FAIL** if < 70%

Overall:

- **Green** if all dimensions PASS
- **Yellow** if any WARN, none FAIL
- **Red** if any FAIL

## Dimension 1: Required files present — PASS

### Passes (11)

- __init__.py present (models/ecosys/__init__.py)
- spec.py present (models/ecosys/spec.py)
- backend.py present (models/ecosys/backend.py)
- datasets.py present (models/ecosys/datasets.py)
- prompts.py present (models/ecosys/prompts.py)
- version.py present (models/ecosys/version.py)
- parameter_parser.py present (models/ecosys/parameter_parser.py)
- output_parser.py present (models/ecosys/output_parser.py)
- curated_seed.yaml present (models/ecosys/curated_seed.yaml)
- README.md present (models/ecosys/README.md)
- runtemplates/ has 2 template(s) (models/ecosys/runtemplates)

## Dimension 2: ModelSpec registered — PASS

### Passes (2)

- models.ecosys imported successfully
- registry.get_model('ecosys') returned backend with spec.name='ecosys'

## Dimension 3: ModelBackend conformance — PASS

### Passes (10)

- backend is a ModelBackend subclass (EcosysBackend)
- backend.spec.name = 'ecosys' matches model name
- backend.parse_parameters present and callable
- backend.parse_outputs present and callable
- backend.write_parameter_file present and callable
- backend.create_case present and callable
- backend.submit_ensemble present and callable
- backend.check_case_status present and callable
- backend.extract_history_variables present and callable
- backend.list_diagnostic_tools present and callable

## Dimension 4: TODO(adapter-kit) markers resolved — WARN

### Warnings

- **WARN:** TODO marker present: #   1. Replace each `# TODO(adapter-kit):` marker (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:13)
- **WARN:** TODO marker present: full_name: "TODO(adapter-kit): Category One Display Name" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:29)
- **WARN:** TODO marker present: description: "TODO(adapter-kit): What process kinship does this group represent?" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:30)
- **WARN:** TODO marker present: full_name: "TODO(adapter-kit): Category Two Display Name" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:38)
- **WARN:** TODO marker present: description: "TODO(adapter-kit): What process kinship does this group represent?" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:39)
- **WARN:** TODO marker present: full_name: "TODO(adapter-kit): Category Three Display Name" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:49)
- **WARN:** TODO marker present: description: "TODO(adapter-kit): What process kinship does this group represent?" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:50)
- **WARN:** TODO marker present: description: "TODO(adapter-kit): one-line description of what this mechanism does." (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:64)
- **WARN:** TODO marker present: code_reference: "TODO(adapter-kit): SourceFile.F90::routine_name" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:65)
- **WARN:** TODO marker present: doc_reference: "TODO(adapter-kit): user-guide section name or wiki path" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:66)
- **WARN:** TODO marker present: TODO(adapter-kit): calibration context for this mechanism. (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:73)
- **WARN:** TODO marker present: description: "TODO(adapter-kit): one-line description" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:79)
- **WARN:** TODO marker present: code_reference: "TODO(adapter-kit): SourceFile.F90::routine_name" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:80)
- **WARN:** TODO marker present: doc_reference: "TODO(adapter-kit): user-guide section" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:81)
- **WARN:** TODO marker present: TODO(adapter-kit): calibration context. (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:87)
- **WARN:** TODO marker present: description: "TODO(adapter-kit): one-line description" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:91)
- **WARN:** TODO marker present: code_reference: "TODO(adapter-kit): SourceFile.F90::routine_name" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:92)
- **WARN:** TODO marker present: doc_reference: "TODO(adapter-kit): user-guide section" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:93)
- **WARN:** TODO marker present: TODO(adapter-kit): calibration context. (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:100)
- **WARN:** TODO marker present: description: "TODO(adapter-kit): what does this variable represent? Units?" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:110)
- **WARN:** TODO marker present: TODO(adapter-kit): how to interpret this variable during calibration. (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:116)
- **WARN:** TODO marker present: description: "TODO(adapter-kit): description" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:121)
- **WARN:** TODO marker present: diagnostic_value: "TODO(adapter-kit): interpretation guidance" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:125)
- **WARN:** TODO marker present: description: "TODO(adapter-kit): description" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:129)
- **WARN:** TODO marker present: diagnostic_value: "TODO(adapter-kit): interpretation guidance" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:134)
- **WARN:** TODO marker present: description: "TODO(adapter-kit): description" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:138)
- **WARN:** TODO marker present: diagnostic_value: "TODO(adapter-kit): interpretation guidance" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:141)
- **WARN:** TODO marker present: description: "TODO(adapter-kit): description" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:145)
- **WARN:** TODO marker present: diagnostic_value: "TODO(adapter-kit): interpretation guidance" (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:148)
- **WARN:** TODO marker present: TODO(adapter-kit): typical range, sign convention, gotchas. (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:168)
- **WARN:** TODO marker present: TODO(adapter-kit): calibration context. (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:182)
- **WARN:** TODO marker present: TODO(adapter-kit): calibration context. (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:193)
- **WARN:** TODO marker present: TODO(adapter-kit): calibration context. (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:205)
- **WARN:** TODO marker present: TODO(adapter-kit): calibration context. (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/curated_seed.yaml:217)
- **WARN:** TODO marker present: TODO(adapter-kit): one-paragraph summary of your model. (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/prompts.py:24)
- **WARN:** TODO marker present: # TODO(adapter-kit): if your model has additional prompt patterns (e.g., (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/prompts.py:44)
- **WARN:** TODO marker present: it to `models/<yourmodel>/` and replace the `# TODO(adapter-kit):` markers to (/global/u1/j/jingtao/A2MC-adapter/models/ecosys/README.md:4)

## Dimension 5: parameter_parser produces non-empty output — PASS

### Passes (1)

- EcosysParameterParser.parse() returned 101 record(s)

## Dimension 6: output_parser produces non-empty output — PASS

### Passes (1)

- EcosysOutputParser.parse() returned 595 record(s)

## Dimension 7: Datasets registered — PASS

### Passes (1)

- 1 dataset version(s) registered: ['ecosys-8e15619']

## Triage discipline (per docs/a2mc_reference/rag_validation_workflow.md)

Each finding falls into one of four categories — categorize before fixing:

| Category | Action | Where the fix lives |
|---|---|---|
| Real fabrication / drift | Patch the artifact | adapter source |
| Validator false positive | Add filter pattern | this validator script |
| By-design scope mismatch | Tag with metadata | spec / dataset entry |
| Threshold mis-calibration | Adjust threshold | this validator script |

