#!/usr/bin/env python3
"""
extract_ats_outputs.py — build ats_output_info_<commit>.cdl, the ATS output registry.

visibility: public

The ATS member of the per-model extractor family
(`extract_elm_outputs.py` · `extract_ecosim_outputs.py` · this).
See the `onboard-model` skill, "Per-model scripts".

Why this is NOT a source-only scrape
------------------------------------
The obvious design — mirror `extract_ecosim_outputs.py --from-source`, scrape the
model's field declarations, done — produces a registry that MISSES the fields this
extractor exists to expose. Measured at `42b0e940` (dev log 20260801m):

    Keys::readKey(list, domain, "<deck param>", "<DEFAULT KEY LITERAL>")
        730 four-arg calls with a string literal, 132 files -> 176 unique field keys

    but `surface-runoff_generation`, `surface-baseflow`,
        `surface-column_total_flux_divergence`, `surface-total_evapotranspiration`
        appear in ZERO source files

Those are **deck-authored** names: ATS lets a deck mint a field name for an evaluator
it composes (additive/multiplicative) out of source-known pieces, and the source never
sees it. Every reference deck carries 5-6 of them. Four of the six hydrology targets
that motivated the whole outputs repair are in that column, so a source-only registry
would restore 176 outputs and still not offer the agent `surface-runoff_generation`.

Symmetrically, reading only a deck (what `ATSOutputParser` did before) yields that deck's
9-ish requested observations and none of the 176. **The registry is the union**, and each
variable carries its provenance, because the tiers go stale on different clocks:

    provenance="source-default"   the MODEL's menu; stale when the pinned commit moves
    provenance="deck-evaluator"   a CASE STUDY's field; stale when that deck is edited

    status="active"      named in a deck's `observations` block -> written to its observation file today
    status="inactive"    declared/declarable but UNREQUESTED, so no run writes it today.
                         Vocabulary deliberately matches EcoSIM's registry and
                         tools/validate_model_targets.py G3, which keys on the literal
                         string "inactive" -- a nicer word here (e.g. "available") would
                         silently keep G3 dead, which is the bug class this repair exists
                         to close. "inactive" is NOT "unavailable": promoting one is a
                         one-line edit to the deck's `observations` block.

    pk_primary="true"    the field is a PK's primary variable (solved for, not diagnosed).
                         A separate FACT, not a provenance tier: `pressure` and
                         `surface-pressure` are BOTH source-declared AND PK primaries, so
                         encoding it as a tier made the fact disappear behind the tier.

A bare source key and its domain-prefixed forms are the SAME field on different domains
(`water_content` <-> `snow-water_content`, `surface-water_content`), so the prefixed
entries stay `source-default` and `:instantiates` / `:instantiated_as` link them. Only a
name whose BARE form appears in no source file at all is `deck-evaluator`.

That is also why `--deck` is an argument rather than a hardcoded path: for ATS the deck
IS the case study, and genericity in this kit runs along the case-study axis
(`onboard-model` Step 0c; [[feedback_per_model_scripts_not_generic]]).

Two known limits, both deliberate
---------------------------------
* **Domain prefix.** A source literal is bare (`ponded_depth`); the real State key carries
  a PK-supplied prefix (`surface-ponded_depth`). The prefix is recoverable only as a HINT,
  from the domain argument's variable name at the call site (`domain_surf_` -> `surface`).
  Recorded as `:domain_hint`, never fabricated into the name. The deck tier always carries
  the exact prefixed name, so nothing downstream depends on the hint being right.
* **CDL-shaped, not `ncgen`-valid.** ATS field names contain `-`, which is not a legal bare
  CDL identifier. This file is read by `models/ats/output_parser.py`, never by `ncgen`.

Usage
-----
    python scripts/extract_ats_outputs.py \\
        --source ~/Desktop/Work/ELM-ATS-RDycore/ats_at_42b0e940 \\
        --deck models/ats/tests/fixtures/oakharbor_transect.xml \\
        --deck models/ats/tests/fixtures/oakharbor_column.xml \\
        --deck models/ats/tests/fixtures/priestley_taylor.xml \\
        --output docs/ats-knowledge-base/ats_output_info_42b0e940.cdl \\
        --commit 42b0e940

Author: Jing Tao with Claude
"""

