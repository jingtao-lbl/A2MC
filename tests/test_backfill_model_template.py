"""tools/backfill_model_template.py: a model's template from its first real case plus use_cases/TEMPLATE/.

visibility: public

Two fixtures, both in a throwaway clone so nothing touches the repository:
  * a SYNTHETIC first case, carrying every kind of site content and every kind of case product, so
    each rule (carried, de-sited, renamed, dropped) has something to act on;
  * a ROUND TRIP through EcoSIM's hand-authored template: scaffold a case from it, fill its
    placeholders with site values, backfill, and require the skeleton and the config back unchanged.
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import backfill_model_template as bmt  # noqa: E402
import create_use_case as cuc  # noqa: E402
from check_template_site_free import check as site_free  # noqa: E402

HEX = "c9a0b3a0d6a5ffb30f62416be658563be5044284b23922f7d21ac50fffe13b2c"
# The skeleton files whose EcoSIM_template copy differs from TEMPLATE/ only by the substitution table.
PURE_SKELETON = ("memory/SIMULATIONS_r01.md", "memory/logs/README.md", "memory/run_records_r01.json",
                 "reports/README.md", "validation/data/README.md", "scripts/README.md",
                 "memory/gained_knowledge/README.md", "memory/gained_knowledge/discoveries.json",
                 "memory/gained_knowledge/experiments.json", "memory/gained_knowledge/failed_approaches.json")
# (EcoSIM_template's parameters.json carries a hand-written note TEMPLATE/'s lacks, so it is not pure.)


def clone(tmp, with_ecosim_template=False):
    root = tmp / "repo"
    (root / "use_cases").mkdir(parents=True)
    shutil.copytree(ROOT / "use_cases" / "TEMPLATE", root / "use_cases" / "TEMPLATE",
                    ignore=shutil.ignore_patterns(".ipynb_checkpoints", "__pycache__"))
    if with_ecosim_template:
        shutil.copytree(ROOT / "use_cases" / "EcoSIM_template", root / "use_cases" / "EcoSIM_template",
                        ignore=shutil.ignore_patterns(".ipynb_checkpoints", "__pycache__"))
    (root / "a2mc_config.sh").write_text("# stub\n")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    return root


def synthetic_case(root):
    c = root / "use_cases" / "EcoSIM_Somesite"
    for d in ("config", "case_template", "validation/data", "parameters", "memory/logs",
              "memory/phase_results/20260101a_x", "memory/gained_knowledge", "reports", "scripts"):
        (c / d).mkdir(parents=True, exist_ok=True)
    cfg = (root / "use_cases/TEMPLATE/config/ecosim_template_config.sh").read_text()
    cfg = cfg.replace("<PATH_TO_ECOSIM_CHECKOUT>", "/global/cfs/cdirs/proj77/u/EcoSIM")
    cfg = cfg.replace("<HPC_ACCOUNT>", "proj77").replace("<CASE>", "Somesite")
    cfg = cfg.replace("case_template/run.nml", "case_template/run_spinup.nml")      # the case ran another name
    cfg += (f'\nexport A2MC_ECOSIM_BINARY_SHA256="{HEX}"\n'
            'export A2MC_EXTRA_INPUT="/global/cfs/cdirs/proj77/u/data/extra.nc"\n')
    (c / "config" / "ecosim_somesite_config.sh").write_text(cfg)
    (c / "config" / "ecosim_somesite_config_r2.sh").write_text("source x\n")          # a round wrapper
    (c / "config" / "binary_archive_manifest.json").write_text(json.dumps({"archives": [{"sha": HEX}]}))
    (c / "case_template" / "run_spinup.nml").write_text(
        "&ecosim\n"
        "    case_name = 'Somesite_2006_2023'\n"
        "    ! Inputs: Someone's delivery for Somesite.\n"
        "    pft_file_in = '/global/cfs/cdirs/proj77/u/EcoSIM_Somesite/inputs/somesite/pft.nc'\n"
        "    start_date = '20060101000000'\n"
        "    forc_periods = 2006, 2023, 1\n"
        "    url = 'https://github.com/x/y'\n"
        "/\n")
    (c / "case_template" / "run_r2_variant.nml").write_text("&ecosim\n/\n")
    (c / "case_template" / "submit_ensemble_array.sh").write_text(
        "#!/bin/bash\n#SBATCH --account=proj77\n#SBATCH --job-name=Somesite_ens\nsrun x\n")
    (c / "case_template" / "README.md").write_text("old index\n")
    (c / "validation" / "targets.yaml").write_text(
        "# Somesite was measured by a field team in 2012.\n"
        "site: Somesite\nstart_year: 2006\nobservation_source: field team archive\n"
        "targets:\n  GPP:\n    variable: GPP\n    reduce: annual\n    window_years: [2012, 2022]\n"
        "    observed: 1766.83  # mean of 11 years\n    uncertainty: 0.3\n")
    (c / "validation" / "data" / "fluxes.csv").write_text("t,gpp\n")
    (c / "parameters" / "base.nc").write_bytes(b"\x89HDF")
    (c / "memory" / "logs" / "20260101a_phase0.md").write_text("log")
    (c / "memory" / "phase_results" / "20260101a_x" / "fig.png").write_bytes(b"png")
    (c / "memory" / "run_records_r01.json").write_text(json.dumps({"records": [{"status": "completed"}]}))
    (c / "memory" / "gained_knowledge" / "discoveries.json").write_text(json.dumps({"discoveries": [{"id": 1}]}))
    (c / "reports" / "R1.md").write_text("report")
    (c / "scripts" / "plot_fig1.py").write_text('"""plot"""\n')
    (c / "research_plan.md").write_text("plan")
    return c


def test_the_synthetic_first_case_becomes_a_site_free_template(tmp_path):
    root = clone(tmp_path)
    case = synthetic_case(root)
    out = root / "use_cases" / "EcoSIM_template"
    findings, review = bmt.backfill(case, out, "ecosim", root=root)
    assert findings == [], findings

    files = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}
    for dropped in ("memory/logs/20260101a_phase0.md", "memory/phase_results/20260101a_x/fig.png",
                    "reports/R1.md", "validation/data/fluxes.csv", "parameters/base.nc", "research_plan.md",
                    "scripts/plot_fig1.py", "case_template/run_r2_variant.nml",
                    "config/binary_archive_manifest.json", "config/ecosim_somesite_config_r2.sh"):
        assert dropped not in files, dropped
    assert json.loads((out / "memory/run_records_r01.json").read_text())["records"] == []
    assert json.loads((out / "memory/gained_knowledge/discoveries.json").read_text())["discoveries"] == []

    # the base run file arrives under the name the template's config points at
    assert "case_template/run.nml" in files and "case_template/run_spinup.nml" not in files
    nml = (out / "case_template" / "run.nml").read_text()
    assert "Somesite" not in nml.split("!")[0] and "/global/" not in nml and "proj77" not in nml
    assert "start_date = '<START_DATE>'" in nml and "forc_periods = <FORC_PERIODS>" in nml
    assert "https://github.com/x/y" in nml, "a URL is not an absolute path"
    sub = (out / "case_template" / "submit_ensemble_array.sh").read_text()
    assert "--account=<HPC_ACCOUNT>" in sub and "--job-name=<CASE>_ens" in sub

    cfg = (out / "config" / "ecosim_template_config.sh").read_text()
    assert "<A2MC_ECOSIM_BINARY_SHA256>" in cfg and HEX not in cfg
    assert '"<A2MC_EXTRA_INPUT>"' in cfg and "/global/" not in cfg, "a host-path value takes its key's placeholder"
    assert "case_template/run.nml" in cfg, "the step-14 config's pointer is kept"

    tgt = (out / "validation" / "targets.yaml").read_text()
    assert "observed: X.X" in tgt and "site: MySite" in tgt and "1766" not in tgt
    assert "<START_YEAR>" in tgt and "<WINDOW_YEARS>" in tgt and "field team" not in tgt
    assert "measured by" not in tgt, "the case's prose stays with the case"

    assert any("Someone's delivery" in r for r in review), "a carried comment must reach the review list"
    assert "case_template/README.md" in files and "old index" not in (out / "case_template/README.md").read_text()


def test_it_refuses_to_overwrite_a_template(tmp_path):
    root = clone(tmp_path)
    case = synthetic_case(root)
    out = root / "use_cases" / "EcoSIM_template"
    out.mkdir()
    with pytest.raises(SystemExit, match="REFUSED"):
        bmt.backfill(case, out, "ecosim", root=root)


def test_it_refuses_a_model_with_no_step_14_config(tmp_path):
    root = clone(tmp_path)
    case = synthetic_case(root)
    (root / "use_cases/TEMPLATE/config/ecosim_template_config.sh").unlink()
    with pytest.raises(SystemExit, match="step 14"):
        bmt.backfill(case, tmp_path / "out", "ecosim", root=root)


def test_a_round_trip_through_the_ecosim_template_gives_its_skeleton_and_config_back(tmp_path):
    root = clone(tmp_path, with_ecosim_template=True)
    demo = cuc.create("ecosim", "Demo", root=root)
    values = {"HPC_ACCOUNT": "proj77", "CASE": "Demo", "CASE_NAME": "Demo"}
    for f in [*demo.glob("config/*.sh"), *demo.glob("case_template/*"), demo / "validation/targets.yaml"]:
        if f.is_file() and f.name != "README.md":
            f.write_text(re.sub(r"<([A-Za-z][A-Za-z0-9_]{2,})>",
                                lambda m: values.get(m.group(1), "/global/cfs/cdirs/proj77/u/" + m.group(1).lower())
                                if "PATH" in m.group(1) or m.group(1) in values else m.group(0), f.read_text()))
    out = root / "use_cases" / "Rebuilt"
    findings, review = bmt.backfill(demo, out, "ecosim", root=root)
    assert findings == [], findings
    tpl = ROOT / "use_cases" / "EcoSIM_template"
    for rel in PURE_SKELETON:
        assert (out / rel).read_text() == (tpl / rel).read_text(), rel
    assert (out / "config/ecosim_template_config.sh").read_text() == \
        (tpl / "config/ecosim_template_config.sh").read_text()
    leftover = [p for p in out.rglob("*") if p.is_file() and ("proj77" in p.read_text(errors="ignore")
                                                              or "/global/cfs" in p.read_text(errors="ignore"))]
    assert not leftover, leftover


def test_a_refresh_carries_the_model_templates_promoted_scripts(tmp_path):
    """Fails on a backfill that drops every script: a refresh merged by review would lose the promoted one."""
    root = clone(tmp_path, with_ecosim_template=True)
    promoted = root / "use_cases" / "EcoSIM_template" / "scripts" / "screen_params.py"
    promoted.parent.mkdir(exist_ok=True)
    promoted.write_text('"""TEMPLATE: screen the parameters against the targets."""\n')
    case = synthetic_case(root)
    out = root / "use_cases" / "EcoSIM_template_refresh"
    findings, review = bmt.backfill(case, out, "ecosim", root=root)
    assert (out / "scripts" / "screen_params.py").read_text() == promoted.read_text()
    assert any(r.startswith("carried: scripts/screen_params.py from EcoSIM_template") for r in review)
    assert not (out / "scripts" / "plot_fig1.py").exists(), "the CASE's own scripts are still dropped"


def test_CONTROL_with_no_existing_template_nothing_is_carried(tmp_path):
    root = clone(tmp_path)
    case = synthetic_case(root)
    out = root / "use_cases" / "EcoSIM_template"
    _findings, review = bmt.backfill(case, out, "ecosim", root=root)
    assert not any(r.startswith("carried:") for r in review)


def test_an_interpreter_line_is_kept_as_written(tmp_path):
    """`#!/bin/bash` holds an absolute path and is not a site value: rewritten, the script no longer runs."""
    d = bmt.Desiter.__new__(bmt.Desiter)
    d.name, d.short, d.subst, d.review = "Model_Case", "Case", {}, []
    assert d.line("#!/bin/bash", ".sh", "case_template/run.sh", 1) == "#!/bin/bash"
    assert d.line("#!/usr/bin/env python", ".py", "scripts/x.py", 1) == "#!/usr/bin/env python"
    assert "/global/project/data" not in d.line("DATA=/global/project/data", ".sh", "case_template/run.sh", 2)


def test_a_device_path_is_kept_and_a_discard_is_flagged(tmp_path):
    """`< /dev/null` matched the absolute-path pattern and became `< <ABSOLUTE_PATH>`, which breaks the
    command; a device path is the machine's, so it is kept, and a `/dev/null` is listed for review
    because a template should not discard a log, an error or an input. A site path is still replaced."""
    d = bmt.Desiter.__new__(bmt.Desiter)
    d.name, d.short, d.subst, d.review = "Model_Case", "Case", {}, []
    out = d.line('  bash "$dir/submit.sh" > "$log" 2>&1 < /dev/null', ".sh", "case_template/run.sh", 5)
    assert out.endswith("< /dev/null") and "<ABSOLUTE_PATH>" not in out, out
    assert any(r.startswith("discard  case_template/run.sh:5:") for r in d.review), d.review
    d.review = []
    py = d.line("    subprocess.run(cmd, stdout=subprocess.DEVNULL)", ".py", "scripts/x.py", 9)
    assert "DEVNULL" in py and any(r.startswith("discard  scripts/x.py:9:") for r in d.review), d.review
    d.review = []
    assert "/global/project/data" not in d.line("DATA=/global/project/data", ".sh", "case_template/run.sh", 2)
    assert not any(r.startswith("discard") for r in d.review), d.review


def test_a_refresh_carries_the_readme_of_the_promoted_scripts(tmp_path):
    """Fails on a backfill that leaves the shared skeleton's README beside a model's promoted scripts:
    the model's own sentences about them would be lost when the refresh is merged."""
    root = clone(tmp_path, with_ecosim_template=True)
    scripts = root / "use_cases" / "EcoSIM_template" / "scripts"
    scripts.mkdir(exist_ok=True)
    (scripts / "screen_params.py").write_text('"""TEMPLATE: screen the parameters against the targets."""\n')
    readme = scripts / "README.md"
    readme.write_text(readme.read_text() + "\nA sentence only this model's template carries.\n")
    case = synthetic_case(root)
    out = root / "use_cases" / "EcoSIM_template_refresh"
    findings, review = bmt.backfill(case, out, "ecosim", root=root, write_index=False)
    assert "A sentence only this model's template carries." in (out / "scripts" / "README.md").read_text()
    assert any(r.startswith("carried: scripts/README.md from EcoSIM_template") for r in review)
