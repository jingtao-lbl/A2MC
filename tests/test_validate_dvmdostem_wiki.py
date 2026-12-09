"""Tests for the DVM-DOS-TEM wiki validator's own check: parameter labels, output variables, options.

visibility: public

The check reads three lists from a checkout (the labels of `parameters/cmt_*.txt`, the names of
`config/output_spec.csv`, the options of `src/ArgHandler.cpp`) and holds the wiki to them. A wiki
that matches must pass; each way it can be wrong must fail: a label left off its file's page, a
label listed that the file does not have, a parameter file with no page, an output variable no
page names, an output listed that the table lacks, an option the program does not declare.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_validate_dvmdostem_wiki.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO))

import validate_dvmdostem_wiki as v  # noqa: E402

PARAMS = ("// CMT01 // A //\n//P0 P1 P2 P3 P4 P5 P6 P7 P8 P9 // names\n"
          "1 1 1 1 1 1 1 1 1 1 // cmax: note\n0.5 // kdcrawc:\n"
          "// CMT02 // B //\n//P0 P1 P2 P3 P4 P5 P6 P7 P8 P9 // names\n"
          "2 2 2 2 2 2 2 2 2 2 // cmax: note\n0.6 // kdcrawc_other:\n")
PAGE = ("# cmt_calparbgc.txt\n\n| name | values | member |\n|---|---|---|\n"
        "| `cmax` | 10 | `calpar.cmax` |\n| `kdcrawc` | 1 | x |\n| `kdcrawc_other` | 1 | the label in CMT02 |\n")
OUTPUTS = ("# Outputs\n\n| variable | units |\n|---|---|\n| `GPP` | g |\n| `ALD` | m |\n\n"
           "Run with `--force-cmt 20` and `--log-level warn`.\n")


@pytest.fixture()
def src(tmp_path):
    (tmp_path / "parameters").mkdir()
    (tmp_path / "parameters" / "cmt_calparbgc.txt").write_text(PARAMS)
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "output_spec.csv").write_text("Name,Description,Units\nGPP,x,g\nALD,x,m\n")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "ArgHandler.cpp").write_text(
        'desc.add_options()\n  ("force-cmt", value<int>(&force_cmt), "x")\n  ("log-level,l", value(&l), "y")\n  ("help,h", "z");\n')
    return tmp_path


def check(src, pages):
    res, report = v.check_names(SimpleNamespace(files=pages), src, None)
    return res, "\n".join(report)


def test_the_three_lists_are_read_from_the_checkout(src):
    assert v.parameter_labels(src) == {"cmt_calparbgc": {"cmax", "kdcrawc", "kdcrawc_other"}}
    assert v.output_names(src) == {"GPP", "ALD"}
    assert v.declared_options(src) == {"--force-cmt", "--log-level", "--help"}


def test_an_option_of_a_shipped_python_tool_is_declared(src):
    (src / "pyddt" / "util").mkdir(parents=True)
    (src / "pyddt" / "util" / "outspec.py").write_text("p.add_argument('--enable-cal-vars', action='store_true')\np.add_argument('-s', '--summary')\n")
    assert {"--enable-cal-vars", "--summary"} <= v.declared_options(src)
    res, _ = check(src, {"02/cmt_calparbgc.md": PAGE, "09/outputs.md": OUTPUTS + "The tool's `--enable-cal-vars` switches them on.\n"})
    assert res["pass"], res["detail"]


def test_a_wiki_that_matches_the_checkout_passes(src):
    res, _ = check(src, {"02/cmt_calparbgc.md": PAGE, "09/outputs.md": OUTPUTS})
    assert res["pass"], res["detail"]


def test_a_label_left_off_its_page_fails_and_a_label_of_another_block_counts(src):
    res, rep = check(src, {"02/cmt_calparbgc.md": PAGE.replace("| `kdcrawc_other` | 1 | the label in CMT02 |\n", ""),
                           "09/outputs.md": OUTPUTS})
    assert not res["pass"] and "parameter `kdcrawc_other` of cmt_calparbgc.txt is not named" in rep


def test_a_label_the_file_does_not_have_fails(src):
    res, rep = check(src, {"02/cmt_calparbgc.md": PAGE + "| `nmax` | 10 | invented |\n", "09/outputs.md": OUTPUTS})
    assert not res["pass"] and "`nmax` is listed and is not a label" in rep


def test_a_parameter_file_with_no_page_fails(src):
    res, rep = check(src, {"02/other_page.md": PAGE, "09/outputs.md": OUTPUTS})
    assert not res["pass"] and "1 parameter file(s) without a page" in res["detail"] and "cmt_calparbgc" in rep


def test_an_output_no_page_names_and_one_the_table_lacks_fail(src):
    res, _ = check(src, {"02/cmt_calparbgc.md": PAGE, "09/outputs.md": OUTPUTS.replace("| `ALD` | m |\n", "")})
    assert not res["pass"] and "1 output(s) unnamed" in res["detail"]
    res, rep = check(src, {"02/cmt_calparbgc.md": PAGE, "09/outputs.md": OUTPUTS.replace("| `ALD` | m |", "| `ALD` | m |\n| `NOSUCH` | m |")})
    assert not res["pass"] and "`NOSUCH` is listed as an output" in rep


def test_a_capitalised_name_outside_an_output_table_is_not_judged(src):
    extra = "\n| constant | value |\n|---|---|\n| `NUM_PFT` | 10 |\n"
    res, _ = check(src, {"02/cmt_calparbgc.md": PAGE, "09/outputs.md": OUTPUTS + extra})
    assert res["pass"], res["detail"]


def test_an_option_the_program_does_not_declare_fails_unless_said_absent(src):
    res, rep = check(src, {"02/cmt_calparbgc.md": PAGE, "09/outputs.md": OUTPUTS + "Use `--no-such-option` too.\n"})
    assert not res["pass"] and "`--no-such-option` is not an option" in rep
    res, _ = check(src, {"02/cmt_calparbgc.md": PAGE, "09/outputs.md": OUTPUTS + "There is no `--no-such-option`.\n"})
    assert res["pass"], res["detail"]