from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Set, Tuple

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from models.ats.output_parser import ATSOutputParser, _classify  # noqa: E402

# ATS is C++.
SOURCE_SUFFIXES = (".cc", ".hh", ".cpp", ".hpp")

# Keys::readKey(<plist>, <domain>, "<deck param name>", "<DEFAULT KEY LITERAL>")
# The 4th argument is the source-declared default field key — the direct analogue of
# EcoSIM's hist_addfld1d("VARNAME", ...). Calls whose 4th arg is an EXPRESSION
# (Keys::getVarName(...), 6 of them) and 3-arg calls with no default (14) are skipped:
# neither yields a literal, and inventing one would be fabrication.
READKEY_RE = re.compile(
    r'Keys::readKey\(\s*([^,]+?)\s*,\s*([^,]+?)\s*,\s*"([^"]*)"\s*,\s*"([^"]*)"\s*\)',
    re.S,
)

# The same call with a VARIABLE default, `Keys::readKey(plist_, domain, "<deck param>", v)`, where
# `v` was just assigned a conditional default, `v = <cond> ? akey : "<LITERAL>";`. The literal is
# the field key the evaluator gets unless the deck names one, exactly as for READKEY_RE. Nine such
# keys sit in the land-cover evaluators (interception_fraction_evaluator.cc:49-60 among them:
# `throughfall_drainage_rain`, `throughfall_drainage_snow`); without this pattern they are
# produced by every deck that uses the evaluator and missing from the registry.
READKEY_VAR_RE = re.compile(
    r'Keys::readKey\(\s*([^,]+?)\s*,\s*([^,]+?)\s*,\s*"([^"]*)"\s*,\s*([A-Za-z_]\w*)\s*\)',
    re.S,
)


def _conditional_default(text: str, var: str) -> str:
    """The literal in `var = <cond> ? <name> : "<literal>";`, or '' if there is none."""
    m = re.search(r'\b' + re.escape(var) + r'\s*=\s*[^;]*?\?\s*[A-Za-z_]\w*\s*:\s*"([^"]+)"\s*;',
                  text, re.S)
    return m.group(1) if m else ""

# domain-argument variable-name prefix -> domain hint. Longest prefix wins, so the
# `domain_subsurf_` / `domain_sub_` / `domain_ss_` family must precede bare `domain_`.
DOMAIN_HINTS: Tuple[Tuple[str, str], ...] = (
    ("domain_snow", "snow"),
    ("domain_surface", "surface"),
    ("domain_surf", "surface"),
    ("domain_subsurf", "subsurface"),
    ("domain_ss", "subsurface"),
    ("domain_sub", "subsurface"),
)

# Domain prefixes an ATS field name may carry, stripped before matching a deck field
# against the source registry (`surface-ponded_depth` <-> the literal `ponded_depth`).
DOMAIN_PREFIXES = ("surface", "snow", "subsurface", "canopy", "litter")


def _escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def strip_domain(name: str) -> str:
    """`surface-ponded_depth` -> `ponded_depth`; leaves an unprefixed name alone."""
    if "-" in name:
        head, rest = name.split("-", 1)
        if head in DOMAIN_PREFIXES:
            return rest
    return name


def domain_of(name: str) -> str:
    if "-" in name:
        head = name.split("-", 1)[0]
        if head in DOMAIN_PREFIXES:
            return head
    return ""


# =============================================================================
# Tier 1 — the model's menu, from source
# =============================================================================

