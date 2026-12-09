"""Tests for the per-model wiki validators: the shared checks and the PFLOTRAN and EcoSIM name checks.

visibility: public

Covers `tools/validate_model_wiki.py` (the pin check, pages measured from git, names a page says
are absent), `tools/validate_pflotran_wiki.py` (deck cards) and `tools/validate_ecosim_wiki.py`
(namelist members and field names). Each rule has a case that must FAIL: a page with no pin, a pin
naming no commit, a pin naming another commit, a page with no verified line, a card the source
does not read, a namelist member no statement declares, a field name the source does not hold.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_validate_model_wiki.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parent.parent
for _p in (REPO, REPO / "tools"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import validate_ecosim_wiki as ve  # noqa: E402
import validate_model_wiki as vm  # noqa: E402
import validate_pflotran_wiki as vp  # noqa: E402

SPEC = SimpleNamespace(source_extensions=(".F90", ".f90"))
GOOD = "**Source pin:** X commit `abcdef12`\n**Last verified:** 2026-01-01\n\n# Page\n"


def _wiki(tmp_path, pages):
    root = tmp_path / "x-codebase-wiki-abcdef12"
    for rel, text in pages.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    return root


def _source(tmp_path, files):
    root = tmp_path / "src"
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    return root


def _corpus(pages):
    return SimpleNamespace(files=dict(pages))


# ---------------------------------------------------------------------------------------- S2 pins

def test_pin_commit_reads_a_backticked_and_a_bare_hash():
    assert vm.pin_commit("**Source pin:** ATS commit `88356cde` (`tag`)") == (True, "88356cde")
    assert vm.pin_commit("**Source pin:** PFLOTRAN commit 157a26f7") == (True, "157a26f7")
    assert vm.pin_commit("**Source pin:** the current master") == (True, None)
    assert vm.pin_commit("no pin here") == (False, None)


def test_pins_pass_on_a_complete_wiki(tmp_path):
    res, _ = vm.check_pins(_wiki(tmp_path, {"a.md": GOOD, "sub/b.md": GOOD}), "abcdef12")
    assert res["pass"], res


def test_each_pin_defect_fails(tmp_path):
    pages = {
        "ok.md": GOOD,
        "nopin.md": "**Last verified:** 2026-01-01\n",
        "nohash.md": "**Source pin:** X commit, the current one\n**Last verified:** 2026-01-01\n",
        "wrong.md": "**Source pin:** X commit `99999999`\n**Last verified:** 2026-01-01\n",
        "noverified.md": "**Source pin:** X commit `abcdef12`\n",
    }
    res, report = vm.check_pins(_wiki(tmp_path, pages), "abcdef12")
    text = "\n".join(report)
    assert not res["pass"] and res["detail"] == "4 issues"
    for page in ("nopin.md", "nohash.md", "wrong.md", "noverified.md"):
        assert f"`{page}" in text
    assert "`ok.md" not in text


def test_a_pin_without_backticks_naming_another_commit_fails(tmp_path):
    """The form the PFLOTRAN wiki uses; a check reading only backticked hashes passes it unread."""
    root = _wiki(tmp_path, {"a.md": "**Source pin:** X commit 99999999\n**Last verified:** d\n"})
    res, _ = vm.check_pins(root, "abcdef12")
    assert not res["pass"]


def test_a_page_may_pin_any_of_several_accepted_commits(tmp_path):
    pages = {"a.md": GOOD, "gen.md": "**Source pin:** X commit `12345678`\n**Last verified:** d\n"}
    root = _wiki(tmp_path, pages)
    assert not vm.check_pins(root, "abcdef12")[0]["pass"]
    assert vm.check_pins(root, "abcdef12,12345678")[0]["pass"]


def test_the_shared_preamble_page_needs_no_pin(tmp_path):
    root = _wiki(tmp_path, {"a.md": GOOD, "UNIVERSAL_CONTEXT.md": "# preamble\n"})
    assert vm.check_pins(root, "abcdef12")[0]["pass"]


def test_declares_absent():
    assert vm.declares_absent("`PITZER` and `DAVIES` are NOT FOUND at this commit")
    assert vm.declares_absent("**There is no `DOUBLE_LAYER` input-deck keyword**")
    assert vm.declares_absent("`CEC_OLD` does not exist here")
    assert not vm.declares_absent("| `RATE_CONSTANT` | `:892` | the rate |")


# ---------------------------------------------------------------------- S3, PFLOTRAN deck cards

PFLO_SRC = {"src/reaction.F90": """
      select case(trim(word))
        case('RATE_CONSTANT')
          call InputReadDouble(input,option,rate)
        case('MOLE','MOLE_RATE')
      end select
      x = UNINITIALIZED_DOUBLE
