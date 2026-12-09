"""Tests for tools/fill_param_list_columns.py: the default and baseline columns of a parameter list.

visibility: public

A fake backend stands in for a model: it reads a row's value from a dict keyed by file, so the
routing, the comparison and the rewrite are tested without any model installed.
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

from tools.fill_param_list_columns import fill  # noqa: E402


class FakeBackend:
    def __init__(self, tables):
        self.tables = tables          # {file name: {canonical id: value}}

    def read_list_value(self, param_file, canonical_id, surface="primary"):
        table = self.tables[Path(param_file).name]
        if canonical_id not in table:
            raise KeyError(f"'{canonical_id}' is not in {Path(param_file).name}")
        return table[canonical_id]

    def secondary_param_names(self):
        return set()


def _files(tmp_path):
    checkout, base = tmp_path / "checkout.txt", tmp_path / "base.txt"
    checkout.write_text("model defaults\n")
    base.write_text("site base\n")
    return checkout, base


def _backend():
    return FakeBackend({"checkout.txt": {"VCMX_1": 50.0, "SLA_1": 0.02, "Q10": 2.0},
                        "base.txt": {"VCMX_1": 62.5, "SLA_1": 0.02, "Q10": 2.0}})


LIST_WITH_BOTH = """# a comment that must survive
name,pft,default,baseline,lower_bound,upper_bound,bound_source
VCMX,1,,62.5,31.25,93.75,measured: site leaf gas exchange
# a comment among the rows
SLA,1,,0.02,0.01,0.03,provisional: baseline +/-50%
Q10,,,2,1,3,provisional: baseline +/-50%
"""

LIST_DEFAULT_ONLY = """name,pft,default,lower_bound,upper_bound,bound_source
VCMX,1,62.5,31.25,93.75,measured: site leaf gas exchange
SLA,1,0.02,0.01,0.03,provisional
Q10,,2,1,3,provisional
"""


def test_report_counts_the_empty_default_and_agreeing_baseline(tmp_path):
    checkout, base = _files(tmp_path)
    lst = tmp_path / "list.csv"
    lst.write_text(LIST_WITH_BOTH)
    report, code = fill(lst, _backend(), {"primary": checkout}, {"primary": base})
    assert code == 0
    assert "default: 0 of 3 rows filled" in report[0]
    assert "baseline: 3 of 3 rows filled; 3 of them agree with the base files" in report[1]
    assert lst.read_text() == LIST_WITH_BOTH            # report mode writes nothing


def test_write_fills_default_from_the_checkout_and_keeps_comments(tmp_path):
    checkout, base = _files(tmp_path)
    lst = tmp_path / "list.csv"
    lst.write_text(LIST_WITH_BOTH)
    _, code = fill(lst, _backend(), {"primary": checkout}, {"primary": base}, write=True)
    assert code == 0
    text = lst.read_text()
    assert "# a comment that must survive\n" in text and "# a comment among the rows\n" in text
    assert "VCMX,1,50,62.5,31.25,93.75,measured: site leaf gas exchange" in text
    assert "Q10,,2,2,1,3" in text


def test_a_default_only_list_gains_a_baseline_and_its_default_becomes_the_checkouts(tmp_path):
    checkout, base = _files(tmp_path)
    lst = tmp_path / "list.csv"
    lst.write_text(LIST_DEFAULT_ONLY)
    report, code = fill(lst, _backend(), {"primary": checkout}, {"primary": base})
    assert code == 1                                     # its default holds the base value, not the checkout's
    assert any("VCMX_1: the list's default is 62.5 and the file holds 50" in r for r in report)
    _, code = fill(lst, _backend(), {"primary": checkout}, {"primary": base}, write=True)
    assert code == 0
    lines = lst.read_text().splitlines()
    assert lines[0] == "name,pft,default,baseline,lower_bound,upper_bound,bound_source"
    assert lines[1] == "VCMX,1,50,62.5,31.25,93.75,measured: site leaf gas exchange"


def test_keep_baseline_writes_default_only(tmp_path):
    checkout, base = _files(tmp_path)
    lst = tmp_path / "list.csv"
    lst.write_text(LIST_WITH_BOTH.replace("VCMX,1,,62.5", "VCMX,1,,60"))
    _, code = fill(lst, _backend(), {"primary": checkout}, {"primary": base}, keep_baseline=True, write=True)
    assert code == 0
    assert "VCMX,1,50,60,31.25" in lst.read_text()


def test_a_row_missing_from_the_checkout_fails_and_nothing_is_written(tmp_path):
    checkout, base = _files(tmp_path)
    lst = tmp_path / "list.csv"
    lst.write_text(LIST_WITH_BOTH)
    backend = _backend()
    del backend.tables["checkout.txt"]["SLA_1"]
    report, code = fill(lst, backend, {"primary": checkout}, {"primary": base}, write=True)
    assert code == 2
    assert any(r.startswith("ERROR SLA_1") for r in report)
    assert lst.read_text() == LIST_WITH_BOTH


def test_windows_line_endings_are_kept(tmp_path):
    checkout, base = _files(tmp_path)
    lst = tmp_path / "list.csv"
    lst.write_bytes(LIST_WITH_BOTH.replace("name,pft", "name,pft", 1).encode()
                    .replace(b"bound_source\n", b"bound_source\r\n").replace(b"exchange\n", b"exchange\r\n"))
    _, code = fill(lst, _backend(), {"primary": checkout}, {"primary": base}, write=True)
    assert code == 0
    raw = lst.read_bytes()
    assert b"bound_source\r\n" in raw and b"site leaf gas exchange\r\n" in raw
    assert b"# a comment that must survive\n" in raw and b"survive\r\n" not in raw


def test_a_multiplier_row_is_left_alone(tmp_path):
    checkout, base = _files(tmp_path)
    lst = tmp_path / "list.csv"
    lst.write_text("name,pft,mode,default,baseline,lower_bound,upper_bound,bound_source\n"
                   "VCMX,1,absolute,,62.5,31.25,93.75,measured\n"
                   "ROOTK,1,multiplier,,1,0.5,1.5,provisional\n")
    report, code = fill(lst, _backend(), {"primary": checkout}, {"primary": base}, write=True)
    assert code == 0
    assert "multiplier rows left alone: 1" in report
    assert "ROOTK,1,multiplier,,1,0.5,1.5,provisional" in lst.read_text()
