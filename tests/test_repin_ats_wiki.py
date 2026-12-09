"""Tests for scripts/repin_ats_wiki.py, which carries the ATS codebase wiki to another ATS commit.

visibility: public

Built on a throwaway git repository with two commits: the second reflows a function (what ATS's
clang-format commit did to 400+ files), edits one line in substance, deletes a file, and adds a
second file with an already-used base name. Each test is a way the re-pinner must FAIL if its
rule is removed: a reflow must re-pin rather than be flagged, a substantive edit must be flagged
rather than silently re-pinned, a citation of a deleted file must say so, an ambiguous bare name
must not be guessed, and an existing output directory must not be overwritten.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_repin_ats_wiki.py -v

Author: Jing Tao with Claude
"""
from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("repin_ats_wiki", REPO / "scripts/repin_ats_wiki.py")
rp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rp)

OLD_A = """#include "a.hh"

int solve(int x, int y) { return x + y; }

double rate() { return 0.5; }
"""
NEW_A = """#include "a.hh"

int solve(int x,
          int y)
{
  return x + y;
}

double rate() { return 0.7; }
"""


def _git(repo, *args):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                   check=True, capture_output=True)


@pytest.fixture
def src(tmp_path):
    r = tmp_path / "ats"
    (r / "src").mkdir(parents=True)
    (r / "src/a.cc").write_text(OLD_A)
    (r / "src/gone.cc").write_text("int g() { return 1; }\n")
    (r / "src/one.hh").write_text("int one();\n")
    _git(r, "init", "-q")
    _git(r, "add", "-A")
    _git(r, "commit", "-q", "-m", "old")
    old = subprocess.run(["git", "-C", str(r), "rev-parse", "HEAD"], capture_output=True,
                         text=True).stdout.strip()
    (r / "src/a.cc").write_text(NEW_A)
    (r / "src/gone.cc").unlink()
    (r / "src/sub").mkdir()
    (r / "src/sub/a.cc").write_text("int other();\n")
    _git(r, "add", "-A")
    _git(r, "commit", "-q", "-m", "new")
    return r, old, "HEAD"


def _repin(src, citation):
    r, old, new = src
    return rp.repin_citation(rp.Tree(r, old), rp.Tree(r, new), *citation.split(":"))


def test_a_reflow_repins_and_is_not_flagged(src):
    lines, status, _ = _repin(src, "src/a.cc:3")
    assert status == "moved"
    assert lines == "3"          # the function still starts on line 3 after the reflow


def test_a_line_shifted_by_the_reflow_lands_on_its_new_line(src):
    lines, status, _ = _repin(src, "src/a.cc:5")
    assert lines == "9"
    assert status == "changed"   # 0.5 became 0.7: the claim must be re-read, not trusted


def test_an_unchanged_line_is_same(src):
    lines, status, _ = _repin(src, "src/a.cc:1")
    assert (lines, status) == ("1", "same")


def test_a_deleted_file_is_gone(src):
    assert _repin(src, "src/gone.cc:1")[1] == "gone"


def test_a_unique_bare_name_resolves_and_an_ambiguous_one_does_not(src):
    assert _repin(src, "one.hh:1")[1] == "same"
    # "a.cc" names src/a.cc only in the OLD tree; the new tree adding src/sub/a.cc must not
    # make an old citation ambiguous, because a citation is resolved in the tree it was written for
    assert _repin(src, "a.cc:1")[1] == "same"


def test_an_ambiguous_bare_name_is_unresolved(src):
    r, old, new = src
    # resolved against the NEW tree as the old one, where a.cc is ambiguous
    tree = rp.Tree(r, new)
    assert tree.resolve("a.cc") is None


def test_the_page_is_rewritten_and_the_pin_moves(src, tmp_path):
    r, old, new = src
    wiki = tmp_path / "wiki"
    wiki.mkdir()
    (wiki / "p.md").write_text("**Source pin:** ATS commit `old`\n**Last verified:** x\n\n"
                               "solve is at (src/a.cc:3) and rate at (src/a.cc:5).\n")
    out = tmp_path / "wiki_new"
    rc = rp.main(["--repo", str(r), "--from", old, "--to", new, "--wiki-in", str(wiki),
                  "--wiki-out", str(out), "--today", "2026-11-05"])
    assert rc == 0
    text = (out / "p.md").read_text()
    assert "(src/a.cc:3)" in text and "(src/a.cc:9)" in text
    assert "**Last verified:** 2026-11-05" in text
    assert "`old`" not in text.split("\n")[0]


def test_an_existing_output_directory_is_refused(src, tmp_path):
    r, old, new = src
    wiki = tmp_path / "wiki"
    wiki.mkdir()
    out = tmp_path / "exists"
    out.mkdir()
    assert rp.main(["--repo", str(r), "--from", old, "--to", new, "--wiki-in", str(wiki),
                    "--wiki-out", str(out)]) == 2


def test_the_report_lists_files_changed_beyond_whitespace(src, tmp_path):
    import json
    r, old, new = src
    wiki = tmp_path / "wiki"
    wiki.mkdir()
    (wiki / "p.md").write_text("(src/a.cc:1) (src/one.hh:1) (src/gone.cc:1)\n")
    rep = tmp_path / "rep.json"
    rp.main(["--repo", str(r), "--from", old, "--to", new, "--wiki-in", str(wiki),
             "--wiki-out", str(tmp_path / "out"), "--report", str(rep)])
    changed = json.loads(rep.read_text())["files_changed_beyond_whitespace"]
    assert set(changed) == {"src/a.cc", "src/gone.cc"}     # one.hh is identical: not listed
    assert changed["src/a.cc"]["pages"] == ["p.md"]
