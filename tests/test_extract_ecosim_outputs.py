"""`scripts/extract_ecosim_outputs.py` must read each history registration to its BALANCED paren.

visibility: public

The source-derived output CDL is what a calibration checks a tape field's `:status` against before
reducing it (`calibration-discipline` item 3c). A registration whose long_name contains a `)` was
cut there by a non-greedy regex, so a `default='inactive'` after it was never seen: 66 of 649
EcoSIM fields at cb243228 were labelled active wrongly and 114 lost their long_name. Each test below
is a shape that broke it (`feedback_a_check_that_cannot_fail`), plus a positive control.
Account: `memory/dev_logs_adapterkit/20261020f_The_Output_Registry_Cut_Calls_At_The_First_Paren.md`.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_sp = importlib.util.spec_from_file_location("eeo_under_test", ROOT / "scripts" / "extract_ecosim_outputs.py")
EEO = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(EEO)

SRC = """
  data1d_ptr => this%h1D_A_ptc(beg_ptc:end_ptc)
  call hist_addfld1d(fname='PLAIN_pft',units='gC/m2',avgflag='A',&
    long_name='a plain field',ptr_patch=data1d_ptr)

  call hist_addfld1d(fname='PAREN_pft',units='gC/m2/hr',avgflag='A',&
    long_name='CO2-limited fixation minus actual (>0 light-limitation)',ptr_patch=data1d_ptr,&
    default='inactive')

  call hist_addfld1d(fname='COMMENT_col',units='m',avgflag='A', &   ! a comment with a ) in it
    long_name='after a comment',ptr_col=data1d_ptr, default='inactive')

  call hist_addfld1d(fname='WORD_col',units='m',avgflag='I',&
    long_name='an inactive-sounding name that is active',ptr_col=data1d_ptr)
"""


def _parse(tmp_path):
    (tmp_path / "f90src").mkdir()
    (tmp_path / "f90src" / "HistRegister.F90").write_text(SRC)
    return {v["name"]: v for v in EEO.extract_from_source(tmp_path)["variables"]}


def test_a_plain_registration_is_read_whole(tmp_path):
    """The positive control: nothing unusual, active, with its long_name."""
    v = _parse(tmp_path)["PLAIN_pft"]
    assert (v["status"], v["long_name"], v["avgflag"]) == ("active", "a plain field", "A")


def test_a_paren_inside_the_long_name_does_not_end_the_call(tmp_path):
    """The measured break: default='inactive' after a long_name holding ')'."""
    v = _parse(tmp_path)["PAREN_pft"]
    assert v["status"] == "inactive"
    assert v["long_name"] == "CO2-limited fixation minus actual (>0 light-limitation)"


def test_a_paren_inside_a_comment_does_not_end_the_call(tmp_path):
    v = _parse(tmp_path)["COMMENT_col"]
    assert (v["status"], v["long_name"]) == ("inactive", "after a comment")


def test_the_word_inactive_in_a_long_name_is_not_the_flag(tmp_path):
    assert _parse(tmp_path)["WORD_col"]["status"] == "active"
