"""`tools/generate_tool_index.py`: every script, its one-liner, and who names it.

visibility: public

Enumerated through `git ls-files`, subfolders and `.sh` included; a name matches only as a whole
file name; the output is never part of the corpus; the index is the same under the system Python
3.6 and a2mc_env; and `--like` finds the scripts that share telling words with a name.

Run:  ~/a2mc_env/bin/python -m pytest tests/test_generate_tool_index.py -q -p no:cacheprovider --basetemp=tmp/pytest_tool_index
"""
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "tools" / "generate_tool_index.py"
sys.path.insert(0, str(REPO / "tools"))
import generate_tool_index as gti  # noqa: E402


def _write(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


@pytest.fixture
def tree(tmp_path):
    _write(tmp_path, "tools/alpha.py", '"""Alpha does one thing."""\nimport argparse\n')
    _write(tmp_path, "tools/reports/beta.py", '#!/usr/bin/env python3\n# c\n"""Beta, a library.\n\nMore."""\n')
    _write(tmp_path, "tools/gamma.sh", "#!/bin/bash\n# ======\n# gamma.sh -- stage the thing\nset -e\n")
    _write(tmp_path, "scripts/delta.py", '"""Delta is newer syntax."""\nif (x := 1):\n    pass\n' + "print(f'{x=}')\nmatch x:\n    case 1: pass\n")
    _write(tmp_path, "tools/omega.py", '"""Omega is named only inside a longer name."""\n')
    _write(tmp_path, ".claude/skills/some-skill/SKILL.md", "Run `tools/alpha.py`, then beta.py. See extract_omega.py.\n")
    _write(tmp_path, "docs/a2mc_reference/ref.md", "Uses gamma.sh.\n")
    _write(tmp_path, "tools/deep/nested/doc.md", "names delta.py but is not agent-facing\n")
    subprocess.run(["git", "init", "-q"], cwd=str(tmp_path), check=True)
    subprocess.run(["git", "add", "-A"], cwd=str(tmp_path), check=True)
    _write(tmp_path, "tools/untracked.py", '"""Not in git."""\n')
    return tmp_path


def _rows(root, out_rel=gti.DEFAULT_OUT):
    return {r["rel"]: r for r in gti.collect(root, out_rel)}


def test_scripts_come_from_git_including_subfolders_and_shell(tree):
    rows = _rows(tree)
    assert set(rows) == {"tools/alpha.py", "tools/reports/beta.py", "tools/gamma.sh",
                         "scripts/delta.py", "tools/omega.py"}


def test_summaries_and_kinds(tree):
    rows = _rows(tree)
    assert rows["tools/alpha.py"]["summary"] == "Alpha does one thing" and rows["tools/alpha.py"]["cli"]
    assert rows["tools/reports/beta.py"]["summary"] == "Beta, a library" and not rows["tools/reports/beta.py"]["cli"]
    assert rows["tools/gamma.sh"]["summary"] == "gamma.sh -- stage the thing"


def test_a_docstring_is_read_even_when_the_syntax_is_too_new_to_parse(tree):
    assert gti.summary_of(tree / "scripts/delta.py") == "Delta is newer syntax"


def test_namers_match_whole_file_names_in_agent_facing_docs_only(tree):
    rows = _rows(tree)
    assert rows["tools/alpha.py"]["namers"] == ["skill:some-skill"]
    assert rows["tools/reports/beta.py"]["namers"] == ["skill:some-skill"]
    assert rows["tools/gamma.sh"]["namers"] == ["docs/a2mc_reference/ref.md"]
    assert rows["tools/omega.py"]["namers"] == [], "extract_omega.py is not omega.py"
    assert rows["scripts/delta.py"]["namers"] == [], "a doc under tools/ is not agent-facing"


def test_the_output_is_never_part_of_the_corpus(tree):
    out_rel = "docs/a2mc_reference/tools_index.md"
    (tree / out_rel).write_text(gti.render(gti.collect(tree, out_rel)))
    subprocess.run(["git", "add", out_rel], cwd=str(tree), check=True)
    assert _rows(tree, out_rel)["tools/omega.py"]["namers"] == []


def test_the_orphans_section_lists_exactly_the_unnamed(tree):
    text = gti.render(gti.collect(tree))
    orphan_block = text.split("## Orphans")[1].split("## All scripts")[0]
    assert "`scripts/delta.py`" in orphan_block and "`tools/omega.py`" in orphan_block
    assert "`tools/alpha.py`" not in orphan_block
    assert "**5 scripts**" in text and "**2 orphans**" in text


def test_like_finds_scripts_by_shared_words_and_ignores_common_ones():
    pairs = [("tools/plot_ensemble_cases.py", "Ensemble case visualization"),
             ("tools/check_figure_captions.py", "A phase figure has its own caption in git"),
             ("tools/config.py", "Configuration management")]
    assert [r for r, _s in gti.alike("plot_ensemble_spread.py", pairs)] == ["tools/plot_ensemble_cases.py"]
    assert [r for r, _s in gti.alike("caption_every_figure.sh", pairs)] == ["tools/check_figure_captions.py"]
    assert gti.alike("check_run_file.py", pairs) == [], "check, run and file are common words"
    text = "| script | | summary | named by |\n| `tools/a_b.py` | CLI | Does a \\| b | **ORPHAN** |\n"
    assert gti.index_pairs(text) == [("tools/a_b.py", "Does a | b")]


# --- the real tree ----------------------------------------------------------------------------

def test_the_real_tree_is_indexed_and_mostly_named():
    """Anti-silent-pass: if the corpus stopped loading, every script would be an orphan."""
    rows = gti.collect()
    orphans = [r for r in rows if not r["namers"]]
    assert len(rows) > 100, len(rows)
    assert len(orphans) < len(rows) // 3, "%d of %d orphaned; is the corpus loading?" % (len(orphans), len(rows))
    assert any(r["rel"].startswith("tools/reports/") for r in rows)
    assert any(r["rel"].endswith(".sh") for r in rows)


def test_check_reports_a_stale_index(tmp_path):
    out_rel = "tmp/test_tool_index_%s.md" % tmp_path.name
    try:
        run = lambda *a: subprocess.run([sys.executable, str(TOOL), "--out", out_rel] + list(a),
                                        cwd=str(REPO), stdout=subprocess.PIPE, universal_newlines=True)
        assert run().returncode == 0
        assert run("--check").returncode == 0
        (REPO / out_rel).write_text("stale\n")
        r = run("--check")
        assert r.returncode == 1 and "STALE" in r.stdout
    finally:
        (REPO / out_rel).unlink()


@pytest.mark.skipif(not Path("/usr/bin/python3").exists(), reason="no system Python here")
def test_the_index_is_the_same_under_the_system_python():
    out_rel = "tmp/test_tool_index_py36.md"
    try:
        r = subprocess.run(["/usr/bin/python3", str(TOOL), "--out", out_rel], cwd=str(REPO),
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        assert r.returncode == 0, r.stdout
        assert (REPO / out_rel).read_text() == gti.render(gti.collect(REPO, out_rel))
    finally:
        if (REPO / out_rel).exists():
            (REPO / out_rel).unlink()
