#!/usr/bin/env python3
"""check_pflotran_seed_citations.py - verify every citation in the PFLOTRAN
curated seed RESOLVES.

PFLOTRAN-SPECIFIC BY DESIGN, and deliberately NOT `--model`-dispatched.
The citation grammar this enforces is a PFLOTRAN convention introduced with the
v0.2 seed rewrite; it has been exercised against exactly one adapter's seed.
Generalising it now would be speculative, and a `--model` flag would advertise a
portability that has not been earned. If a second adapter adopts the same
convention and the tool survives that contact, promote it then --
`tools/check_ecosim_tested_params_in_kb.py` is the precedent for a model-specific
checker living happily beside the model-generic ones.

The V2 curated-YAML validator (``tools/validate_curated_yaml.py``) checks that
parameter/output NAMES resolve and that cross-references cohere. It cannot check
whether the prose is TRUE. The PFLOTRAN v0.1 seed passed V2 cleanly (27/27 A,
13/13 B, 17/17 C) and was still ~20 % wrong
(``memory/dev_logs_adapterkitpflotran/20260801a``).

The rewrite contract's answer was a citation on every factual claim. This tool
is the mechanical half of enforcing that: it does NOT judge whether a claim is
true, but it does prove that every pointer the seed offers **points at something
that exists**, so a reviewer can check any claim in place rather than
re-deriving it. A dangling citation is a claim that cannot be audited, which is
the failure mode the rewrite exists to remove.

Citation grammar (as written in the seed's ``calibration_notes`` / comments)::

    [src: <file>:NNN]            source line, resolved under --source
    [src: <file>:NNN-MMM]        source line range
    [src: <file>:NNN, :MMM]      several lines in the same file
    [deck: <file>:NNN]           the model's real input deck, --deck
    [db: <file>:NNN]             an auxiliary input (database), --aux
    [log: <file>:NNN]            the model's own RUN LOG, --aux
    [data: ...]                  a MEASURED statistic - reported, not resolvable

The ``log`` kind earns its place: PFLOTRAN echoes every defaulted card into its
run log ("<mineral> SPECIFIC_SURFACE_AREA UNITS set to default value"), so the
log is direct RUNTIME evidence of how the reader interpreted a deck -- stronger
than reading the reader's source, because it is what actually happened.

What it checks
--------------
  1. every ``src``/``deck``/``db``/``log`` file exists under the given root
  2. every cited line number is within that file's length
  3. reports the citation DENSITY (claims are the unit that matters: the v0.1
     seed carried 8 file:line citations against the wiki's 2541)
  4. flags entries whose ``calibration_notes`` carry NO citation at all - the
     v0.1 error class, since uncited inference is what failed verification

``--show`` prints each cited line so a human can eyeball that the pointer lands
where the prose says it does. That eyeball pass is the part no tool can do.

Where the files come from
------------------------
With no path flags, nothing is typed by hand:

  * ``src`` is read through git AT THE PROFILE'S COMMIT, from any clone that holds it
    (``find_checkout`` in tools/kb_profile.py: ``$A2MC_MODEL_PATH``, then the checkouts the
    tracked site configs name). A cited file is matched by repository path or by a unique
    basename in that commit's tree, so a clone with another branch checked out still reads the
    pinned source, and nothing walks the filesystem.
  * ``deck``, ``db`` and ``log`` are found in ONE case directory, by the file name each citation
    gives, directly in it or in its ``output/`` subdirectory. The case directory is
    ``$A2MC_BASE_INPUT_DIR``, else the first directory holding a ``pflotran.in`` among the
    paths the tracked site configs name, else the profile's dataset entry.

``--source``, ``--deck`` and ``--aux`` still override, and ``--source`` then reads that directory.

Exit codes
----------
    0  PASS  - every citation resolves
    1  usage/path error, including NOT CHECKED: no clone holds the commit, or no case directory
    2  unresolved citations, or uncited entries when --require-citations

Usage
-----
    python tools/check_pflotran_seed_citations.py [--profile <name>] [--require-citations]
    python tools/check_pflotran_seed_citations.py \
        --source ~/…/PFLOTRAN_at_157a26f7/src/pflotran \
        --deck   ~/…/scenario1_miniLEO/pflotran.in \
        --aux    ~/…/scenario1_miniLEO/savannah_river.dat \
        --aux    ~/…/scenario1_miniLEO/pflotran.out \
        --require-citations

Add ``--show`` to print every cited line. DO THAT PASS: a citation that resolves
is not a citation that SUPPORTS its claim, and reading them caught four wrong
line numbers that both this checker and the V2 validator had passed.

Author: Jing Tao with Claude
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from tools.kb_profile import config_checkouts, find_checkout, kb_commit, model_of, registry  # noqa: E402

DEFAULT_SEED = REPO / "models" / "pflotran" / "curated_seed.yaml"


class GitTree:
    """A commit-addressed, read-only view of a clone: paths from `git ls-tree`, text from `git show`."""

    def __init__(self, root: str, commit: str):
        self.root, self.commit = root, commit
        out = self._git("ls-tree", "-r", "--name-only", commit)
        self.paths = out.splitlines()
        if not self.paths:
            raise SystemExit(f"commit {commit[:8]} has no tree in {root}")
        self.by_name: Dict[str, List[str]] = {}
        for p in self.paths:
            self.by_name.setdefault(os.path.basename(p), []).append(p)
        self._cache: Dict[str, List[str]] = {}

    def _git(self, *args) -> str:
        return subprocess.run(["git", "-C", self.root, *args], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, universal_newlines=True).stdout

    def resolve(self, cited: str) -> Optional[str]:
        """The repository path a citation names: an exact or trailing path, else a unique basename."""
        hits = [p for p in self.paths if p == cited or p.endswith("/" + cited)]
        if not hits:
            hits = self.by_name.get(os.path.basename(cited), [])
        return hits[0] if len(hits) == 1 else None

    def lines(self, path: str) -> List[str]:
        if path not in self._cache:
            self._cache[path] = self._git("show", f"{self.commit}:{path}").splitlines()
        return self._cache[path]


def case_dir_candidates(ms_name: str) -> List[Path]:
    """Where the case bundle may be: the env override, the tracked configs' paths, the dataset entry."""
    out: List[Path] = []
    env = os.environ.get("A2MC_BASE_INPUT_DIR", "")
    if env:
        out.append(Path(env))
    out += [Path(p) for p in config_checkouts(REPO)]
    try:
        from models.pflotran.datasets import PFLOTRAN_DATASETS
        ds = PFLOTRAN_DATASETS.get(ms_name)
        if ds is not None and ds.parameter_file:
            out.append(Path(ds.parameter_file).parent)
    except Exception:  # noqa: BLE001 -- the dataset registry is a last resort, not a requirement
        pass
    return out


