"""tools/check_setup_report.py: a case's model setup report exists, carries every template section, has a row for the round being designed, and its setup is unchanged since its fingerprint.

visibility: public

The failures come first: if a case with no report, a report missing a section, a missing round row, or a
changed fingerprint passes, every pass below is vacuous. The fingerprint step is tested through a stub
interpreter (`A2MC_PYTHON`) that stands for `tools/setup_fingerprint.py --check`, whose own tests cover it.
"""
import os
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import check_setup_report as csr  # noqa: E402

TEMPLATE = ROOT / "templates" / "reports" / "model_setup_report_template.md"


def case(tmp, folder=None, text=None, name="report.md", fingerprint=False):
    c = tmp / "use_cases" / "Model_Case"
    (c / "reports").mkdir(parents=True)
    (c / "config").mkdir()
    (c / "memory").mkdir()
    if folder:
        (c / "reports" / folder).mkdir()
        if text is not None:
            (c / "reports" / folder / name).write_text(text)
        if fingerprint:
            (c / "reports" / folder / "setup_fingerprint.json").write_text("{}")
    return c


def stub(tmp, code):
    p = tmp / ("stub%d.sh" % code)
    p.write_text("#!/bin/bash\necho 'stub says %s'\nexit %d\n" % ("changed: A2MC_X" if code else "unchanged", code))
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return str(p)


def test_no_report_fails(tmp_path):
    ok, rep, msg = csr.check_case(str(case(tmp_path)), str(tmp_path), fingerprint=False)
    assert not ok and rep is None and "no model setup report" in msg


def test_a_report_in_another_folder_fails(tmp_path):
    c = case(tmp_path, "20261201a_R1_Round_Summary", TEMPLATE.read_text())
    assert not csr.check_case(str(c), str(tmp_path), fingerprint=False)[0]


def test_a_caption_or_readme_alone_is_not_a_report(tmp_path):
    c = case(tmp_path, "20261201a_Model_Setup_X", TEMPLATE.read_text(), name="fig1.caption.md")
    (c / "reports" / "20261201a_Model_Setup_X" / "README.md").write_text(TEMPLATE.read_text())
    assert not csr.check_case(str(c), str(tmp_path), fingerprint=False)[0]


def test_a_missing_section_is_named(tmp_path):
    text = TEMPLATE.read_text().replace("## 8. Spin-up and run stages, as done", "## 8. Something else")
    ok, _rep, msg = csr.check_case(str(case(tmp_path, "20261201a_Model_Setup_X", text)), str(tmp_path), fingerprint=False)
    assert not ok and "Spin-up" in msg


def test_a_round_without_its_row_fails(tmp_path):
    c = case(tmp_path, "20261201a_Model_Setup_X", TEMPLATE.read_text())
    (c / "memory" / "workflow_state_offline_r02.json").write_text("{}")
    assert csr.current_round(str(c)) == 2
    ok, _rep, msg = csr.check_case(str(c), str(tmp_path), fingerprint=False)
    assert not ok and "no row for round 2" in msg


def test_a_row_for_the_round_passes(tmp_path):
    text = TEMPLATE.read_text().replace("| not applicable |\n", "| not applicable |\n| R2 | `abc` | the water table | a log | no |\n", 1)
    c = case(tmp_path, "20261201a_Model_Setup_X", text)
    (c / "config" / "x_config_r2.sh").write_text("")
    assert 2 in csr.round_rows(str(c / "reports" / "20261201a_Model_Setup_X" / "report.md"))
    assert csr.check_case(str(c), str(tmp_path), fingerprint=False)[0]


def test_a_missing_fingerprint_fails(tmp_path):
    c = case(tmp_path, "20261201a_Model_Setup_X", TEMPLATE.read_text())
    ok, _rep, msg = csr.check_case(str(c), str(tmp_path))
    assert not ok and "setup_fingerprint.json" in msg


def test_a_changed_fingerprint_fails_and_an_unchanged_one_passes(tmp_path, monkeypatch):
    c = case(tmp_path, "20261201a_Model_Setup_X", TEMPLATE.read_text(), fingerprint=True)
    monkeypatch.setenv("A2MC_PYTHON", stub(tmp_path, 1))
    ok, _rep, msg = csr.check_case(str(c), str(tmp_path))
    assert not ok and "changed: A2MC_X" in msg
    monkeypatch.setenv("A2MC_PYTHON", stub(tmp_path, 0))
    assert csr.check_case(str(c), str(tmp_path))[0]


def test_the_worked_example_passes():
    ok, _rep, msg = csr.check_case(str(ROOT / "use_cases" / "Ecosys_Kougarok"))
    assert ok, msg


def test_cli_exit_codes(tmp_path):
    good = subprocess.run([sys.executable, str(ROOT / "tools" / "check_setup_report.py"), "--case",
                           "use_cases/Ecosys_Kougarok"], cwd=ROOT, stdout=subprocess.PIPE, universal_newlines=True)
    assert good.returncode == 0, good.stdout
    bad = subprocess.run([sys.executable, str(ROOT / "tools" / "check_setup_report.py"), "--case",
                          str(case(tmp_path)), "--no-fingerprint"], cwd=ROOT, stdout=subprocess.PIPE,
                         universal_newlines=True)
    assert bad.returncode == 1 and "MISS" in bad.stdout
