#!/usr/bin/env python
"""Check that every parameter a case TESTS is covered by the ATS knowledge base: deck, graph, seed, citations and wiki.

visibility: public
Author: Jing Tao with Claude

The ATS counterpart of tools/check_ecosim_tested_params_in_kb.py and
tools/check_pflotran_tested_params_in_kb.py, with the same options and exit codes. A case samples
parameters; diagnosis then asks the knowledge base how each one reaches the scored outputs. A
parameter with no graph node is skipped by retrieval and one with no route to an output answers
with nothing, and neither says so.

WHAT IT CHECKS for every name in the given parameter list(s), against the live ATS profile
(rag/milestones.json). An ATS list row names a deck ADDRESS; it is checked as the parameter that
address is an instance of (models/ats/parameter_parser.parameter_name), which is what the seed
and the graph key by, so several addresses of one parameter are one check:
  S1  the knowledge base's example deck sets it: its graph node carries a deck address
  G1  it is a Parameter node of the profile's graph
  G2  it has a `controls` edge to a Mechanism
  G3  an Output is reachable from it within three directed hops, never through a Category node;
      with --targets, a scored output
  K1  it has a curated-seed entry that carries a `[src: file:line]` citation
  K2  the curated seed passes its citation checker at the profile's commit
      (tools/check_ats_seed_citations.py --profile)
  W1  a tracked page of the profile's wiki names it
Exit 0 clean, 1 on any failure, 2 when it could not run (no list, no profile, or K2 had no ATS
checkout to read the source from).
--only S1,G1,... restricts the checks (the commit hook leaves K2 to the setup check).

Run:
  python tools/check_ats_tested_params_in_kb.py \\
      --param-list use_cases/ATS_<Case>/parameters/<list>.csv [--targets <targets.yaml>]
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from tools.check_list_params_in_kb import model_main  # noqa: E402


def citation_args(profile, model_path):
    return ["--profile", profile] + (["--source", model_path] if model_path else [])


def main(argv=None) -> int:
    return model_main("ats", "ATS", "tools/check_ats_seed_citations.py", citation_args, argv)


if __name__ == "__main__":
    sys.exit(main())