"""}


def test_deck_cards_pass_when_every_name_is_in_the_source(tmp_path):
    corpus = _corpus({"a.md": "Cards `RATE_CONSTANT` and `MOLE_RATE`; default `UNINITIALIZED_DOUBLE`."})
    res, report = vp.check_deck_cards(corpus, _source(tmp_path, PFLO_SRC), SPEC)
    assert res["pass"], report
    assert "string literal (a deck card or keyword): 2" in "\n".join(report)
    assert "identifier only: 1" in "\n".join(report)


def test_a_card_the_source_does_not_read_fails(tmp_path):
    corpus = _corpus({"a.md": "Set `RATE_CONSTANTS` in the deck."})
    res, report = vp.check_deck_cards(corpus, _source(tmp_path, PFLO_SRC), SPEC)
    assert not res["pass"]
    assert "`RATE_CONSTANTS`" in "\n".join(report)


def test_a_name_the_page_says_is_absent_is_not_a_failure(tmp_path):
    corpus = _corpus({"a.md": "`RATE_CONSTANTS` is NOT FOUND at this commit; use `RATE_CONSTANT`."})
    res, report = vp.check_deck_cards(corpus, _source(tmp_path, PFLO_SRC), SPEC)
    assert res["pass"], report
    assert "says the name is absent, and absent: 1" in "\n".join(report)


def test_a_name_used_elsewhere_fails_even_if_one_line_says_it_is_absent(tmp_path):
    corpus = _corpus({"a.md": "`BOGUS_CARD` is NOT FOUND.\n\nSet `BOGUS_CARD` to 1.\n"})
    res, _ = vp.check_deck_cards(corpus, _source(tmp_path, PFLO_SRC), SPEC)
    assert not res["pass"]


def test_a_prefix_fragment_is_not_a_card(tmp_path):
    corpus = _corpus({"a.md": "`LIQUID_`/`GAS_` variants of `RATE_CONSTANT`."})
    res, report = vp.check_deck_cards(corpus, _source(tmp_path, PFLO_SRC), SPEC)
    assert res["pass"], report


# ------------------------------------------------------------- S3, EcoSIM namelist and field names

ECO_SRC = {"drivers/EcoSIMAPI.F90": """
  namelist /ecosim/case_name, prefix, &
    plant_model, salt_model   ! switches
  namelist /bbgcforc/do_year
""", "f90src/Hist.F90": """
  data1d_ptr => this%h1D_ECO_ET_col(beg_col:end_col)
  call hist_addfld1d(fname='ECO_ET_col',units='mm H2O/m2')
"""}

MEMBER_TABLE = """## Members

| member | default | what it does |
|---|---|---|
| `plant_model` | `.true.` | plants |
| `{second}` | `.false.` | salt |

