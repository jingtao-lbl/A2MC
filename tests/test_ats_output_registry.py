"""Tests for the ATS output registry (`scripts/extract_ats_outputs.py` + its CDL).

visibility: public

These run against the COMMITTED registry and the committed fixture decks, so they need
neither the ATS source checkout nor a binary. `merge()` is exercised on synthetic inputs.

What they are guarding, in order of how quietly each would have failed:

  1. the `active`/`inactive` status VOCABULARY, because G3 keys on the literal string
     "inactive" — an equally-readable "available" left G3 silently dead, which is the
     exact bug class the whole outputs repair exists to close;
  2. provenance of a source key instantiated on several domains, because mis-tagging it
     `deck-evaluator` loses NO records and so passes any count check;
  3. presence of the deck-authored fields, which is the acceptance test for the repair
     — a source-only scrape restores 174 outputs at the anchor `88356cde` and still fails this.
"""
import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
CDL = REPO / "docs/ats-knowledge-base/ats_output_info_88356cde.cdl"
DECK = REPO / "models/ats/tests/fixtures/oakharbor_transect.xml"

_spec = importlib.util.spec_from_file_location("_ex", REPO / "scripts/extract_ats_outputs.py")
ex = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ex)

from models.ats.output_parser import ATSOutputParser  # noqa: E402
from models.ats.spec import ATS_SPEC  # noqa: E402


@pytest.fixture(scope="module")
def records():
    assert CDL.exists(), f"registry CDL missing: {CDL}. Regenerate with scripts/extract_ats_outputs.py"
    return ATSOutputParser().parse(CDL)


# =============================================================================
# 1. The status vocabulary — the G3 contract
# =============================================================================

def test_status_vocabulary_is_exactly_active_or_inactive(records):
    """G3 (`tools/validate_model_targets.py`) tests `status == "inactive"` literally. Any
    other word for the same concept — "available", "unrequested" — leaves G3 permanently
    quiet while looking correct, which is how ATS got here in the first place."""
    seen = {r["status"] for r in records.values()}
    assert seen <= {"active", "inactive"}, f"unexpected status value(s): {seen - {'active', 'inactive'}}"
    assert "inactive" in seen and "active" in seen


def test_g3_would_fire_on_an_inactive_target_and_not_on_an_activated_one(records):
    """The end-to-end property G3 depends on, asserted without invoking the CLI: a field
    the deck does not request is `inactive` AND absent from spec.hist_activate; a field it
    does request is `active` AND present."""
    unrequested = "surface-water_table_depth"
    requested = "surface-water_flux"
    assert records[unrequested]["status"] == "inactive"
    assert unrequested not in ATS_SPEC.hist_activate
    assert records[requested]["status"] == "active"
    assert requested in ATS_SPEC.hist_activate


def test_hist_activate_matches_the_reference_decks_requested_surface():
    """spec.hist_activate is derived, not hand-maintained. If the deck's observations block
    is edited and this is not regenerated, G3 starts lying in whichever direction the drift
    went."""
    requested = {r["name"] for r in ATSOutputParser().parse(DECK).values()}
    assert set(ATS_SPEC.hist_activate) == requested


# =============================================================================
# 2. Provenance of multi-domain source keys
# =============================================================================

def test_a_source_key_instantiated_on_several_domains_stays_source_default(records):
    """`water_content` is declared ONCE in source and instantiated by the decks as
    `water_content`, `snow-water_content` and `surface-water_content`. All three are the
    model's, not a case study's. An earlier merge re-keyed the bare record onto the first
    prefixed name, so the 2nd and 3rd domains silently became `deck-evaluator` — no record
    lost, so no count check could catch it."""
    for name in ("water_content", "snow-water_content", "surface-water_content"):
        assert records[name]["provenance"] == "source-default", (
            f"{name} should be source-default; a domain instantiation is not deck-authored")


def test_instantiation_links_are_bidirectional(records):
    assert "snow-water_content" in records["water_content"]["instantiated_as"]
    assert records["snow-water_content"]["instantiates"] == "water_content"


def test_deck_evaluator_is_reserved_for_names_absent_from_source(records):
    """Every deck-evaluator record's BARE name must be absent from the source tier —
    otherwise it is a domain instantiation that has been mis-tagged."""
    source_bare = {n for n, r in records.items()
                   if r["provenance"] == "source-default" and not r.get("instantiates")}
    mis = [n for n, r in records.items()
           if r["provenance"] == "deck-evaluator" and ex.strip_domain(n) in source_bare]
    assert not mis, f"deck-evaluator records whose bare form IS a source key: {mis}"


# =============================================================================
# 3. The acceptance test for the whole repair
# =============================================================================

