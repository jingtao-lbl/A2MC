#!/usr/bin/env python3
"""Carry the DVM-DOS-TEM codebase wiki to another DVM-DOS-TEM commit, in a new directory, re-pinning every citation.

visibility: public

The DVM-DOS-TEM member of the per-model re-pinners (`scripts/repin_ecosim_wiki.py`,
`scripts/repin_pflotran_wiki.py`, `scripts/repin_ats_wiki.py`). Use it when the knowledge base is
to describe a DIFFERENT base binary: it writes a new wiki directory and leaves the old one as it
is. For a small fix on top of the profile's own commit, patch the wiki in place with
`tools/kb_patch.py` instead.

How a citation is moved, what is left for a hand review and what is not re-pinned are described in
the shared part, `scripts/repin_model_wiki.py`. After a re-pin: read what the report lists under
`review`, then validate the new wiki with `tools/validate_wiki_vs_source.py --model dvmdostem` and
`tools/validate_dvmdostem_wiki.py`.

usage: repin_dvmdostem_wiki.py --repo GIT_CLONE --from OLD --to NEW --wiki-in DIR --wiki-out DIR
                              [--report REPORT.json] [--today YYYY-MM-DD]

Author: Jing Tao with Claude
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.repin_model_wiki import main as _main  # noqa: E402


def main(argv=None) -> int:
    return _main("dvmdostem", "DVM-DOS-TEM", argv)


if __name__ == "__main__":
    sys.exit(main())