def find_case_dir(ms_name: str) -> Tuple[Optional[Path], List[str]]:
    tried: List[str] = []
    for c in case_dir_candidates(ms_name):
        if str(c) in tried:
            continue
        tried.append(str(c))
        if (c / "pflotran.in").is_file():
            return c, tried
    return None, tried


def case_files(case: Path) -> List[Path]:
    """The regular files directly in the case directory and in its `output/` subdirectory."""
    out: List[Path] = []
    for d in (case, case / "output"):
        if d.is_dir():
            out += [d / n for n in sorted(os.listdir(d)) if (d / n).is_file()]
    return out

# TWO GRAMMARS, because the PFLOTRAN seed itself uses both:
#
#   BRACKETED: [src: reaction_mineral.F90:562-564], [deck: pflotran.in:239]
#   BARE:      ... deck addresses at pflotran.in:574-583 ... in running prose
#
# Counting only the bracketed form missed 15 real pointers in this seed and let
# two unbracketed deck refs in `source:` fields go unchecked. The bracketed form
# is PREFERRED and is what --require-citations rewards, because it declares
# WHICH ARTIFACT the pointer is into; a bare ref is assumed to be source and
# falls back to a filename match against --deck/--aux before being reported
# unresolved.
_CITE_BLOCK = re.compile(r"\[(?P<kind>src|deck|db|log|data):\s*(?P<body>[^\]]+)\]")
_BARE_REF = re.compile(r"(?<![\[\w:])(?P<file>[\w./+-]+\.(?:F90|f90|in|dat|out))\s*:\s*(?P<lines>\d+(?:-\d+)?)")
# inside a block: "file.F90:12-34, :56" -> file + each line spec
_FILE_RE = re.compile(r"(?P<file>[\w./+-]+\.(?:F90|f90|in|dat|out|py|md))\s*:\s*(?P<lines>[\d\-]+)")
_EXTRA_LINE_RE = re.compile(r"(?<![\w.])[:,]\s*:(?P<line>\d+)")


class Citation:
    __slots__ = ("kind", "file", "start", "end", "where", "raw")

    def __init__(self, kind, file, start, end, where, raw):
        self.kind, self.file, self.start, self.end = kind, file, start, end
        self.where, self.raw = where, raw

    def __str__(self):
        span = f"{self.start}" if self.end == self.start else f"{self.start}-{self.end}"
        return f"[{self.kind}: {self.file}:{span}]"