def scan_source(checkout: Path) -> Tuple[Dict[str, Dict], Dict[str, int]]:
    """Return ({field_key: record}, stats) from every `Keys::readKey` default literal."""
    src = checkout / "src"
    if not src.is_dir():
        raise SystemExit(f"ERROR: {src} is not a directory — is --source an ATS checkout root?")

    fields: Dict[str, Dict] = {}
    hints: Dict[str, Set[str]] = defaultdict(set)
    deck_params: Dict[str, Set[str]] = defaultdict(set)
    files_with: Set[str] = set()
    n_calls = 0
    n_conditional = 0

    for path in sorted(src.rglob("*")):
        if path.suffix not in SOURCE_SUFFIXES:
            continue
        try:
            text = path.read_text(errors="ignore")
        except OSError:
            continue
        calls = list(READKEY_RE.findall(text))
        for _plist, domain_arg, deck_param, var in READKEY_VAR_RE.findall(text):
            lit = _conditional_default(text, var)
            if lit:
                calls.append((_plist, domain_arg, deck_param, lit))
                n_conditional += 1
        for _plist, domain_arg, deck_param, default_key in calls:
            if not default_key:
                continue
            n_calls += 1
            files_with.add(str(path.relative_to(checkout)))
            d = domain_arg.strip().lstrip("*&")
            hint = next((h for pre, h in DOMAIN_HINTS if d.startswith(pre)), "")
            if hint:
                hints[default_key].add(hint)
            deck_params[default_key].add(deck_param)
            fields.setdefault(default_key, {
                "name": default_key,
                "provenance": "source-default",
                "status": "inactive",
                "decks": set(),
                "first_seen_in": str(path.relative_to(checkout)),
            })

    for key, rec in fields.items():
        rec["domain_hint"] = "|".join(sorted(hints[key]))
        # ALL of them, not the first: one field key is commonly reachable under several
        # deck-side parameter names (`water_content` is overridable as "canopy water
        # content" among others), and picking one arbitrarily would read as authoritative.
        rec["deck_key_params"] = sorted(deck_params[key])

    stats = {"calls": n_calls, "files": len(files_with), "unique": len(fields),
             "conditional": n_conditional}
    return fields, stats


# =============================================================================
# Tier 2/3 — a deck's evaluators, PK primaries, and what it actually requests
# =============================================================================

def _lists_named(root: ET.Element, name: str) -> List[ET.Element]:
    return [pl for pl in root.iter("ParameterList") if pl.get("name") == name]


def scan_deck(deck: Path) -> Dict[str, List[str]]:
    """Return {'evaluators': [...], 'pk_primaries': [...], 'requested': [...]} for one deck."""
    root = ET.parse(deck).getroot()

    evaluators: List[str] = []
    for pl in _lists_named(root, "evaluators"):
        evaluators += [c.get("name") for c in pl if c.tag == "ParameterList" and c.get("name")]

    pk_primaries: List[str] = []
    for p in root.iter("Parameter"):
        if p.get("name") == "primary variable key":
            v = (p.get("value") or "").strip()
            if v:
                pk_primaries.append(v)

    # The requested surface: reuse the adapter's own parser rather than re-implementing
    # the observations-block walk, so the two can never drift apart.
    requested = [rec["name"] for rec in ATSOutputParser().parse(deck).values()]

    return {
        "evaluators": sorted(set(evaluators)),
        "pk_primaries": sorted(set(pk_primaries)),
        "requested": sorted(set(requested)),
    }


def merge(source_fields: Dict[str, Dict], decks: Dict[str, Dict[str, List[str]]]) -> Dict[str, Dict]:
    """Union the model tier with each deck's tiers.

    The subtlety that makes this more than a dict update: **a bare source key and its
    domain-prefixed instantiations are the same field on different domains, not different
    fields.** `water_content` is declared once in source and instantiated by the decks as
    `water_content`, `snow-water_content` AND `surface-water_content`; `temperature` shows
    up under canopy, snow and surface. So a prefixed name whose bare form is a source key
    is still `source-default` -- it is declared in source, the PK merely supplies the
    domain at runtime.

    An earlier version RE-KEYED the bare record onto the first prefixed name it saw. That
    quietly mis-provenanced 15 fields as `deck-evaluator` (the second and third domains
    found nothing under the bare name and created fresh records), which would have taught
    the calibration agent that `surface-water_content` is a case-study artifact rather than
    part of the model's menu. Nothing was lost, so a count check would not have caught it
    -- only diffing provenance did ([[feedback_a_check_that_cannot_fail]]).

    `deck-evaluator` is therefore reserved for a name whose BARE form appears in no source
    file at all -- the genuinely deck-minted ones.
    """
    out: Dict[str, Dict] = {k: dict(v) for k, v in source_fields.items()}

    def touch(field: str, deck_name: str, fallback_provenance: str) -> Dict:
        """Return the record for `field`, creating it in the right tier if new."""
        if field not in out:
            bare = strip_domain(field)
            if bare in source_fields:
                # A source-declared key instantiated on a domain. Own entry (it is a
                # distinct addressable State key) but the model tier's provenance.
                out[field] = {**source_fields[bare],
                              "name": field,
                              "provenance": "source-default",
                              "decks": set(),
                              "instantiates": bare}
                source_fields[bare].setdefault("instantiated_as", set()).add(field)
                out[bare].setdefault("instantiated_as", set()).add(field)
            else:
                out[field] = {
                    "name": field,
                    "provenance": fallback_provenance,
                    "status": "inactive",
                    "domain_hint": "",
                    "deck_key_params": [],
                    "first_seen_in": f"deck:{deck_name}",
                    "decks": set(),
                }
        rec = out[field]
        rec.setdefault("decks", set()).add(deck_name)
        return rec

    for deck_name, d in decks.items():
        for field in d["evaluators"]:
            touch(field, deck_name, "deck-evaluator")
        for field in d["pk_primaries"]:
            # "is a PK primary variable" is an independent FACT, not a provenance tier:
            # `pressure` and `surface-pressure` are BOTH declared in source and solved for
            # by a PK. Overloading provenance made the fact vanish whenever the field was
            # also a source default, which is almost always.
            touch(field, deck_name, "deck-evaluator")["pk_primary"] = True
        for field in d["requested"]:
            touch(field, deck_name, "deck-evaluator")["status"] = "active"

    for rec in out.values():
        rec.setdefault("decks", set())
        rec.setdefault("domain", domain_of(rec["name"]))
        rec["category"] = _classify(rec["name"])
    return out


