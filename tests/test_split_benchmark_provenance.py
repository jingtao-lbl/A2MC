# visibility: public
"""tools/split_benchmark_provenance.py: which trailing parenthesis is an origin, what is left for a hand
edit, that nothing but `why` and `added_from` changes, and that a failed or repeated run loses nothing.
"""
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
import split_benchmark_provenance as S  # noqa: E402

BANK = """# a comment at the top that must survive
version: 3
categories: [routing]
strict: []
items:
- id: A1
  category: routing
  split: dev
  scenario: A long situation that the bank
    wraps over two lines.
  skills: [one-skill]
  expect:
  - a point
  forbid: []
  must_not: []
  source:
  - tools/x.py
  why: the status printed is the filter's (Some_Case self-review 20261120z, finding F19)
  added_from: 20261211k
# a comment between items
- id: A2
  category: routing
  split: heldout
  scenario: Second.
  skills: []
  expect: [a point]
  forbid: []
  must_not: []
  source: []
  why: a run that went to NaN still exits 0 (the scheduler's state is not the verdict)
  added_from: 20261104zv
- id: A3
  category: routing
  split: dev
  scenario: Third.
  skills: []
  expect: [a point]
  forbid: []
  must_not: []
  source: []
  why: a state the old binary wrote is not the new one's; the reflection 20261104ze incident
- id: A4
  category: routing
  split: dev
  scenario: Fourth.
  skills: []
  expect: [a point]
  forbid: []
  must_not: []
  source: []
  why: 'a trap with a colon: the line needs quotes, and wraps
    over two lines in the bank (dev log 20261210q)'
  added_from: 20261211k
"""


def run(tmp_path, text=BANK, extra=()):
    bank, prov, out = tmp_path / "items.yaml", tmp_path / "private" / "provenance.yaml", tmp_path / "out.yaml"
    bank.write_text(text)
    code = S.main(["--bank", str(bank), "--provenance", str(prov), "--out", str(out)] + list(extra))
    return code, bank, prov, out


def test_an_origin_parenthesis_is_moved_and_one_that_is_part_of_the_trap_stays(tmp_path):
    code, _bank, prov, out = run(tmp_path)
    assert code == 0
    items = {i["id"]: i for i in yaml.safe_load(out.read_text())["items"]}
    p = yaml.safe_load(prov.read_text())["items"]
    assert items["A1"]["why"] == "the status printed is the filter's"
    assert p["A1"]["origin"] == "Some_Case self-review 20261120z, finding F19"
    assert items["A2"]["why"].endswith("(the scheduler's state is not the verdict)") and "origin" not in p["A2"]
    assert items["A4"]["why"] == "a trap with a colon: the line needs quotes, and wraps over two lines in the bank"
    assert p["A4"]["origin"] == "dev log 20261210q"


def test_a_record_named_mid_line_is_listed_and_not_reworded(tmp_path, capsys):
    code, _bank, prov, out = run(tmp_path)
    items = {i["id"]: i for i in yaml.safe_load(out.read_text())["items"]}
    assert items["A3"]["why"] == "a state the old binary wrote is not the new one's; the reflection 20261104ze incident"
    assert "hand edit: A3" in capsys.readouterr().out
    assert "origin" not in yaml.safe_load(prov.read_text())["items"]["A3"]


def test_added_from_leaves_the_bank_and_every_original_line_is_kept_in_the_provenance(tmp_path):
    _code, bank, prov, out = run(tmp_path)
    before = {i["id"]: i for i in yaml.safe_load(BANK)["items"]}
    p = yaml.safe_load(prov.read_text())
    assert "added_from" not in out.read_text()
    assert p["bank"] == str(bank)
    for iid, it in before.items():
        assert p["items"][iid]["why_as_written"] == it["why"]
        assert p["items"][iid].get("added_from") == it.get("added_from")


def test_nothing_else_changes_and_comments_survive(tmp_path):
    _code, _bank, _prov, out = run(tmp_path)
    text = out.read_text()
    assert "# a comment at the top that must survive" in text and "# a comment between items" in text
    assert "  scenario: A long situation that the bank\n    wraps over two lines." in text
    strip = lambda d: [{k: v for k, v in i.items() if k not in ("why", "added_from")} for i in d["items"]]
    assert strip(yaml.safe_load(text)) == strip(yaml.safe_load(BANK))