@pytest.mark.parametrize("field", [
    "surface-runoff_generation",
    "surface-baseflow",
    "surface-column_total_flux_divergence",
    "surface-total_evapotranspiration",
])
def test_the_deck_authored_hydrology_fields_are_in_the_registry(records, field):
    """These appear in ZERO source files. A source-only scrape yields 174 fields and still
    misses all four — which is why the registry is source UNION deck (dev log 20260801m)."""
    assert field in records
    assert records[field]["provenance"] == "deck-evaluator"


@pytest.mark.parametrize("field", ["surface-water_table_depth", "surface-ponded_depth",
                                   "saturation_liquid"])
def test_the_source_declared_hydrology_fields_are_in_the_registry(records, field):
    assert records[field]["provenance"] == "source-default"


def test_registry_is_much_larger_than_one_decks_observations(records):
    """The headline of the repair: the target menu was one deck's 9 requested observations.
    A regression back toward that number means a tier was dropped."""
    assert len(records) > 150, f"registry has only {len(records)} fields — did a tier drop out?"


# =============================================================================
# merge() semantics, on synthetic inputs
# =============================================================================

def _src(*names):
    return {n: {"name": n, "provenance": "source-default", "status": "inactive",
                "decks": set(), "domain_hint": "", "deck_key_params": [],
                "first_seen_in": "x.cc"} for n in names}


def test_merge_marks_requested_fields_active():
    out = ex.merge(_src("ponded_depth"),
                   {"d.xml": {"evaluators": ["surface-ponded_depth"], "pk_primaries": [],
                              "requested": ["surface-ponded_depth"]}})
    assert out["surface-ponded_depth"]["status"] == "active"
    # the bare model-tier entry is NOT itself requested
    assert out["ponded_depth"]["status"] == "inactive"


def test_merge_tags_a_deck_minted_name_as_deck_evaluator():
    out = ex.merge(_src("ponded_depth"),
                   {"d.xml": {"evaluators": ["surface-runoff_generation"], "pk_primaries": [],
                              "requested": []}})
    assert out["surface-runoff_generation"]["provenance"] == "deck-evaluator"


def test_merge_records_pk_primary_as_a_fact_not_a_provenance():
    """`pressure` is BOTH source-declared and a PK primary. Encoding pk-primary as a
    provenance tier made the fact vanish behind the tier for exactly those fields."""
    out = ex.merge(_src("pressure"),
                   {"d.xml": {"evaluators": [], "pk_primaries": ["pressure"], "requested": []}})
    assert out["pressure"]["provenance"] == "source-default"
    assert out["pressure"]["pk_primary"] is True


def test_merge_does_not_mutate_the_caller_across_decks():
    """Two decks instantiating the same bare key must both be recorded; an early version
    popped the bare entry on the first one."""
    src = _src("temperature")
    out = ex.merge(src, {
        "a.xml": {"evaluators": ["surface-temperature"], "pk_primaries": [], "requested": []},
        "b.xml": {"evaluators": ["snow-temperature"], "pk_primaries": [], "requested": []},
    })
    for n in ("temperature", "surface-temperature", "snow-temperature"):
        assert n in out and out[n]["provenance"] == "source-default"


def test_a_key_set_through_a_conditional_default_is_scraped(tmp_path):
    """`v = <cond> ? akey : "literal"; v = Keys::readKey(plist_, domain, "...", v);` is how the
    land-cover evaluators name their outputs (interception_fraction_evaluator.cc:53-62). The
    literal is the field key; a scan that needs a literal 4th argument misses it."""
    src = tmp_path / "ats" / "src"
    src.mkdir(parents=True)
    (src / "ev.cc").write_text(
        'void f() {\n'
        '  throughfall_rain_key_ =\n'
        '    (Keys::in(akey, "rain") && Keys::in(akey, "throughfall")) ? akey : "throughfall_drainage_rain";\n'
        '  throughfall_rain_key_ =\n'
        '    Keys::readKey(plist_, domain, "throughfall and drainage rain", throughfall_rain_key_);\n'
        '  other_ = Keys::readKey(plist_, domain, "no default here", some_var_);\n'
        '}\n')
    fields, stats = ex.scan_source(tmp_path / "ats")
    assert "throughfall_drainage_rain" in fields
    assert fields["throughfall_drainage_rain"]["deck_key_params"] == ["throughfall and drainage rain"]
    assert stats["conditional"] == 1
    # a variable default with no conditional literal behind it invents nothing
    assert len(fields) == 1


def test_the_throughfall_keys_are_in_the_anchor_registry(records):
    for k in ("throughfall_drainage_rain", "throughfall_drainage_snow", "interception", "fracwet"):
        assert k in records, k
