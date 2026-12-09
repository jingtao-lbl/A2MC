"""End-to-end smoke test for the ATS adapter (onboard-model step 13).

visibility: public

Drives the offline chain against the shipped oakharbor deck fixtures, without an ATS binary
(submission is dry-run; extraction uses a synthesized observation file as a stand-in for a
completed case). This is the ATS analogue of tests/test_ecosim_e2e.py:

    adapter/spec/backend load
      -> parse the XML deck (parameter surface)
      -> parse the deck's observations block (output/target surface)
      -> load provisional bounds (models/ats/reference_bounds/, Phase-0 parse_param_list)
      -> build parameter sets at the bound corners
      -> write_parameter_file  (set values BY ADDRESS in the XML; round-trip verified)
      -> create_case + submit_ensemble (dry-run)
      -> extract_history_variables (from a synthesized observation file in ATS's own format)

Two ATS-specific properties are asserted because they are the things most likely to regress:
  * a deck is BOTH the parameter file and the output declaration (no separate CDL, no NetCDF tape);
  * a parameter's identity is its full ParameterList ADDRESS -- generic `.../value` leaves recur,
    so writing by leaf name would hit the wrong knob.

Run:  a2mc_env/bin/python -m pytest tests/test_ats_e2e.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import csv
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
DECK = REPO / "models/ats/tests/fixtures/oakharbor_transect.xml"
BOUNDS = REPO / "models/ats/reference_bounds/ats_oakharbor_param_list.csv"

pytestmark = pytest.mark.skipif(
    not (DECK.exists() and BOUNDS.exists()),
    reason="ATS deck fixture or provisional bounds not present",
)


def _backend():
    from models.ats.backend import ATSBackend
    return ATSBackend()


def test_adapter_and_parsing():
    """Adapter loads, and the SAME deck yields both surfaces."""
    be = _backend()
    params = be.parse_parameters(DECK)
    outs = be.parse_outputs(DECK)
    assert len(params) > 30, f"expected a real parameter surface, got {len(params)}"
    assert len(outs) == 9, f"oakharbor_transect declares 9 observations, got {len(outs)}"
    # ATS has no separate output CDL: the deck IS the output declaration.
    assert be.spec.name == "ats"


def test_calibratable_subset_excludes_non_physical():
    """The non-physical exclusions established from source must hold."""
    from models.ats.parameter_parser import ATSParameterParser
    pp = ATSParameterParser()
    cal = pp.calibration_parameters(DECK)
    allp = pp.parse(DECK)
    assert len(cal) == 25, f"expected 25 calibratable knobs, got {len(cal)}"
    # fluid constants: categorized but NOT calibratable (mass/molar density are coupled)
    assert any(v["category"] == "fluid_property" for v in allp.values())
    assert not any(v["category"] == "fluid_property" for v in cal.values())
    # solver conditioning and additive-evaluator signs stay out
    assert not any("permeability rescaling" in k for k in cal)
    assert not any("transpiration coefficient" in k for k in cal)


def test_bounds_parse_and_respect_source_limits():
    """Provisional bounds load, and never exceed a limit SOURCE enforces."""
    rows = list(csv.DictReader(l for l in BOUNDS.read_text().splitlines()
                               if not l.startswith("#")))
    assert len(rows) == 25, f"bounds must cover every calibratable knob, got {len(rows)}"
    for r in rows:
        lo, hi = float(r["lower_bound"]), float(r["upper_bound"])
        assert lo <= hi, f"{r['name']}: inverted bounds"
        leaf = r["name"].rsplit("/", 1)[-1].lower()
        # readZeroOneLandCoverParameter (LandCover.cc:78-81) rejects >1 at read time;
        # surface relative permeability >1 is unphysical.
        if any(k in leaf for k in ("albedo", "emissivity")) or \
           "surface-relative_permeability" in r["name"]:
            assert 0.0 <= lo and hi <= 1.0, f"{r['name']}: [{lo}, {hi}] escapes [0,1]"


def test_write_parameter_file_by_address(tmp_path):
    """Values are set BY FULL ADDRESS, and an unknown address fails loud.

    The address matters: `permeability/.../value`, `surface-manning_coefficient/value` and
    `surface-relative_permeability/value` all end in the same leaf, so a leaf-keyed write would
    silently hit the wrong knob.
    """
    be = _backend()
    MANNING = "state/evaluators/surface-manning_coefficient/value"
    PERM = "state/evaluators/permeability/function/domain/function/function-constant/value"
    out = tmp_path / "case.xml"

    be.write_parameter_file(DECK, {MANNING: 0.42}, out)
    got = be.parse_parameters(out)
    assert float(got[MANNING]["default"]) == pytest.approx(0.42)
    # the other same-leaf knob must be untouched
    assert float(got[PERM]["default"]) == pytest.approx(1e-13)

    with pytest.raises(Exception):
        be.write_parameter_file(DECK, {"state/evaluators/not_a_real/value": 1.0},
                                tmp_path / "bad.xml")


def test_parameter_sets_at_bound_corners(tmp_path):
    """Build corner cases from the bounds and materialize each as a real deck."""
    rows = list(csv.DictReader(l for l in BOUNDS.read_text().splitlines()
                               if not l.startswith("#")))
    picked = [r for r in rows if r["category"] in ("surface_flow", "permeability")][:3]
    assert picked, "expected some surface_flow/permeability knobs in the bounds"
    be = _backend()
    for i, corner in enumerate(("lower_bound", "upper_bound")):
        mods = {r["name"]: float(r[corner]) for r in picked}
        out = tmp_path / f"corner_{i}.xml"
        be.write_parameter_file(DECK, mods, out)
        got = be.parse_parameters(out)
        for name, val in mods.items():
            assert float(got[name]["default"]) == pytest.approx(val), \
                f"corner {corner}: {name} did not round-trip"


def _write_observation_file(path, labels, rows, delimiter=","):
    """Write an observation file the way ATS does (amanzi UnstructuredObservations InitFile_ and
    Write_): '#' comment lines opening with the signature line, one row of double-quoted
    labels joined by the delimiter, then data rows joined by the same delimiter."""
    head = [f"# Observation File: {path.name} column names:",
            "# " + "-" * 77, f"# Observation Name: {labels[0]}"]
    for label in labels[1:]:
        head += ["# " + "-" * 77, f"# Observation Name: {label}", "# Region: computational domain"]
    head.append("# " + "=" * 77)
    head.append(delimiter.join(f'"{label}"' for label in labels))
    body = [delimiter.join(f"{v:.12e}" for v in row) for row in rows]
    path.write_text("\n".join(head + body) + "\n")


def _deck_observation_labels():
    """The column labels ATS writes for the fixture deck: its observation sublist NAMES."""
    import xml.etree.ElementTree as ET
    root = ET.parse(DECK).getroot()
    obs = root.find("./ParameterList[@name='observations']")
    oq = obs.find(".//ParameterList[@name='observed quantities']")
    return [pl.get("name") for pl in oq.findall("./ParameterList")]


def test_extract_from_synthesized_observation(tmp_path):
    """Extraction reads the deck-declared observation file, written in ATS's own format.

    ATS writes NO NetCDF tape -- targets come from the observation file the deck names, so a
    synthesized one stands in for a completed case (the EcoSIM test uses its reference tape).
    """
    be = _backend()
    outs = be.parse_outputs(DECK)
    fname = next(iter(outs.values()))["output_filename"]
    assert len(outs) == 9
    labels = ["time [d]"] + _deck_observation_labels()
    assert len(labels) == 10
    rows = [[float(t)] + [t * 0.5 + j for j in range(9)] for t in range(5)]
    _write_observation_file(tmp_path / fname, labels, rows)

    wanted = [label.split(" [")[0] for label in labels[1:]]
    got = be.extract_history_variables(tmp_path, wanted)
    assert set(wanted) <= set(got), f"missing from extraction: {set(wanted) - set(got)}"
    assert list(got["time"]) == [0.0, 1.0, 2.0, 3.0, 4.0]
    assert list(got[wanted[2]]) == [t * 0.5 + 2 for t in range(5)]


def test_extract_ignores_suffix_and_reads_each_files_delimiter(tmp_path):
    """The deck names the file and picks its delimiter, so extraction keys on neither.

    The first ATS case's deck writes `.csv` files, most of them SPACE-delimited, with labels
    that contain spaces; a `.dat` beside them can be a geochemistry database, not an
    observation. Under the earlier `*.dat` glob this case directory extracted nothing.
    """
    _write_observation_file(tmp_path / "water_balance.csv",
                            ["time [d]", "net runoff [mol d^-1]"], [[0.0, 1.5], [1.0, 2.5]])
    _write_observation_file(tmp_path / "surface_outlet_flux.csv",
                            ["time [d]", "surface flux"], [[0.0, 7.0], [1.0, 8.0]], delimiter=" ")
    (tmp_path / "hanford.dat").write_text("'H+' 9.0 1.0 1.0079\n'HCO3-' 4.0 -1.0 61.0171\n")

    got = _backend().extract_history_variables(tmp_path, ["net runoff", "surface flux"])
    assert list(got["net runoff"]) == [1.5, 2.5]
    assert list(got["surface flux"]) == [7.0, 8.0]
    assert list(got["time"]) == [0.0, 1.0]


def test_extract_stops_at_a_torn_last_row(tmp_path):
    """A run killed mid-write leaves a partial last row; the rows before it still read."""
    f = tmp_path / "obs.out"
    _write_observation_file(f, ["time [d]", "q"], [[0.0, 1.0], [1.0, 2.0]])
    f.write_text(f.read_text() + "2.000000000000e+00,")  # cut off before its second field
    got = _backend().extract_history_variables(tmp_path, ["q"])
    assert list(got["q"]) == [1.0, 2.0]


def test_no_netcdf_tape_assumption():
    """Guard the ATS-shaped assumption: no NetCDF history tape anywhere in the contract.

    This test used to assert `output_cdl` ends with `.xml`, on the reading that the deck IS
    the output declaration. That codified the belief the outputs repair overturned (a deck
    gives one deck's ~9 REQUESTED observations, not the model's ~243 available fields), so
    the assertion is now on the property that actually still holds: ATS dumps no NetCDF, and
    the `.cdl` it points at is a SYNTHESIZED text registry built by
    `scripts/extract_ats_outputs.py`, never a tape header. See dev log 20260801m.
    """
    be = _backend()
    ds_mod = __import__("models.ats.datasets", fromlist=["ATS_DATASETS"])
    ds = next(iter(ds_mod.ATS_DATASETS.values()))
    assert not str(ds.output_cdl).endswith(".nc"), "ATS writes no NetCDF history tape"
    assert str(ds.output_cdl).endswith(".cdl")
    # ...and it is synthesized, which the header says in as many words.
    head = (REPO / ds.output_cdl).read_text()[:2000]
    assert "Keys::readKey" in head, "registry header should name its source-scrape provenance"
    assert be.spec.name == "ats"