# =============================================================================
# Emit
# =============================================================================

def emit_cdl(fields: Dict[str, Dict], out_path: Path, commit: str,
             checkout: Path, decks: List[Path], stats: Dict[str, int],
             generated: str) -> None:
    short = commit[:8] if len(commit) >= 8 else commit
    by_prov = defaultdict(int)
    by_status = defaultdict(int)
    for r in fields.values():
        by_prov[r["provenance"]] += 1
        by_status[r["status"]] += 1

    lines = [
        "// ATS output-field registry",
        f"// Source pin: ATS commit {short}",
        f"//   model tier   : every Keys::readKey(...) DEFAULT KEY LITERAL under {checkout.name}/src",
        f"//                  ({stats['calls']} literal calls across {stats['files']} files "
        f"-> {stats['unique']} unique keys; {stats['conditional']} of the calls take a "
        f"conditional default, `v = <cond> ? akey : \"<literal>\"`)",
        "//   case tier    : evaluators + PK primary variables declared by the reference deck(s):",
    ]
    for d in decks:
        lines.append(f"//                  {d.name}")
    lines += [
        f"// Generated: {generated}",
        "//",
        "// WHY BOTH TIERS. A source-only scrape misses the fields a deck MINTS for evaluators it",
        "// composes -- surface-runoff_generation, surface-baseflow,",
        "// surface-column_total_flux_divergence, surface-total_evapotranspiration appear in ZERO",
        "// source files -- and a deck-only read misses the model's whole menu. See dev log",
        "// memory/dev_logs_adapterkitats/20260801m.",
        "//",
        "// :provenance  source-default  the MODEL's menu; stale when the pinned commit moves",
        "//              deck-evaluator  a CASE STUDY's field; stale when that deck is edited",
        "//              pk-primary      a PK's primary variable",
        "// :status      active    named in a deck's `observations` block -> written to its observation file today",
        "//              inactive  declared/declarable but UNREQUESTED. NOT 'unavailable':",
        "//                        promoting one is a ONE-LINE edit to the deck's",
        "//                        `observations` block. Vocabulary matches EcoSIM's registry",
        "//                        and validate_model_targets.py G3, which keys on this string.",
        "// :domain_hint the PK-supplied domain prefix, INFERRED from the call site's domain",
        "//              argument name (domain_surf_ -> surface). A hint, never fabricated into",
        "//              the name; the deck tier carries the exact prefixed key.",
        "// :pk_primary  the field is a PK's primary variable (solved for, not diagnosed).",
        "//              An independent FACT, not a provenance tier -- pressure and",
        "//              surface-pressure are both source-declared AND PK primaries.",
        "// :deck_key_params  ALL deck-side parameter names that can override this key.",
        "// :decks       which supplied deck(s) declare or request this field",
        "// :instantiates / :instantiated_as",
        "//              a bare source key and its domain-prefixed forms are the SAME field on",
        "//              different domains (water_content <-> snow-water_content,",
        "//              surface-water_content), so the prefixed entries stay source-default and",
        "//              these two attributes link them. NOT deck-authored.",
        "//",
        f"// Totals: {len(fields)} fields — "
        + ", ".join(f"{k}={v}" for k, v in sorted(by_prov.items()))
        + "; " + ", ".join(f"{k}={v}" for k, v in sorted(by_status.items())),
        "//",
        "// CDL-SHAPED, NOT ncgen-VALID: ATS field names contain '-', which is not a legal bare",
        "// CDL identifier. Read by models/ats/output_parser.py, never by ncgen. Dimensions are",
        "// NOMINAL: an observation is reduced over its region to a (time,) series.",
        "",
        f"netcdf ats_output_{short} {{",
        "  dimensions:",
        "    time = UNLIMITED ;   // (0 currently)",
        "  variables:",
    ]

    for name in sorted(fields):
        r = fields[name]
        lines.append(f"    double {name}(time) ;")
        lines.append(f'      :long_name = "{_escape(name)}" ;')
        lines.append(f'      :provenance = "{r["provenance"]}" ;')
        lines.append(f'      :status = "{r["status"]}" ;')
        if r.get("category"):
            lines.append(f'      :category = "{_escape(r["category"])}" ;')
        if r.get("domain"):
            lines.append(f'      :domain = "{_escape(r["domain"])}" ;')
        elif r.get("domain_hint"):
            lines.append(f'      :domain_hint = "{_escape(r["domain_hint"])}" ;')
        if r.get("pk_primary"):
            lines.append('      :pk_primary = "true" ;')
        if r.get("deck_key_params"):
            lines.append('      :deck_key_params = '
                         f'"{_escape(", ".join(r["deck_key_params"]))}" ;')
        if r.get("instantiates"):
            lines.append(f'      :instantiates = "{_escape(r["instantiates"])}" ;')
        if r.get("instantiated_as"):
            lines.append('      :instantiated_as = '
                         f'"{_escape(", ".join(sorted(r["instantiated_as"])))}" ;')
        if r.get("decks"):
            lines.append(f'      :decks = "{_escape(", ".join(sorted(r["decks"])))}" ;')
    lines.append("}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", required=True, type=Path,
                    help="ATS checkout root (use the FROZEN anchor worktree, not master)")
    ap.add_argument("--deck", action="append", type=Path, default=[],
                    help="reference input deck (.xml); repeatable. Without any, only the "
                         "model tier is emitted and every deck-authored field is MISSING.")
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--commit", required=True, help="the pinned ATS commit (for the header + filename)")
    ap.add_argument("--generated", default="",
                    help="date stamp for the header (default: today). Pass a fixed value "
                         "to keep regenerations byte-identical when nothing else changed.")
    a = ap.parse_args()

    src_fields, stats = scan_source(a.source.expanduser())
    print(f"  source tier : {stats['unique']} unique field keys "
          f"({stats['calls']} literal calls, {stats['conditional']} of them through a "
          f"conditional default, {stats['files']} files)")

    if not a.deck:
        print("  WARNING: no --deck given. Deck-authored evaluator names (e.g. "
              "surface-runoff_generation) exist in NO source file and will be ABSENT.")

    decks: Dict[str, Dict[str, List[str]]] = {}
    for deck in a.deck:
        d = scan_deck(deck)
        decks[deck.name] = d
        authored = [e for e in d["evaluators"] if strip_domain(e) not in src_fields]
        print(f"  deck {deck.name:28s} evaluators={len(d['evaluators']):3d} "
              f"(deck-authored={len(authored):2d})  pk_primaries={len(d['pk_primaries'])}  "
              f"requested={len(d['requested'])}")

    fields = merge(src_fields, decks)

    from datetime import datetime
    generated = a.generated or datetime.now().strftime("%Y-%m-%d")
    emit_cdl(fields, a.output, a.commit, a.source.expanduser(),
             list(a.deck), stats, generated)

    n_active = sum(1 for r in fields.values() if r["status"] == "active")
    print(f"  -> {a.output}  ({len(fields)} fields, {n_active} active)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
