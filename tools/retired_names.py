#!/usr/bin/env python3
"""Retired A2MC_* configuration names, each with its successor, and the refusal every reader runs.

visibility: public

A retired name is REFUSED, not ignored. A value exported under an old name would otherwise be
dropped without a word, and the code would run on a default or on nothing. So every A2MC entry
point that reads a successor checks this one table first:

  * the adapter backends, through `case_output_dir()` and `exec_mode()` in `models/base.py`,
    which every backend calls before it makes or submits a case;
  * the scripts and tools that read a successor directly.

One table, so a name retired here is refused everywhere at once.

Two names retired before this table existed keep their own handling, each pinned by a test in
`tests/test_ats_create_case.py`: the ATS backend refuses `A2MC_ATS_EXE` only when it is set without
`A2MC_ATS_BINARY`, and `A2MC_SUBMIT_CMD` (now `A2MC_EXEC_MODE`) is not read at all.

    python3 tools/retired_names.py          # exit 1, with the message, if a retired name is set

Author: Jing Tao with Claude
"""
from __future__ import annotations

import os
import sys
from typing import Dict, List, Mapping, Optional, Tuple

#: retired name -> the name that replaced it
RETIRED: Dict[str, str] = {
    "A2MC_SOBOL_N_SAMPLES": "A2MC_N_SAMPLES",
    "A2MC_N_SOBOL_SAMPLES": "A2MC_N_SAMPLES",
    "A2MC_PFLOTRAN_CASE_DIR": "A2MC_BASE_INPUT_DIR",
    # The value was always a commit (a short hash), so the name says so.
    "A2MC_ECOSIM_VERSION": "A2MC_ECOSIM_COMMIT",
    "A2MC_PFLOTRAN_VERSION": "A2MC_PFLOTRAN_COMMIT",
    "A2MC_ATS_VERSION": "A2MC_ATS_COMMIT",
    # An override of the archived PFLOTRAN binary's path that nothing set; the binary variable says it.
    "A2MC_PFLOTRAN_ARCHIVE": "A2MC_PFLOTRAN_BINARY",
}


class RetiredNameError(ValueError):
    """A retired configuration name is set."""


def retired_set(environ: Optional[Mapping[str, str]] = None) -> List[Tuple[str, str]]:
    """(retired name, successor) for every retired name set to a non-empty value."""
    env = os.environ if environ is None else environ
    return [(old, new) for old, new in RETIRED.items() if str(env.get(old) or "").strip()]


def message(found: List[Tuple[str, str]]) -> str:
    """The refusal text: each retired name that is set, and what to set instead."""
    lines = [f"  {old} is retired; set {new} instead, and unset {old}." for old, new in found]
    return "ERROR: a retired A2MC configuration name is set.\n" + "\n".join(lines)


def check_retired(environ: Optional[Mapping[str, str]] = None) -> None:
    """Raise RetiredNameError if a retired name is set. For library code such as the backends."""
    found = retired_set(environ)
    if found:
        raise RetiredNameError(message(found))


def refuse_retired(environ: Optional[Mapping[str, str]] = None) -> None:
    """Exit with the refusal if a retired name is set. For scripts and tools."""
    found = retired_set(environ)
    if found:
        sys.exit(message(found))


if __name__ == "__main__":
    refuse_retired()
