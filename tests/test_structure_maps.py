"""The two structure maps name every top-level entry that ships and every model package.

visibility: public

The repository's layout is drawn in two maps: the Project Structure section of the root `CLAUDE.md`
(which ships with its private regions stripped) and section 15 of `docs/a2mc_reference/user_guide.md`.
Both had drifted for months (a case folder that no longer existed, no `models/`, no harness), because
nothing compared them with the repository. The expected entries are DERIVED, not listed: the public
sync leg's include list says what ships at the top level, and `git ls-files models` says which model
packages exist. A folder that does not ship (`Offline/`) must not appear.

What would make these FAIL:
  * a top-level entry added to the public leg, or a model package added under `models/`, that a map
    does not name;
  * `Offline/` in a map, or a development-only entry in the user guide's map;
  * the parse of either source going blind (the counts are asserted).

In a tree a sync has marked as a downstream copy (tools/downstream.py), a test that needs the sync
leg, which no copy carries, skips, and so does the root `CLAUDE.md` map, since a project repository
keeps its own `CLAUDE.md`. Unmarked, both fail as above.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from tools import downstream

REPO = Path(__file__).resolve().parents[1]
LEG = REPO / "scripts" / "sync_adapterkit_to_public.sh"
MAPS = {
    "CLAUDE.md": (REPO / "CLAUDE.md", "## Project Structure"),
    "user_guide.md": (REPO / "docs" / "a2mc_reference" / "user_guide.md", "## 15. Directory structure"),
}


def _map_block(path: Path, heading: str) -> str:
    """The first fenced block after `heading`."""
    if path.name == "CLAUDE.md" and downstream.is_downstream(REPO):
        pytest.skip("in a copy the root CLAUDE.md may be the destination's own document; "
                    "the development repository checks the framework's")
    text = path.read_text()
    m = re.search(re.escape(heading) + r"\n+```\n(.*?)\n```", text, re.S)
    assert m, f"{path.name}: no fenced map under {heading!r}"
    return m.group(1)


def _shipped_top_level() -> set:
    """First path component of every entry on the public leg's include list."""
    absent = downstream.absent_in_copy(REPO, LEG)
    if absent:
        pytest.skip(f"reads the public sync leg, which no copy of the framework carries: {absent[0]}")
    text = LEG.read_text()
    m = re.search(r"^INCLUDE_FILES=\(\n(.*?)^\)", text, re.M | re.S)
    assert m, "INCLUDE_FILES array not found in the public leg"
    entries = re.findall(r'^\s*"([^"]+)"', m.group(1), re.M)
    tops = set()
    for e in entries:
        head, sep, _ = e.partition("/")
        tops.add(head + "/" if sep else head)
    assert len(tops) >= 20, f"only {len(tops)} top-level entries parsed: the parse went blind"
    return tops


def _model_packages() -> set:
    out = subprocess.run(["git", "ls-files", "models"], cwd=REPO, capture_output=True, text=True,
                         check=True).stdout.split()
    pkgs = {p.split("/")[1] for p in out if p.count("/") >= 2}
    assert len(pkgs) >= 5, f"only {len(pkgs)} model packages found"
    return pkgs


def missing_from(block: str, names) -> list:
    """Names that do not appear in the map as an entry (a whole word, a directory with its slash)."""
    out = []
    for n in sorted(names):
        if not re.search(r"(?<![\w.-])" + re.escape(n) + r"(?![\w.-])", block):
            out.append(n)
    return out


@pytest.mark.parametrize("doc", sorted(MAPS))
def test_every_shipped_top_level_entry_is_in_the_map(doc):
    block = _map_block(*MAPS[doc])
    assert missing_from(block, _shipped_top_level()) == [], doc


@pytest.mark.parametrize("doc", sorted(MAPS))
def test_every_model_package_is_in_the_map(doc):
    block = _map_block(*MAPS[doc])
    assert missing_from(block, {p + "/" for p in _model_packages()}) == [], doc


@pytest.mark.parametrize("doc", sorted(MAPS))
def test_a_folder_that_does_not_ship_is_not_in_the_map(doc):
    assert "Offline/" not in _map_block(*MAPS[doc])


def test_the_user_guide_map_carries_nothing_development_only():
    block = _map_block(*MAPS["user_guide.md"])
    for token in ("private", "dev_logs", ".claude_memory", "TODO.md", "never ships"):
        assert token not in block, token


def test_the_check_fails_on_a_map_missing_an_entry():
    """POSITIVE CONTROL: the matcher reports an entry that is absent, and not one that is present."""
    assert missing_from("├── tools/\n├── docs/", {"models/", "tools/"}) == ["models/"]
    assert missing_from("├── LICENSE  VERSION", {"VERSION"}) == []
    assert missing_from("├── TEMPLATE_x/", {"TEMPLATE/"}) == ["TEMPLATE/"]