def _iter_text(seed: dict) -> List[Tuple[str, str]]:
    """(location label, text) for every field a claim can hide in."""
    out: List[Tuple[str, str]] = []
    for section in ("categories", "mechanisms", "outputs", "parameters"):
        for name, body in (seed.get(section) or {}).items():
            if not isinstance(body, dict):
                continue
            for field in ("description", "calibration_notes", "notes", "source"):
                val = body.get(field)
                if isinstance(val, str) and val.strip():
                    out.append((f"{section}/{name}/{field}", val))
    return out


def parse_citations(label: str, text: str) -> List[Citation]:
    """One bracket may mix kinds, e.g.
    ``[deck: pflotran.in:22; src: pm_rt.F90:237-238]`` - a natural way to say
    "the deck turns it on HERE, the source implements it THERE". Split the body
    on ``;`` and let a leading ``kind:`` switch the kind for that segment."""
    cites: List[Citation] = []
    for m in _CITE_BLOCK.finditer(text):
        kind, body = m.group("kind"), m.group("body")
        if kind == "data":
            continue                                    # measured, not resolvable
        for segment in body.split(";"):
            seg_kind = kind
            sm = re.match(r"\s*(src|deck|db|log|data)\s*:", segment)
            if sm:
                seg_kind = sm.group(1)
                segment = segment[sm.end():]
            if seg_kind == "data":
                continue
            last_file: Optional[str] = None
            for fm in _FILE_RE.finditer(segment):
                last_file = fm.group("file")
                spec = fm.group("lines")
                start, _, end = spec.partition("-")
                s = int(start)
                e = int(end) if end else s
                cites.append(Citation(seg_kind, last_file, s, e, label, m.group(0)))
            if last_file:                               # trailing ", :1780" forms
                for em in _EXTRA_LINE_RE.finditer(segment):
                    n = int(em.group("line"))
                    cites.append(Citation(seg_kind, last_file, n, n, label, m.group(0)))

    # Bare `file.F90:NNN` refs OUTSIDE any bracket. Blank the bracketed spans
    # first so a bracketed citation is not also counted as a bare one.
    masked = _CITE_BLOCK.sub(lambda mm: " " * len(mm.group(0)), text)
    for bm in _BARE_REF.finditer(masked):
        spec = bm.group("lines")
        start, _, end = spec.partition("-")
        s = int(start)
        e = int(end) if end else s
        cites.append(Citation("src", bm.group("file"), s, e, label, bm.group(0)))
    return cites


def _resolve(cite: Citation, source: Optional[Path], deck: Optional[Path],
             aux: List[Path], tree: Optional[GitTree] = None):
    """A Path for a file on disk, or a repository path (str) inside `tree`; None when unresolved."""
    if cite.kind == "deck":
        if deck and deck.name == cite.file:
            return deck
        return None
    if cite.kind in ("db", "log"):
        for a in aux:
            if a.name == cite.file:
                return a
        return None
    if tree is not None:
        hit = tree.resolve(cite.file)
        if hit:
            return hit
    elif source:
        direct = source / cite.file
        if direct.is_file():
            return direct
        hits = list(source.rglob(cite.file))
        if len(hits) == 1:
            return hits[0]
    # A BARE ref is assumed to be source, but a seed's prose legitimately names
    # the deck or an aux file without a bracket ("deck addresses at x.in:574").
    # Fall back on a filename match before declaring it unresolved -- otherwise
    # the checker reports a false dangling citation for correct prose.
    if deck and deck.name == cite.file:
        return deck
    for a in aux:
        if a.name == cite.file:
            return a
    return None