def test_the_bank_is_untouched_when_writing_to_another_path(tmp_path):
    _code, bank, _prov, _out = run(tmp_path)
    assert bank.read_text() == BANK


def test_a_second_run_does_not_replace_the_original_line_or_a_persons_addition(tmp_path):
    _code, _bank, prov, out = run(tmp_path)
    p = yaml.safe_load(prov.read_text())
    p["items"]["A1"]["caught_by"] = "by-gate"
    prov.write_text(yaml.safe_dump(p, sort_keys=False))
    again = tmp_path / "again.yaml"
    assert S.main(["--bank", str(out), "--provenance", str(prov), "--out", str(again)]) == 0
    p2 = yaml.safe_load(prov.read_text())["items"]
    assert p2["A1"]["why_as_written"].endswith("finding F19)") and p2["A1"]["caught_by"] == "by-gate"
    assert p2["A1"]["added_from"] == "20261211k"
    assert again.read_text() == out.read_text(), "a split bank splits to itself"


def test_a_further_origin_word_and_a_further_residue_word(tmp_path, capsys):
    text = BANK.replace("(the scheduler's state is not the verdict)", "(one case's curated discovery)")
    _code, _bank, prov, out = run(tmp_path, text, ["--origin-word", "curated"])
    assert yaml.safe_load(prov.read_text())["items"]["A2"]["origin"] == "one case's curated discovery"
    code, _bank, _prov, out = run(tmp_path, BANK, ["--residue-word", "filter's"])
    listed = capsys.readouterr().out
    assert "hand edit: A1 :: the status printed is the filter's" in listed
    assert "finding F19)" not in out.read_text(), "a listed line still loses its trailing origin"


def test_a_dry_run_writes_nothing(tmp_path):
    code, _bank, prov, out = run(tmp_path, extra=["--dry-run"])
    assert code == 0 and not prov.exists() and not out.exists()


def test_exactly_one_of_out_and_in_place_is_required(tmp_path):
    bank = tmp_path / "items.yaml"
    bank.write_text(BANK)
    assert S.main(["--bank", str(bank), "--provenance", str(tmp_path / "p.yaml")]) == 2
    assert S.main(["--bank", str(bank), "--provenance", str(tmp_path / "p.yaml"), "--in-place", "--out", "x"]) == 2
    assert bank.read_text() == BANK


def test_in_place_is_refused_on_a_bank_that_differs_from_its_commit(tmp_path):
    git = lambda *a: subprocess.run(["git", "-C", str(tmp_path)] + list(a), stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, check=True)
    git("init", "-q")
    bank = tmp_path / "items.yaml"
    bank.write_text(BANK)
    git("add", "items.yaml")
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "bank")
    args = ["--bank", str(bank), "--provenance", str(tmp_path / "p.yaml"), "--in-place"]
    bank.write_text(BANK + "# an uncommitted edit\n")
    assert S.main(args) == 2 and "an uncommitted edit" in bank.read_text()
    bank.write_text(BANK)
    assert S.main(args) == 0 and "added_from" not in bank.read_text()


def test_a_bank_the_rewrite_would_damage_is_refused_and_nothing_is_written(tmp_path, monkeypatch):
    """If the text edit ever changed another field, the comparison refuses the whole run."""
    monkeypatch.setattr(S, "_scalar", lambda text: "x\n  skills: [changed]")
    code, bank, prov, out = run(tmp_path)
    assert code == 2 and not out.exists() and not prov.exists() and bank.read_text() == BANK


@pytest.mark.parametrize("why,trap,origin", [
    ("plain trap", "plain trap", None),
    ("trap (PI, 2026-12-11)", "trap", "PI, 2026-12-11"),
    ("trap (a PIpeline detail)", "trap (a PIpeline detail)", None),
    ("trap (see 20261104zv)", "trap", "see 20261104zv"),
])
def test_split_why(why, trap, origin):
    assert S.split_why(why) == (trap, origin)
