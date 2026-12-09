#!/usr/bin/env python3
"""validate_ats_wiki.py — ATS-specific codebase-wiki validator series.

The generic `validate_wiki_vs_source.py` (V1) checks that every *citation* resolves
(file exists, line in-bounds, routine/module name appears in source). That is necessary
but not sufficient for ATS, for two reasons this tool addresses:

  1. **Out-of-scope boundary.** ATS is built ON Amanzi and documents ATS source ONLY, so
     the wiki legitimately names Amanzi-framework symbols (`UpdateMatrices`, `MatrixMFD.hh`,
     …) that the generic validator can't find in the ATS tree and therefore flags. Left
     unclassified, the ATS wiki is perpetually "Yellow" from these false-positives, which
     drowns out any real fabrication. This tool classifies each unresolved reference against
     the ATS `ModelSpec`'s declared external boundary (`spec.external_symbol_names` /
     `spec.external_module_patterns`) into EXTERNAL-EXPECTED vs GENUINELY-UNRESOLVED — only
     the latter is a real defect.

  2. **Factory keys are load-bearing and citation-invisible.** ATS PKs/evaluators are
     selected in the XML input deck by exact type/factory-key strings (`"transport ATS"`,
     `"simple Carbon"`). A wiki that prints the wrong key (a real defect found in the
     b044298a wiki: `"carbon simple"` vs the actual `"simple Carbon"`) passes every citation
     check yet would mis-instruct a user. This tool extracts backticked quoted key strings
     from the wiki and verifies each appears as a string literal in ATS source.

The series (each a named check; overall verdict = worst). S1 and S2 are shared with the
PFLOTRAN and EcoSIM validators and live in `tools/validate_model_wiki.py`; S3 is ATS's own:

    S1  Amanzi-boundary resolution   -- unresolved routines/modules are all EXTERNAL-EXPECTED
    S2  Pin-header completeness       -- every page carries Source pin + Last verified @ commit
    S3  Factory-key presence          -- every quoted key string exists as a source literal

Read-only. Exit 0 if no in-scope failure, 1 otherwise.

Usage:
    python tools/validate_ats_wiki.py \
        --wiki docs/ats-knowledge-base/ats-codebase-wiki-42b0e940 \
        --source ~/Desktop/Work/ELM-ATS-RDycore/ats_at_42b0e940 \
        [--commit 42b0e940] [--output docs/a2mc_reference/ats_wiki_validation.md]

    --source must be the PINNED anchor worktree (`ats_at_<commit>`), NOT the sibling
    `ats/` checkout: the latter tracks upstream `master` and drifts away from the wiki
    pin, so validating against it silently checks the wiki against the wrong tree.

Author: Jing Tao with Claude
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
for _p in (REPO_ROOT, REPO_ROOT / "tools"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

# S1, S2 and the driver are shared by every model's wiki validator.
from validate_model_wiki import check_boundary, check_pins, run  # noqa: E402,F401

MODEL = "ats"

# A factory/type KEY is a backtick-double-quoted string that the wiki presents in a
# PK-type / factory-key / evaluator-type CONTEXT, e.g. "... type string `"simple Carbon"`".
# Scoping to that context (rather than every quoted string) keeps S3 precise: it catches
# load-bearing instantiation keys (a wrong one silently mis-instructs an input deck) while
# ignoring quoted C-API function names, XML parameter names, and prose.
_KEY_CONTEXT_RE = re.compile(
    r"(?:type\s+string|factory\s+key|factory\s+string|PK\s+type|spec\s+type|"
    r"evaluator\s+type|registered(?:\s+as)?|\btype\b)[^\n`]{0,25}`\"([^\"]{2,})\"`",
    re.IGNORECASE,
)
# Double-quoted string literal in C++ source.
_SRC_LIT_RE = re.compile(r"\"([^\"\n]{2,})\"")
# Keys that are not real factory keys even if in a type-ish context (units/trivia).
_KEY_IGNORE = {"-", "--", "[-]", "cell", "face", "none", "domain", "surface"}


# =============================================================================
# S3 — Factory-key presence
# =============================================================================

def _source_string_literals(source_root: Path, spec) -> Set[str]:
    exts = {e.lower() for e in (spec.source_extensions or ())}
    lits: Set[str] = set()
    for p in source_root.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in exts:
            continue
        try:
            for m in _SRC_LIT_RE.finditer(p.read_text(encoding="utf-8", errors="replace")):
                lits.add(m.group(1))
        except OSError:
            continue
    return lits


def check_factory_keys(corpus, source_root: Path, spec) -> Tuple[dict, List[str]]:
    literals = _source_string_literals(source_root, spec)
    # Collect quoted keys per page.
    per_page_missing: Dict[str, List[str]] = {}
    checked = 0
    for page, text in corpus.files.items():
        for m in _KEY_CONTEXT_RE.finditer(text):
            key = m.group(1).strip()
            if key.lower() in _KEY_IGNORE or len(key) < 3:
                continue
            checked += 1
            if key not in literals:
                per_page_missing.setdefault(page, []).append(key)

    n_missing = sum(len(v) for v in per_page_missing.values())
    report = ["## S3 — Factory-key / type-string presence", "",
              f"- Quoted key strings checked: {checked} · "
              f"source string-literals indexed: {len(literals)}",
              f"- **Not found in source: {n_missing}**", ""]
    if per_page_missing:
        report.append("**Keys printed in the wiki that do NOT appear as a source literal "
                      "(likely wrong factory key):**")
        for page in sorted(per_page_missing):
            report.append(f"- `{page}`: " +
                          ", ".join(f"`\"{k}\"`" for k in per_page_missing[page]))
        report.append("")
    else:
        report += ["Every quoted key string resolves to a source literal. ✓", ""]

    return ({"name": "S3 factory-keys", "pass": n_missing == 0,
             "detail": f"{n_missing} unresolved keys"}, report)


def main(argv=None) -> int:
    return run(MODEL, "ATS", check_factory_keys, argv)


if __name__ == "__main__":
    sys.exit(main())