def main() -> int:
    from tools.retired_names import refuse_retired
    refuse_retired()
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", help="milestone name (default: the single non-legacy PFLOTRAN profile)")
    ap.add_argument("--yaml", type=Path, default=None,
                    help="the seed (default: the profile's curated_yaml_path)")
    ap.add_argument("--source", type=Path, help="model source dir for [src:] (default: git at the "
                                                "profile's commit, from a clone that holds it)")
    ap.add_argument("--model-path", help="a clone to try first for the git read")
    ap.add_argument("--deck", type=Path, help="input deck for [deck:] (default: the case directory's)")
    ap.add_argument("--aux", type=Path, action="append", default=[],
                    help="auxiliary input or run log for [db:]/[log:] (repeatable; default: the "
                         "case directory's files)")
    ap.add_argument("--show", action="store_true", help="print each cited line")
    ap.add_argument("--require-citations", action="store_true",
                    help="fail if any entry's notes carry no citation")
    ap.add_argument("--staged", action="store_true",
                    help="check the seed as STAGED in the git index of the repository this runs in "
                         "(what pre-commit check 41 uses), not the file on disk")
    args = ap.parse_args()

    reg = registry(REPO)
    if args.profile:
        if args.profile not in reg:
            print(f"ERROR: profile {args.profile!r} is not in rag/milestones.json", file=sys.stderr)
            return 1
        prof = args.profile
    else:
        live = [k for k, v in reg.items() if model_of(v) == "pflotran" and not v.get("legacy")]
        if len(live) != 1:
            print(f"ERROR: {len(live)} non-legacy PFLOTRAN profiles ({', '.join(live) or 'none'}); "
                  f"pass --profile", file=sys.stderr)
            return 1
        prof = live[0]
    ms = reg[prof]

    seed_path = (args.yaml or (REPO / ms.get("curated_yaml_path", DEFAULT_SEED))).resolve()
    if args.staged:
        rel = str(args.yaml) if args.yaml else ms.get("curated_yaml_path", "")
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, universal_newlines=True).stdout.strip()
        r = subprocess.run(["git", "-C", top or ".", "show", f":{rel}"], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, universal_newlines=True)
        if not top or r.returncode != 0:
            print(f"nothing to check: {rel} is not in the git index")
            return 0
        seed = yaml.safe_load(r.stdout)
    elif not seed_path.is_file():
        print(f"ERROR: no seed at {seed_path}", file=sys.stderr)
        return 1
    else:
        seed = yaml.safe_load(seed_path.read_text())

    tree = None
    if args.source is None:
        checkout, tried = find_checkout(ms, args.model_path, REPO)
        if not checkout:
            print(f"NOT CHECKED: no clone holds {(kb_commit(ms) or '')[:8]}, the commit profile {prof} "
                  f"describes. Tried: {', '.join(tried) or 'none'}. Pass --model-path or --source.")
            return 1
        try:
            tree = GitTree(checkout, kb_commit(ms))
        except SystemExit as e:
            print(f"NOT CHECKED: {e}")
            return 1
    if args.deck is None or not args.aux:
        case, tried = find_case_dir(prof)
        if case is None and (args.deck is None or not args.aux):
            print(f"NOT CHECKED: no case directory with a pflotran.in for the deck, database and log "
                  f"citations. Tried: {', '.join(tried) or 'none'}. Set $A2MC_BASE_INPUT_DIR, or "
                  f"pass --deck and --aux.")
            return 1
        if args.deck is None:
            args.deck = case / "pflotran.in"
        if not args.aux:
            args.aux = case_files(case)

    texts = _iter_text(seed)
    all_cites: List[Citation] = []
    uncited: List[str] = []
    for label, text in texts:
        cites = parse_citations(label, text)
        all_cites.extend(cites)
        if label.endswith(("/calibration_notes", "/notes")) and not cites:
            if "[data:" not in text:
                uncited.append(label)

    def text_lines(handle) -> List[str]:
        if isinstance(handle, str):
            return tree.lines(handle)
        return handle.read_text(errors="replace").splitlines()

    cache: Dict[object, int] = {}
    bad: List[Tuple[Citation, str]] = []
    ok = 0
    shown = seed_path.relative_to(REPO) if REPO in seed_path.parents else seed_path
    print(f"Seed: {shown}   profile: {prof}")
    if tree is not None:
        print(f"Source: git {tree.commit[:8]} in {tree.root}")
    print(f"Deck:   {args.deck}   (+ {len(args.aux)} auxiliary file(s))")
    print(f"Citations found: {len(all_cites)}  "
          f"(across {len(texts)} claim-bearing fields)\n")

    for c in all_cites:
        path = _resolve(c, args.source, args.deck, args.aux, tree)
        if path is None:
            bad.append((c, "file not found"))
            continue
        if path not in cache:
            cache[path] = len(text_lines(path))
        n = cache[path]
        if c.start < 1 or c.end > n:
            bad.append((c, f"line out of range (file has {n} lines)"))
            continue
        ok += 1
        if args.show:
            lines = text_lines(path)
            print(f"  {c}  <- {c.where}")
            for i in range(c.start, min(c.end, c.start + 4) + 1):
                print(f"      {i:5d}| {lines[i-1].rstrip()}")

    by_kind = Counter(c.kind for c in all_cites)
    print(f"\nResolved: {ok}/{len(all_cites)}   by kind: {dict(by_kind)}")
    print(f"Distinct files cited: {len(cache)}")

    if uncited:
        print(f"\nUNCITED claim fields ({len(uncited)}) - the v0.1 error class:")
        for u in uncited:
            print(f"  - {u}")

    if bad:
        print(f"\nUNRESOLVED ({len(bad)}):")
        for c, why in bad:
            print(f"  {c}  [{why}]  <- {c.where}")
        return 2
    if uncited and args.require_citations:
        return 2
    print("\nPASS - every citation resolves.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
