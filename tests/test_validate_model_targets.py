"""Tests for tools/validate_model_targets.py — the backend-dispatched targets.yaml gate.

Driven through the real CLI rather than an internal function, because the whole check lives
inside `main()`; a subprocess test pins the actual contract (exit code + rule tags) and stays
valid if the internals are later refactored.

Target docs are BUILT AS DICTS and yaml-dumped rather than assembled from indented string
fragments — a dedent/concat fixture silently produced unparseable YAML while still returning
a plausible-looking exit code, which is exactly the sort of fixture bug that makes a test
report on nothing.

Exit codes under test: 0 clean · 1 warnings only · 2 any error.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
VALIDATOR = REPO / "tools" / "validate_model_targets.py"


def _run(targets_path: Path, model: str = "ecosim", extra=()):
    """Run the validator CLI; return (returncode, combined output)."""
    res = subprocess.run(
        [sys.executable, str(VALIDATOR), "--model", model, "--targets", str(targets_path), *extra],
        capture_output=True, text=True, cwd=str(REPO),
    )
    return res.returncode, res.stdout + res.stderr


def _write(tmp_path: Path, target: dict, name: str = "NPP") -> Path:
    """Write a minimal but REAL targets.yaml carrying one target.

    NPP_pft is active-by-default in EcoSIM's registry, so this isolates the time-reduction
    rule (G6) from the variable rules (G2/G3).
    """
    doc = {
        "site": "TestSite",
        "model": "ecosim",
        "start_year": 2006,
        "cost_config": {"error_method": "relative_error", "aggregation_method": "rmsre"},
        "targets": {name: target},
    }
    p = tmp_path / "targets.yaml"
    p.write_text(yaml.safe_dump(doc, sort_keys=False))
    # Fail loudly here rather than let a malformed fixture mimic a validator verdict.
    assert yaml.safe_load(p.read_text())["targets"][name], "fixture did not round-trip"
    return p


def _base(**extra) -> dict:
    t = {"variable": "NPP_pft", "pft": 1, "reduce": "annual", "observed": 500.0,
         "units": "gC/m2/yr"}
    t.update(extra)
    return t


def test_window_years_only_target_is_accepted(tmp_path):
    """A `window_years`-only target must NOT raise G6.

    REGRESSION (2026-08-14): G6 tested only for the literal keys `window` and `time`, so a
    target using `window_years` -- the leap-safe field the EcoSIM backend actually PREFERS
    (`models/ecosim/backend.py::_select_years`: "prefer explicit `window_years` (absolute
    calendar years), else fall back to the legacy timestep `window`") -- was reported as
    having no time reduction at all. That was 7 false errors across the two live EcoSIM
    cases, and it got WORSE the more a targets file was modernised off the legacy field.
    """
    p = _write(tmp_path, _base(window_years=[2006, 2023]))
    rc, out = _run(p)
    assert "[G6]" not in out, f"window_years must satisfy the time-reduction rule:\n{out}"
    assert rc == 0, f"expected a clean pass, got rc={rc}:\n{out}"


def test_legacy_window_still_accepted(tmp_path):
    """The legacy `window` field must keep working — the fix ADDS a field, never replaces one.

    PFLOTRAN's targets use `window` (in hours) and BioCON's older targets carry both.
    """
    p = _write(tmp_path, _base(window=[4380, 8395]))
    rc, out = _run(p)
    assert "[G6]" not in out, out
    assert rc == 0, out


def test_no_time_field_at_all_still_errors(tmp_path):
    """The rule must still FAIL when NO time reduction is given — otherwise the fix would
    turn a real check into one that cannot fail (`feedback_a_check_that_cannot_fail`)."""
    p = _write(tmp_path, _base())
    rc, out = _run(p)
    assert "[G6]" in out, f"a target with no window/time/window_years must raise G6:\n{out}"
    assert rc == 2, out


@pytest.mark.parametrize("bad,why", [
    ([2023, 2006], "lo > hi"),
    ([2006], "not a 2-element list"),
])
def test_malformed_window_years_errors(tmp_path, bad, why):
    """A malformed `window_years` must be caught, not merely accepted for being present.

    Mirrors the shape check the legacy `window` branch already had; without it, adding
    window_years to the accepted set would let `[2023, 2006]` through as "a time reduction
    is defined" and fail later inside the reducer instead.
    """
    p = _write(tmp_path, _base(window_years=bad))
    rc, out = _run(p)
    assert "[G6]" in out, f"malformed window_years ({why}) must raise G6:\n{out}"
    assert rc == 2, out


def test_real_lusignan_targets_have_no_false_G6():
    """The live EcoSIM_Lusignan file must not produce a G6: its targets are window_years-only,
    so before the fix they errored falsely.

    Deliberately asserts ONLY the invariant, not the file's CONTENT. The first version of this
    test also asserted `[G5]` on the strength of that case's `observed: null` placeholders --
    and failed within four minutes, because a concurrent session replaced the placeholder file
    with real observations (mtime 10:42 vs this test's 10:38). A case under active onboarding
    is someone else's moving artifact; binding a test to its current values makes their normal
    progress look like a regression here. G5's own coverage is synthetic, below.
    """
    live = REPO / "use_cases" / "EcoSIM_Lusignan" / "validation" / "targets.yaml"
    if not live.exists():
        pytest.skip("EcoSIM_Lusignan case not present in this checkout")
    rc, out = _run(live)
    assert "[G6]" not in out, f"live Lusignan targets must not trip G6:\n{out}"


def test_missing_observed_still_raises_G5(tmp_path):
    """The RED gate for an unfilled target, pinned synthetically so it does not depend on any
    live case still being mid-onboarding (see the note in the Lusignan test above)."""
    t = _base()
    t["window_years"] = [1, 5]
    t.pop("observed", None)
    p = _write(tmp_path, t)
    rc, out = _run(p)
    assert rc == 2 and "[G5]" in out, f"a target with no scalar `observed` must ERROR:\n{out}"


def test_real_biocon_fs_no_longer_false_G6():
    """EcoSIM_BioCON's `Fs` carries `window_years` only, so it was a FALSE G6 error pre-fix."""
    live = REPO / "use_cases" / "EcoSIM_BioCON" / "validation" / "targets.yaml"
    if not live.exists():
        pytest.skip("EcoSIM_BioCON case not present in this checkout")
    rc, out = _run(live)
    assert "[G6] Fs" not in out, f"Fs is window_years-only and must not trip G6:\n{out}"


def test_biocon_SOC_is_prescribed_initialization_and_never_a_target():
    """SOC is an INPUT, not a target -- the strongest assertion in this file.

    The four SOC_* depth stocks are the observations the run's INITIAL soil-carbon profile was
    built from (use_cases/EcoSIM_BioCON/memory/logs/20260718a_SOC_Prescribed_Initialization_And_-
    Extraction.md: "The initial SOC was built from the site observations ... Scoring it rewards
    the input and penalizes soil-BGC drift"). A model handed a value reproduces it; scoring that
    measures the prescription.

    This is pinned as a test because prose did not hold it. The PI stated it repeatedly, a
    dedicated log recorded it on 2026-07-18, and the entries still sat under `targets:` on
    2026-08-15 -- by which point they were being reasoned about as parked targets awaiting a
    time reduction, i.e. the fix under consideration was to SCORE them. A test fails; a log
    has to be re-read to be obeyed.
    """
    import yaml
    live = REPO / "use_cases" / "EcoSIM_BioCON" / "validation" / "targets.yaml"
    if not live.exists():
        pytest.skip("EcoSIM_BioCON case not present in this checkout")
    doc = yaml.safe_load(live.read_text())
    soc = {"SOC_0_10cm", "SOC_10_20cm", "SOC_20_40cm", "SOC_40_60cm"}

    leaked = soc & set(doc.get("targets", {}))
    assert not leaked, (
        f"{sorted(leaked)} are back under `targets:`. SOC prescribes the initial soil carbon; "
        f"scoring it rewards the input. It belongs in `prescribed_initialization:`.")
    assert soc <= set(doc.get("prescribed_initialization", {})), (
        f"the SOC observations must be PRESERVED under `prescribed_initialization:`, not "
        f"deleted -- they are the provenance of the initial profile. Found: "
        f"{sorted(doc.get('prescribed_initialization', {}))}")
    assert set(doc["targets"]) == {"Fs", "NPP", "plant_C"}, (
        f"BioCON scores exactly three targets; got {sorted(doc['targets'])}")


def test_G14_flags_a_name_in_both_blocks(tmp_path):
    """The mechanical guard: an entry cannot be both an input and a scored target."""
    import yaml
    p = _write(tmp_path, {**_base(), "window_years": [1, 5]})
    doc = yaml.safe_load(p.read_text())
    doc["prescribed_initialization"] = {n: {"observed": 1.0} for n in doc["targets"]}
    p.write_text(yaml.safe_dump(doc))
    rc, out = _run(p)
    assert rc == 2 and "[G14]" in out, f"a name in both blocks must ERROR:\n{out}"


# ---------------------------------------------------------------------------
# G6 and `track:` — a PARKED target is not a broken target (2026-08-15)
# ---------------------------------------------------------------------------
def test_parked_target_without_a_time_field_WARNS_instead_of_erroring(tmp_path):
    """A target explicitly off the scoring path (`track:` set) is not a defect in a live target,
    so it must not inflate the ERROR count -- but it must still be REPORTED (handoff 20260815a
    item 2: these must not be silenced).

    The warning must NOT presume the target is on its way to being scored. BioCON's SOC_* was
    the motivating case and the presumption was wrong there: SOC is a prescribed input, so the
    "wire a time reduction" repair the earlier wording implied was the wrong direction entirely.
    Hence the assertion on `prescribed_initialization` below -- the warning has to raise the
    question (input, or unfinished target?) rather than answer it."""
    p = _write(tmp_path, {**_base(), "track": "soil_bgc"})
    rc, out = _run(p)
    assert rc != 2, f"a parked target should not be an ERROR:\n{out}"
    assert "[G6]" in out and "track: soil_bgc" in out, f"the signal must survive:\n{out}"
    assert "prescribed_initialization" in out, (
        f"the warning must offer the INPUT reading, not just assume unfinished wiring:\n{out}")


def test_a_LIVE_target_without_a_time_field_still_ERRORS(tmp_path):
    """The narrowing must not become a hole: no `track:` means on the scoring path means error."""
    p = _write(tmp_path, _base())
    rc, out = _run(p)
    assert rc == 2 and "[G6]" in out


def test_real_biocon_targets_validate_clean():
    """End-to-end on the live file: no errors.

    The earlier version of this test asserted the four SOC names still APPEARED in the output,
    to prove `track:` had not silenced them. That assertion is now wrong at the root: SOC is not
    a target, so the validator is correct to say nothing about it, and demanding its name in
    target-validation output was demanding the wrong thing loudly. What replaced it is
    test_biocon_SOC_is_prescribed_initialization_and_never_a_target, which checks the file's
    structure directly instead of inferring it from a message."""
    real = REPO / "use_cases/EcoSIM_BioCON/validation/targets.yaml"
    if not real.is_file():
        pytest.skip("BioCON targets file absent")
    rc, out = _run(real)
    assert rc != 2, f"live BioCON file should have no errors:\n{out}"


# --- G4 and a variable the registry says has no group axis (DVM-DOS-TEM) -----------------------

def _dvmdostem(tmp_path: Path, targets: dict) -> Path:
    p = tmp_path / "targets.yaml"
    p.write_text(yaml.safe_dump({"site": "TestSite", "model": "dvmdostem", "targets": targets}, sort_keys=False))
    return p


def _eq(variable, **extra) -> dict:
    return dict({"variable": variable, "tape": "yearly_eq", "window": [-10, -1], "reduce": "mean",
                 "observed": 1.0}, **extra)


def test_G4_is_not_asked_of_a_variable_the_registry_writes_for_the_whole_site(tmp_path):
    """Fibric soil carbon has no plant-type axis in the model's registry: no `pft` is correct."""
    rc, out = _run(_dvmdostem(tmp_path, {"shlwc": _eq("SHLWC")}), model="dvmdostem")
    assert rc == 0 and "[G4]" not in out, out


def test_G4_still_fires_for_a_per_plant_type_variable_without_a_pft(tmp_path):
    """The check must still be able to fail: vegetation carbon is written by plant type."""
    rc, out = _run(_dvmdostem(tmp_path, {"vegc": _eq("VEGC")}), model="dvmdostem")
    assert rc == 1 and "[G4] vegc" in out, out
    rc, out = _run(_dvmdostem(tmp_path, {"mixed": _eq(["SHLWC", "VEGC"])}), model="dvmdostem")
    assert rc == 1 and "[G4] mixed" in out, out


def test_G4_is_unchanged_for_a_model_whose_registry_is_a_CDL(tmp_path):
    """EcoSIM's registry is a CDL, which does not say: a missing `pft` still warns there."""
    t = _base(window_years=[2010, 2012]); t.pop("pft")
    rc, out = _run(_write(tmp_path, t))
    assert "[G4]" in out, out


# --- sum_pft_peak `pfts` and `subtract` (G16-G19, 2026-11-24) ----------------------------------
# EcoSIM_Kougarok's fine-root target sums slots 1-3 of Root_C_pft minus RootST_C_pft. Both
# variables are active in EcoSIM's registry.

def _fineroot(**extra) -> dict:
    t = {"variable": "Root_C_pft", "subtract": ["RootST_C_pft"], "pfts": [1, 2, 3],
         "reduce": "sum_pft_peak", "start_year": 2006, "window_years": [2010, 2012],
         "observed": 486.6, "units": "gC/m2"}
    t.update(extra)
    return t


def _an_inactive_ecosim_variable() -> str:
    """A variable EcoSIM's registry marks inactive and spec.hist_activate does not turn on, read
    from the registry rather than named, so the test does not break when activation changes."""
    sys.path.insert(0, str(REPO))
    from tools.validate_model_targets import _resolve_registry
    from models import registry
    _, status, _ = _resolve_registry("ecosim")
    active = set(registry.get_model("ecosim").spec.hist_activate or ())
    names = sorted(v for v, s in status.items() if s == "inactive" and v not in active)
    if not names:
        pytest.skip("no inactive, unactivated variable in EcoSIM's registry")
    return names[0]


def test_a_valid_pfts_and_subtract_target_trips_none_of_the_new_checks(tmp_path):
    rc, out = _run(_write(tmp_path, _fineroot(), name="fineroot"))
    assert rc != 2 and not any(f"[G{n}]" in out for n in (16, 17, 18, 19)), out


@pytest.mark.parametrize("sub", [["NoSuchVar_pft"], "NoSuchVar_pft"])
def test_G16_a_subtract_variable_not_in_the_registry(tmp_path, sub):
    rc, out = _run(_write(tmp_path, _fineroot(subtract=sub)))
    assert rc == 2 and "[G16]" in out and "NoSuchVar_pft" in out, out


def test_G17_a_subtract_variable_that_is_never_on_the_tape(tmp_path):
    rc, out = _run(_write(tmp_path, _fineroot(subtract=[_an_inactive_ecosim_variable()])))
    assert rc == 2 and "[G17]" in out, out


@pytest.mark.parametrize("key,value", [("pfts", [1, 2]), ("subtract", ["RootST_C_pft"])])
def test_G18_pfts_or_subtract_on_another_reduce(tmp_path, key, value):
    """Only sum_pft_peak reads them; on `annual` they would be ignored without a word."""
    rc, out = _run(_write(tmp_path, _base(window_years=[2006, 2010], **{key: value})))
    assert rc == 2 and "[G18]" in out and f"`{key}`" in out, out


# --- a field the case's own namelist activates (EcoSIM_Kougarok round 2, 2026-12-01) ------------
# The case scores the shrub stems on STALK_C_pft, inactive in the registry and not in the spec's
# activation list; its base namelist names it in hist_fincl1, which the backend keeps.

def _namelist(tmp_path: Path, fincl1: str, fincl2: str = "''") -> Path:
    p = tmp_path / "run.nml"
    p.write_text("&ecosim\n    hist_fincl1 = 'NPP_pft',\n                  " + fincl1
                 + "  ! a comment 'NotAField_pft'\n    hist_fincl2 = " + fincl2 + "\n    hist_nhtfrq = -24\n/\n")
    return p


def test_G3_accepts_a_field_the_namelist_activates_and_only_with_the_namelist(tmp_path):
    v = _an_inactive_ecosim_variable()
    p = _write(tmp_path, _base(variable=v, window_years=[2006, 2010]))
    nml = _namelist(tmp_path, f"'{v}'")
    rc, out = _run(p, extra=("--namelist", str(nml)))
    assert "[G3]" not in out and rc != 2, out
    rc, out = _run(p)
    assert rc == 2 and "[G3]" in out, out


def test_G3_still_fires_for_a_field_only_on_another_tape_or_in_a_comment(tmp_path):
    v = _an_inactive_ecosim_variable()
    p = _write(tmp_path, _base(variable=v, window_years=[2006, 2010]))
    rc, out = _run(p, extra=("--namelist", str(_namelist(tmp_path, "'LEAF_C_pft'", fincl2=f"'{v}'"))))
    assert rc == 2 and "[G3]" in out and "hist_fincl1" in out, out
    sys.path.insert(0, str(REPO))
    from tools.validate_model_targets import namelist_history_fields
    assert "NotAField_pft" not in namelist_history_fields(_namelist(tmp_path, "'LEAF_C_pft'"))


@pytest.mark.parametrize("bad", [[], [0, 1], [-1], [1, 1], [1.5], ["1"], [True], 2])
def test_G19_pfts_must_be_distinct_positive_integers(tmp_path, bad):
    rc, out = _run(_write(tmp_path, _fineroot(pfts=bad)))
    assert rc == 2 and "[G19]" in out, out


# --- G20 (a windowed `reduce` implemented nowhere) and G4 on sum_pft_peak (2026-11-24) -----------
# EcoSIM_Kougarok's targets used `reduce: peak_annual` with a `window`. No reducer implements it:
# reduce_target() looks a windowed keyword up in {last, mean, max} and raises KeyError, so every
# case would have failed to score, and the validator passed the file because G13 fires only when
# there is NO window.

@pytest.mark.parametrize("how", ["peak_annual", "median"])
def test_G20_a_windowed_reduce_implemented_nowhere(tmp_path, how):
    rc, out = _run(_write(tmp_path, _base(reduce=how, window=[0, 364])))
    assert rc == 2 and "[G20]" in out and how in out, out


@pytest.mark.parametrize("how", ["max", "mean", "last"])
def test_G20_does_not_fire_on_the_windowed_generic_keywords(tmp_path, how):
    rc, out = _run(_write(tmp_path, _base(reduce=how, window=[0, 364])))
    assert "[G20]" not in out, out


def test_G20_does_not_fire_on_an_ecosystem_reduce_with_a_window(tmp_path):
    rc, out = _run(_write(tmp_path, _base(reduce="sum_pft_peak", window=[2010, 2012])))
    assert "[G20]" not in out, out


def test_G4_does_not_ask_a_sum_pft_peak_target_for_a_single_pft(tmp_path):
    t = _base(reduce="sum_pft_peak", pfts=[1, 2], window_years=[2010, 2012]); t.pop("pft")
    rc, out = _run(_write(tmp_path, t))
    assert "[G4]" not in out and rc != 2, out


def test_G4_still_warns_on_a_selecting_reduce_without_a_pft(tmp_path):
    t = _base(reduce="max", window=[0, 364]); t.pop("pft")
    rc, out = _run(_write(tmp_path, t))
    assert "[G4]" in out, out


# --- `pfts` read by the backend itself (DVM-DOS-TEM, 2026-11-27) ------------------------------
# DVM-DOS-TEM's select_group_series sums the plant types a target lists in `pfts` on every reduce,
# and the backend declares the field in TARGET_FIELDS. G18 and G4 must not fire there; they still
# must for EcoSIM, whose `pfts` only the two summing reduces read (test_G18_pfts_or_subtract_...).

def test_G18_and_G4_do_not_fire_for_pfts_a_backend_reads_itself(tmp_path):
    t = {"variable": "VEGC", "tape": "monthly_tr", "pfts": [1, 2], "compartment": "leaf",
         "time": 1386, "observed": 22.59}
    rc, out = _run(_dvmdostem(tmp_path, {"deciduous_leaf": t}), model="dvmdostem")
    assert rc == 0 and "[G18]" not in out and "[G4]" not in out, out


def test_G19_still_checks_the_pfts_of_a_backend_that_reads_them(tmp_path):
    t = {"variable": "VEGC", "tape": "monthly_tr", "pfts": [1, 1], "time": 1386, "observed": 1.0}
    rc, out = _run(_dvmdostem(tmp_path, {"bad": t}), model="dvmdostem")
    assert rc == 2 and "[G19]" in out, out


# --- an `observed` that is not a number (a template placeholder) -------------------------------

@pytest.mark.parametrize("placeholder", ["X.X", "<OBSERVED>", True])
def test_an_observed_placeholder_is_a_G5_error_not_a_traceback(tmp_path, placeholder):
    """A template's `observed: X.X` is what a new case validates first; it must read as an
    unfilled value, with the validator's own exit code, not as a crash."""
    t = _base()
    t["window_years"] = [1, 5]
    t["observed"] = placeholder
    rc, out = _run(_write(tmp_path, t))
    assert rc == 2 and "[G5]" in out and "not a number" in out and "Traceback" not in out, out


@pytest.mark.parametrize("model, template", [("ecosim", "EcoSIM_template"), ("ecosys", "Ecosys_template")])
def test_the_shipped_templates_validate_to_a_verdict(model, template):
    """Both templates carry `observed: X.X`: each must give G5 errors and exit 2, never a traceback."""
    rc, out = _run(REPO / "use_cases" / template / "validation" / "targets.yaml", model=model)
    assert rc == 2 and "[G5]" in out and "Traceback" not in out, out


def _ecosys_daily_series(tmp_path: Path, series_text: str, observed=1.0) -> Path:
    """One ecosys `daily_series` target with its `date,value` series file."""
    series = tmp_path / "wtr3_series.csv"
    series.write_text(series_text)
    doc = {"site": "TestSite", "model": "ecosys",
           "cost_config": {"error_method": "relative_error", "aggregation_method": "rmsre"},
           "targets": {"wtr3": {"variable": "WTR_3", "tape": "soil_daily_water", "cell": [1, 1], "pft": 1,
                                "reduce": "daily_series", "observed": observed,
                                "window": ["2021-01-01", "2021-12-31"],
                                "observed_series_file": str(series)}}}
    p = tmp_path / "targets.yaml"
    p.write_text(yaml.safe_dump(doc, sort_keys=False))
    assert yaml.safe_load(p.read_text())["targets"]["wtr3"], "fixture did not round-trip"
    return p


def test_daily_series_reads_its_dated_series_file_and_passes_G11_and_G12(tmp_path):
    """A `date,value` file is read as the reduce reads it; read as a numeric table it would fail."""
    rc, out = _run(_ecosys_daily_series(tmp_path, "date,value\n2021-01-01,31.5\n2021-01-02,32.0,1\n"), model="ecosys")
    assert "[G11]" not in out and "[G12]" not in out and "[G20]" not in out and "Traceback" not in out, out


def test_G11_a_daily_series_file_with_no_dated_row(tmp_path):
    rc, out = _run(_ecosys_daily_series(tmp_path, "date,value\n01/02/2021,31.5\n"), model="ecosys")
    assert rc == 2 and "[G11] wtr3" in out and "no `date,value` row" in out, out


def test_G12_a_daily_series_target_needs_the_sentinel_observed(tmp_path):
    rc, out = _run(_ecosys_daily_series(tmp_path, "date,value\n2021-01-01,31.5\n", observed=0.3), model="ecosys")
    assert rc == 2 and "[G12] wtr3" in out, out


# --- G4 and an ecosys soil tape (Ecosys_PointReyes round 1, 2026-12-01) ------------------------
# A soil tape is one file per cell, with no plant slot; a plant tape is one file per plant slot.

def _ecosys_mean(tmp_path: Path, variable: str, tape: str) -> Path:
    """One ecosys `mean` target with no plant slot, on the named column and tape."""
    doc = {"site": "TestSite", "model": "ecosys",
           "cost_config": {"error_method": "relative_error", "aggregation_method": "rmsre"},
           "targets": {"t": {"variable": variable, "tape": tape, "cell": [1, 1], "year": 2021,
                             "window": [1, 31], "reduce": "mean", "observed": 1.0}}}
    p = tmp_path / "targets.yaml"
    p.write_text(yaml.safe_dump(doc, sort_keys=False))
    assert yaml.safe_load(p.read_text())["targets"]["t"], "fixture did not round-trip"
    return p


@pytest.mark.parametrize("variable, tape", [("WTR_TBL", "soil_daily_water"), ("CO2_FLUX", "soil_daily_carbon"),
                                            ("TMAX_SOIL_3", "soil_daily_heat")])
def test_G4_is_not_asked_of_an_ecosys_soil_column(tmp_path, variable, tape):
    rc, out = _run(_ecosys_mean(tmp_path, variable, tape), model="ecosys")
    assert "[G4]" not in out and "Traceback" not in out, out


def test_G4_still_asks_a_plant_slot_of_an_ecosys_plant_column(tmp_path):
    rc, out = _run(_ecosys_mean(tmp_path, "SHOOT_C", "plant_daily_carbon"), model="ecosys")
    assert "[G4] t" in out, out


def test_an_ecosys_header_on_soil_and_plant_tapes_counts_as_per_slot():
    """LITTER_C is written on both kinds of tape, so its name alone cannot say; G4 keeps asking."""
    sys.path.insert(0, str(REPO))
    from models.ecosys.output_parser import EcosysOutputParser
    cols = EcosysOutputParser().parse()
    assert cols["LITTER_C"].is_pft_specific is True
    assert cols["WTR_TBL"].is_pft_specific is False and cols["SHOOT_C"].is_pft_specific is True