| variable | meaning |
|---|---|
| `not_a_member` | a table that is not a member table |
"""


def test_namelist_members_reads_continuation_lines_and_every_group():
    got = ve.namelist_members(ECO_SRC["drivers/EcoSIMAPI.F90"])
    assert {"case_name", "prefix", "plant_model", "salt_model", "do_year"} <= got
    assert "switches" not in got            # a trailing comment is not a member


def test_member_rows_reads_only_member_tables():
    assert ve.member_rows(MEMBER_TABLE.format(second="salt_model")) == ["plant_model", "salt_model"]


def test_names_pass_when_members_and_fields_are_in_the_source(tmp_path):
    page = MEMBER_TABLE.format(second="salt_model") + "\nScores `ECO_ET_col` from `h1D_ECO_ET_col`.\n"
    res, report = ve.check_names(_corpus({"a.md": page}), _source(tmp_path, ECO_SRC), SPEC)
    assert res["pass"], report
    assert "history fields (`fname=`): 1" in "\n".join(report)


def test_a_member_no_namelist_declares_fails(tmp_path):
    page = MEMBER_TABLE.format(second="salt_modle")
    res, report = ve.check_names(_corpus({"a.md": page}), _source(tmp_path, ECO_SRC), SPEC)
    assert not res["pass"]
    assert "`salt_modle`" in "\n".join(report) and res["detail"].startswith("1 members")


def test_a_field_name_the_source_does_not_hold_fails(tmp_path):
    res, report = ve.check_names(_corpus({"a.md": "Scores `ECO_EVAP_col`."}),
                                 _source(tmp_path, ECO_SRC), SPEC)
    assert not res["pass"]
    assert "`ECO_EVAP_col`" in "\n".join(report)


# ------------------------------------------------- refinements found on the live wikis, 2026-11-18

def test_a_generated_page_needs_the_pin_but_no_verified_line(tmp_path):
    gen = "**Generated by:** `tools/x.py`\n**Source pin:** X commit `abcdef12`\n\n# Table\n"
    root = _wiki(tmp_path, {"a.md": GOOD, "gen.md": gen})
    assert vm.check_pins(root, "abcdef12")[0]["pass"]
    root2 = _wiki(tmp_path / "two", {"gen.md": "**Generated by:** `tools/x.py`\n\n# No pin\n"})
    assert not vm.check_pins(root2, "abcdef12")[0]["pass"]          # the pin is still required


def test_absent_markers_cover_removed_gone_and_renamed():
    for line in ("removed `RootAxialResist_pft`; added `Other_pft`",
                 "The component `RootAxialResist_pft` of the old commit is gone",
                 "`StrToolsMod.F90` renamed `StringToolsMod.F90`",
                 "the 2 are the renames `a/StrToolsMod.F90` -> `StringToolsMod.F90`"):
        assert vm.declares_absent(line), line


class _Source:
    """The part of the generic source index S1 reads."""
    def __init__(self, routines, paths):
        self.declared_routines = {r.lower() for r in routines}
        self.rel_paths = list(paths)

    def has_basename(self, base):
        return any(str(p).rsplit("/", 1)[-1] == base for p in self.rel_paths)


def _boundary(page_text):
    spec = vm.load_spec("ecosim")
    pats = vm.build_patterns(spec)
    source = _Source(["GrowRoots"], ["f90src/Plant_bgc/RootMod.F90", "f90src/APIs/PlantRootTransferMod.F90",
                                     "f90src/Utils/StringToolsMod.F90"])
    return vm.check_boundary(_corpus({"a.md": page_text}), source, spec, pats)


def test_a_module_named_for_its_source_file_is_in_the_source():
    res, report = _boundary("It is called from `RootMod` (`f90src/Plant_bgc/RootMod.F90:20`).")
    assert res["pass"], report


def test_a_file_pattern_after_a_star_is_matched_from_the_star():
    res, report = _boundary("6 new `Plant*TransferMod.F90` modules hold the copy code.")
    assert res["pass"], report
    res, _ = _boundary("6 new `Plant*NoSuchMod.F90` modules hold the copy code.")
    assert not res["pass"]


def test_a_file_said_to_be_renamed_away_is_not_unresolved_but_one_in_use_is():
    res, report = _boundary("`StrToolsMod.F90` renamed `StringToolsMod.F90` (module renamed too)")
    assert res["pass"] and "`StrToolsMod.F90`" in "\n".join(report)
    res, _ = _boundary("String helpers live in `StrToolsMod.F90`.")
    assert not res["pass"]


def test_a_card_matched_by_a_prefix_the_source_compares_passes(tmp_path):
    src = {"src/input_aux.F90": "      StringStartsWith(input%buf(i:),'END_')) then\n"
                                "        case('RATE_CONSTANT')\n"}
    corpus = _corpus({"a.md": "A block ends with `END_SUBSURFACE`, or any `END_ANYTHING`. Set `RATE_CONSTANT`."})
    res, report = vp.check_deck_cards(corpus, _source(tmp_path, src), SPEC)
    assert res["pass"], report
    assert "Matched by a prefix the source compares" in "\n".join(report)
    res, _ = vp.check_deck_cards(_corpus({"a.md": "Close it with `FINISH_BLOCK`."}),
                                 _source(tmp_path / "b", src), SPEC)
    assert not res["pass"]


def test_an_ecosim_name_said_to_be_gone_is_not_a_failure_but_one_in_use_is(tmp_path):
    src = _source(tmp_path, ECO_SRC)
    res, report = ve.check_names(_corpus({"a.md": "removed `RootAxialResist_pft`; scores `ECO_ET_col`."}),
                                 src, SPEC)
    assert res["pass"], report
    assert "says the name is gone, and gone: 1" in "\n".join(report)
    res, _ = ve.check_names(_corpus({"a.md": "The kernel reads `RootAxialResist_pft`."}), src, SPEC)
    assert not res["pass"]

