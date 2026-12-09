#!/usr/bin/env python
"""Check that every parameter a case TESTS is covered by the PFLOTRAN knowledge base: deck, graph, seed, citations and wiki.

visibility: public
Author: Jing Tao with Claude

The PFLOTRAN counterpart of tools/check_ecosim_tested_params_in_kb.py and
tools/check_ats_tested_params_in_kb.py, with the same options and exit codes. A case samples
parameters; diagnosis then asks the knowledge base how each one reaches the scored outputs. A
parameter with no graph node is skipped by retrieval and one with no route to an output answers
with nothing, and neither says so.

WHAT IT CHECKS for every name in the given parameter list(s), against the live PFLOTRAN profile
(rag/milestones.json). A list row's `name` is the card name the seed and the graph key by:
  S1  the knowledge base's example deck sets it: its graph node carries a deck address
  G1  it is a Parameter node of the profile's graph
  G2  it has a `controls` edge to a Mechanism
  G3  an Output is reachable from it within three directed hops, never through a Category node;
      with --targets, a scored output
  K1  it has a curated-seed entry that carries a `[src: file:line]` citation
  K2  every citation in the curated seed resolves at the profile's commit
      (tools/check_pflotran_seed_citations.py --profile)
  W1  a tracked page of the profile's wiki names it
Exit 0 clean, 1 on any failure, 2 when it could not run (no list, no profile, or K2 could not
read the source or the case files at the profile's commit).
--only S1,G1,... restricts the checks (the commit hook leaves K2 to the setup check).

Run:
  python tools/check_pflotran_tested_params_in_kb.py \\
      --param-list use_cases/PFLOTRAN_<Case>/parameters/<list>.csv [--targets <targets.yaml>]
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from tools.check_list_params_in_kb import model_main  # noqa: E402


def citation_args(profile, model_path):
    return ["--profile", profile] + (["--model-path", model_path] if model_path else [])


def main(argv=None) -> int:
    return model_main("pflotran", "PFLOTRAN", "tools/check_pflotran_seed_citations.py",
                      citation_args, argv)


if __name__ == "__main__":
    sys.exit(main())
