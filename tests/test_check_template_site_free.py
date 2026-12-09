"""tools/check_template_site_free.py: a template carries the model's structure and nothing of a case.

visibility: public

Every check is shown to FAIL on a fixture that has the defect, then the clean fixture is shown to
pass, so a pass is never vacuous. The shipped templates are held to the structural checks.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import check_template_site_free as cts  # noqa: E402


def template(tmp):
    t = tmp / "Fake_template"
    for d in ("config", "case_template", "validation", "memory/logs", "memory/gained_knowledge", "parameters"):
        (t / d).mkdir(parents=True, exist_ok=True)
    (t / "config" / "fake_template_config.sh").write_text(
        'export A2MC_HPC_ACCOUNT="<HPC_ACCOUNT>"\n'
        'export A2MC_BASE_NAMELIST="${A2MC_USE_CASE_DIR}/case_template/run.nml"\n')
    (t / "case_template" / "run.nml").write_text("&x\n  case_name = '<CASE>'  ! worked example: Somesite\n/\n")
    (t / "validation" / "targets.yaml").write_text(
        "# The Somesite case scored these first.\nsite: MySite\nstart_year: <START_YEAR>\n"
        "targets:\n  GPP:\n    observed: X.X\n")
    (t / "memory" / "logs" / "README.md").write_text("# logs\n")
    (t / "memory" / "gained_knowledge" / "discoveries.json").write_text(json.dumps({"_comment": "x", "discoveries": []}))
    (t / "parameters" / "parameter_list_template.csv").write_text("name,pft\n")
    return t


def case(tmp):
    c = tmp / "Fake_Somesite"
    (c / "config").mkdir(parents=True)
    (c / "config" / "fake_somesite_config.sh").write_text(
        'export A2MC_HPC_ACCOUNT="proj77"\nexport A2MC_MODEL_PATH="/global/cfs/cdirs/proj77/u/model"\n')
    return c


def msgs(t, c=None, strict=False):
    return [m for _, _, m in cts.check(str(t), str(c) if c else None, strict)]


def test_the_clean_fixture_passes_every_check(tmp_path):
    t, c = template(tmp_path), case(tmp_path)
    assert cts.check(str(t), str(c), strict=True) == []


def test_a_case_product_fails(tmp_path):
    t = template(tmp_path)
    (t / "memory" / "logs" / "20260101a_phase0.md").write_text("x")
    assert any("case product" in m for m in msgs(t))


def test_the_build_page_passes_and_any_other_model_evolution_file_fails(tmp_path):
    """The model's build page (tools/model_build_lineage.py, round-housekeeping step 7b) ships in the template, its
    published `archives` list included; a host path in its JSON is still found, and a model-evolution RECORD beside
    it is still a case product."""
    t = template(tmp_path)
    me = t / "memory" / "model_evolution"
    me.mkdir(parents=True)
    (me / "README.md").write_text("# model evolution\n")
    (me / "MODEL_BUILDS.md").write_text("| case | build |\n|---|---|\n| Fake_Somesite | develop_abc |\n")
    (me / "MODEL_BUILDS.json").write_text(json.dumps({"archives": [{"build": "develop_abc"}], "cases": [{"case": "Fake_Somesite"}]}))
    assert cts.check(str(t)) == []
    (me / "MODEL_BUILDS.json").write_text(json.dumps({"archives": [{"path": "/global/cfs/cdirs/proj77/bin/model"}]}))
    assert any("host path" in m for m in msgs(t))
    (me / "MODEL_BUILDS.json").write_text(json.dumps({"archives": []}))
    (me / "20261124a_model_evolution_r01_fix.md").write_text("x")
    assert any("case product" in m for m in msgs(t))


def test_a_data_file_fails(tmp_path):
    t = template(tmp_path)
    (t / "case_template" / "forcing.nc").write_bytes(b"\x89HDF")
    assert any("data file" in m for m in msgs(t))


def test_a_declared_example_parameter_list_passes_and_any_other_csv_fails(tmp_path):
    """A template may ship ONE worked example list: named `<model>_example_param_list.csv` and
    declaring itself EXAMPLE before its header row. A name alone, or a declaration alone, is not enough."""
    t = template(tmp_path)
    ex = t / "parameters" / "fake_example_param_list.csv"
    declared = "# FAKE -- EXAMPLE parameter list, derived from the example deck\nname,pft,lower,upper\nK,soil,1,2\n"
    ex.write_text(declared)
    assert not any("data file" in m for m in msgs(t))
    ex.write_text("name,pft,lower,upper\nK,soil,1,2\n")                     # the name, no declaration
    assert any("data file" in m for m in msgs(t))
    ex.write_text("name,pft,lower,upper\n# EXAMPLE parameter list\nK,soil,1,2\n")   # declared too late
    assert any("data file" in m for m in msgs(t))
    ex.unlink()
    (t / "parameters" / "fake_param_list.csv").write_text(declared)        # the declaration, wrong name
    assert any("data file" in m for m in msgs(t))


def test_a_non_empty_store_fails(tmp_path):
    t = template(tmp_path)
    (t / "memory" / "gained_knowledge" / "discoveries.json").write_text(json.dumps({"discoveries": [{"id": 1}]}))
    assert any("store" in m for m in msgs(t))


def test_a_host_path_fails(tmp_path):
    t = template(tmp_path)
    (t / "case_template" / "run.nml").write_text("&x\n  f = '/global/cfs/cdirs/proj77/in.nc'\n/\n")
    assert any("host path" in m for m in msgs(t))


def test_the_case_name_fails_in_a_value_even_with_an_underscore(tmp_path):
    """`\\b` misses `Somesite_1996`, because an underscore is a word character."""
    t, c = template(tmp_path), case(tmp_path)
    (t / "case_template" / "run.nml").write_text("&x\n  case_name = 'Somesite_1996_spinup'\n/\n")
    assert any("reference case's name" in m for m in msgs(t, c))


def test_the_case_name_is_allowed_in_a_comment(tmp_path):
    """Case NAMES ship as worked-example citations; case CONTENT does not."""
    t, c = template(tmp_path), case(tmp_path)
    assert not any("reference case's name" in m for m in msgs(t, c))


def test_a_case_value_fails(tmp_path):
    t, c = template(tmp_path), case(tmp_path)
    (t / "case_template" / "launch.sh").write_text("#!/bin/bash\nsrun --account proj77 x\n")
    assert any("A2MC_HPC_ACCOUNT value" in m for m in msgs(t, c))


def test_strict_fields_fail_when_concrete(tmp_path):
    t = template(tmp_path)
    (t / "validation" / "targets.yaml").write_text(
        "site: Somesite\nstart_year: 2006\ntargets:\n  GPP:\n    observed: 1766.8\n    window_years: [2012, 2022]\n")
    (t / "case_template" / "run.nml").write_text("&x\n  start_date = '20060101000000'\n/\n")
    (t / "case_template" / "launch.sh").write_text("#!/bin/bash\n#SBATCH --account=proj77\n")
    m = " | ".join(msgs(t, strict=True))
    for what in ("site: names a site", "start_year holds", "observed: holds", "window_years holds",
                 "start_date holds", "#SBATCH account"):
        assert what in m, what
    assert not any("holds" in x for x in msgs(t)), "field checks run only with --strict"


def test_a_declared_sentinel_observed_passes_and_an_undeclared_one_fails(tmp_path):
    """ATS's discharge_series scores against observed 1.0, a sentinel, not a site value."""
    t = template(tmp_path)
    tgt = t / "validation" / "targets.yaml"
    tgt.write_text("targets:\n  Q:\n    observed: 1.0   # SENTINEL: the reduce returns 1.0 + cost\n")
    assert not any("observed: holds" in x for x in msgs(t, strict=True))
    tgt.write_text("targets:\n  Q:\n    observed: 1.0   # sentinel-ish note\n")
    assert any("observed: holds" in x for x in msgs(t, strict=True))
    tgt.write_text("targets:\n  Q:\n    observed: 1766.8\n")
    assert any("observed: holds" in x for x in msgs(t, strict=True))


def test_a_config_pointing_at_a_run_file_the_template_lacks_fails(tmp_path):
    """The defect behind architecture B: a scaffolded case born pointing at a namelist nowhere."""
    t = template(tmp_path)
    (t / "case_template" / "run.nml").unlink()
    assert any("does not ship" in m for m in msgs(t))


def test_the_shipped_templates_pass_the_structural_checks():
    tpls = sorted(p for p in (ROOT / "use_cases").glob("*_template") if p.is_dir())
    assert tpls, "no *_template directory found"
    for t in tpls:
        assert cts.check(str(t)) == [], t.name
