#!/usr/bin/env python3
"""A script reused across phases belongs in the case's TEMPLATE tier, not copied between stem folders.

THE FAILURE THIS EXISTS FOR, measured before the rule was written. One site's `phase_results/` held
**7 script names duplicated across stem folders, and all 7 were byte-identical** -- every one a Phase-5
analysis script copied verbatim into its Phase-6 folder. Nothing was wrong with any individual copy;
there was simply nowhere for a reusable script to live, so each phase that needed one duplicated the
last phase's. Two copies of a script drift the moment one is edited, and the evidence gate checks that
a script EXISTS, never that it is the same script.

THE THREE TIERS (PI, 2026-08-22):

    use_cases/{Model}_{Case}/scripts/          the canonical script TEMPLATE   <- seeded at onboarding
    .../memory/phase_results/{stem}/           the canonical script + its figure, caption, data
    tools/ , phases/phase3_diagnosis/          the generalized site-agnostic utility

A phase copies the template into its own `{stem}/` and ADAPTS it there. A script's SECOND use is the
trigger to add it to `scripts/`. This does NOT conflict with "one canonical script per figure, never
two copies": the canonical *script* stays with its figures, the canonical script *TEMPLATE* stays in
`scripts/`, and they are different artifacts.

So: two `{stem}/` folders holding the same script name, with nothing of that name in the case's
`scripts/`, means the template tier was skipped. That is decidable, which is what makes this a check.

THE SAME RULE ONE TIER UP. A case template that a SECOND case needs is the same failure between
cases: each case keeps its own copy and the two drift. So the `scripts/` folders of the cases are
compared too. A script present in two or more cases, by file name or with at least 80 % of its lines alike,
is reported with where it belongs: the model's template, `use_cases/<Model>_template/scripts/`, when
the cases share a model (the case folder's first token names it), and `tools/` when they do not.
Once the model template holds a script of that name, a case's own copy is noted as superseded.

    python3 tools/check_case_script_tier.py [--site <Model>_<Case>]

EXIT 0 clean / 1 WARN. WARN not ERROR: whether two same-named scripts are genuinely the same tool is
a judgement, and gating a commit on a judgement is how gates get bypassed wholesale. What it removes
is the ability to duplicate SILENTLY.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import collections
import difflib
import hashlib
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

#: EFFECTIVE DATE. The 7 duplicate groups that motivated this rule all predate it (2026-07-17), and a
#: checker that is permanently red is a checker nobody reads -- the same reasoning as checks (12), (13)
#: and (14). A group is judged by its NEWEST member: duplicating an old script into a new phase today
#: is a new violation, while two old copies sitting untouched are not. The exempt count is printed so
#: the backlog stays a visible decision rather than a disappeared one.
TIER_RULE_EFFECTIVE = "20260822"

STEM_DATE = re.compile(r"(\d{8})")

#: how alike two differently named case templates must be to count as one script
SIMILAR = 0.8


#: Suffix a case uses to mark a stem copy as an UNADAPTED copy of its template, so a reader of the
#: stem can see at a glance that it was not modified. PFLOTRAN_miniLEO uses it
#: (`compare_outflow_chemistry_TEMPLATE_COPY.py` beside the template `compare_outflow_chemistry.py`).
TEMPLATE_COPY_SUFFIX = "_TEMPLATE_COPY"


def _template_of(name: str) -> str:
    """The template name a decorated stem copy corresponds to, or the name unchanged.

    Without this the pairing is defeated by the copy ADVERTISING what it is: a copy named
    `X_TEMPLATE_COPY.py` never matches the template `X.py`, so a case that followed the tier rule and
    labelled its copies was reported as having skipped it (measured 2026-09-22, PFLOTRAN_miniLEO).
    """
    stem, dot, ext = name.rpartition(".")
    if dot and stem.endswith(TEMPLATE_COPY_SUFFIX):
        return stem[: -len(TEMPLATE_COPY_SUFFIX)] + dot + ext
    return name


def tracked_files() -> list[str]:
    """Enumerate from the git index, never a filesystem walk.

    Two reasons, both load-bearing here. A recursive walk of a shared filesystem is prohibited on this
    machine; and a walk measures the DISK while the rule is about what the branch carries
    ([[feedback_a_gate_must_measure_the_branch_not_the_disk]]). `--others --exclude-standard` includes
    files written this session that are not yet committed, which are exactly the ones worth catching.
    """
    out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard",
                          "--", "use_cases"],
                         cwd=REPO, capture_output=True, text=True)
    return out.stdout.split() if out.returncode == 0 else []


def scan(site_filter=None):
    """-> (findings, n_exempt). A finding is one duplicated script name with no template.

    `site_filter` is None (every case) or a collection of case directory names. It became a
    COLLECTION on 2026-09-08 so the pre-commit hook can scope one invocation to the cases whose
    files are actually staged: run repo-wide, this check prints other cases' stem names into every
    commit, and in a shared clone those are stems from campaigns the committer is not working on.
    Measured that day: a Phase-5 experiment in one case was named with a NUMBERING CONVENTION
    belonging to another, whose stems this warning had put in front of the author on roughly a
    dozen consecutive commits.
    """
    if isinstance(site_filter, str):
        site_filter = {site_filter}
    elif site_filter is not None:
        site_filter = set(site_filter)
    files = tracked_files()

    # site -> set of template names, and site -> {script name: [(stem, path)]}
    templates: dict[str, set[str]] = collections.defaultdict(set)
    instances: dict[str, dict[str, list[tuple[str, str]]]] = collections.defaultdict(
        lambda: collections.defaultdict(list))

    # A PACKAGED BUNDLE IS NOT CASE SCRIPTS. `tools/package_surrogate.py` copies part of
    # `models/surrogate/` into a bundle under a stem, so every module in it is FRAMEWORK code that
    # happens to sit in `phase_results/`. Measured 2026-09-22: the two `__init__.py` package markers
    # of one bundle (`models/` and `models/surrogate/`) were reported as a duplicated case script
    # with advice to template them, which is meaningless -- and had a case ever held two bundles,
    # every shipped module would have been flagged too. A bundle root is the directory holding the
    # manifest the packager writes, so the file list identifies them without touching the disk.
    bundle_roots = tuple(rel.rsplit("/", 1)[0] + "/"
                         for rel in files if rel.endswith("/MANIFEST.sha256"))

    for rel in files:
        parts = rel.split("/")
        if len(parts) < 3 or parts[0] != "use_cases" or not rel.endswith(".py"):
            continue
        # A package marker is not an analysis script: there is nothing to template, and two of them
        # are two directories rather than two copies of one tool.
        if parts[-1].startswith("__") and parts[-1].endswith("__.py"):
            continue
        if any(rel.startswith(root) for root in bundle_roots):
            continue
        site = parts[1]
        if site_filter is not None and site not in site_filter:
            continue
        if parts[2] == "scripts":
            templates[site].add(parts[-1])
        elif "memory/phase_results/" in rel:
            i = parts.index("phase_results")
            if i + 2 < len(parts):                      # phase_results/<stem>/<file>.py
                instances[site][parts[-1]].append((parts[i + 1], rel))

    findings, exempt = [], 0
    for site, byname in instances.items():
        for name, hits in byname.items():
            if len(hits) < 2:
                continue
            if name in templates.get(site, set()) or _template_of(name) in templates.get(site, set()):
                continue                                 # the template tier is being used
            newest = max((STEM_DATE.match(s).group(1) if STEM_DATE.match(s) else "00000000")
                         for s, _ in hits)
            if newest < TIER_RULE_EFFECTIVE:
                exempt += 1
                continue
            digests = {hashlib.md5((REPO / p).read_bytes()).hexdigest()
                       for _, p in hits if (REPO / p).is_file()}
            findings.append(dict(site=site, name=name, hits=sorted(hits),
                                 identical=len(digests) == 1))
    return findings, exempt


def is_template_folder(site: str) -> bool:
    return site == "TEMPLATE" or site.endswith("_template")


def model_of(site: str, folders) -> tuple[str | None, str | None]:
    """(model token, model template folder name) of a case folder. The folder's first token names the
    model; the template is named only when `use_cases/<token>_template/` is among `folders`."""
    token = site.split("_", 1)[0]
    tpl = token + "_template"
    return token, (tpl if tpl in folders else None)


def scan_cases(site_filter=None, files=None, root: Path | None = None):
    """-> (findings, notes). A finding is one script in the `scripts/` of two or more cases with no
    higher template holding it; a note is a case copy the model template already supersedes."""
    if isinstance(site_filter, str):
        site_filter = {site_filter}
    elif site_filter is not None:
        site_filter = set(site_filter)
    root = REPO if root is None else root
    files = tracked_files() if files is None else files
    folders = {f.split("/")[1] for f in files if f.startswith("use_cases/") and f.count("/") >= 2}
    case_tpl: dict[str, dict[str, str]] = collections.defaultdict(dict)      # case -> {name: path}
    model_tpl: dict[str, set[str]] = collections.defaultdict(set)            # template folder -> names
    for rel in files:
        parts = rel.split("/")
        if len(parts) != 4 or parts[0] != "use_cases" or parts[2] != "scripts":
            continue
        if not rel.endswith((".py", ".sh")):
            continue
        if is_template_folder(parts[1]):
            model_tpl[parts[1]].add(parts[3])
        else:
            case_tpl[parts[1]][parts[3]] = rel

    def text(rel):
        # compared LINE by line, blank lines and indentation aside: a character comparison of every
        # pair of templates takes minutes on a case with dozens of them, and this runs at each commit
        try:
            return [l.strip() for l in (root / rel).read_text(errors="replace").splitlines() if l.strip()]
        except OSError:
            return []

    # group by file name, then join two differently named scripts of different cases that are alike
    groups: dict[str, set[tuple[str, str]]] = collections.defaultdict(set)
    for site, names in case_tpl.items():
        for name, rel in names.items():
            groups[name].add((site, rel))
    singles = [(n, next(iter(g))) for n, g in sorted(groups.items()) if len(g) == 1]
    texts = {rel: text(rel) for _n, (_s, rel) in singles}
    for i, (n1, (s1, r1)) in enumerate(singles):
        if not groups[n1]:
            continue
        for n2, (s2, r2) in singles[i + 1:]:
            if s1 == s2 or not groups[n2] or r1.rsplit(".", 1)[-1] != r2.rsplit(".", 1)[-1]:
                continue
            a, b = texts[r1], texts[r2]
            if not a or not b or min(len(a), len(b)) < SIMILAR * max(len(a), len(b)):
                continue                                 # too different in length to be 80 % alike
            m = difflib.SequenceMatcher(None, a, b, autojunk=False)
            if m.real_quick_ratio() >= SIMILAR and m.quick_ratio() >= SIMILAR and m.ratio() >= SIMILAR:
                groups[n1].add((s2, r2))
                groups[n2] = set()

    findings, notes = [], []
    for name, members in sorted(groups.items()):
        sites = sorted({s for s, _ in members})
        if not sites or (site_filter is not None and not site_filter.intersection(sites)):
            continue
        models = {s: model_of(s, folders) for s in sites}
        tokens = {k for k, _ in models.values()}
        tpls = {tf for _k, tf in models.values() if tf}
        if len(sites) >= 2 and len(tokens) > 1:
            findings.append(dict(name=name, members=sorted(members), level="tools/"))
            continue
        tf = next(iter(tpls)) if tpls else None
        held = {n for _s, r in members for n in [r.rsplit("/", 1)[-1]]} & model_tpl.get(tf, set()) if tf else set()
        if held:
            for _s, rel in sorted(members):
                notes.append(f"{rel}: superseded by use_cases/{tf}/scripts/{sorted(held)[0]}; its next "
                             f"use copies from there")
            continue
        if len(sites) >= 2:
            token = next(iter(tokens))
            findings.append(dict(name=name, members=sorted(members),
                                 level=f"use_cases/{tf or token + '_template'}/scripts/"))
    return findings, notes


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", action="append", default=None, metavar="CASE",
                    help="restrict to this use case; repeatable. Omit to scan every case.")
    args = ap.parse_args(argv)

    findings, exempt = scan(args.site)
    cross, notes = scan_cases(args.site)
    if cross:
        print(f"\n  [warn] check_case_script_tier: {len(cross)} script(s) in the scripts/ of two or more "
              f"cases, with no higher template")
        for f in cross:
            print(f"    {f['name']}  ({len({s for s, _ in f['members']})} cases)")
            for _s, rel in f["members"][:6]:
                print(f"        {rel}")
            print(f"      -> combine them into one generic script in {f['level']} (the `add-tool` skill)")
    for n in notes:
        print(f"  [note] {n}")

    if findings:
        scope = "" if not args.site else f" in {', '.join(sorted(args.site))}"
        print(f"\n  [warn] check_case_script_tier: {len(findings)} script(s) duplicated across "
              f"phase_results/ folders with no template in the case's scripts/{scope}")
        for f in findings:
            same = "BYTE-IDENTICAL" if f["identical"] else "diverged copies"
            print(f"    {f['site']}/{f['name']}  ({len(f['hits'])} copies, {same})")
            for stem, _ in f["hits"][:4]:
                print(f"        {stem[:66]}")
            print(f"      -> add it to use_cases/{f['site']}/scripts/ as the template, then copy it "
                  f"back\n         into each phase's folder and adapt it there.")
        print("\n    A script's SECOND use is the trigger to template it. The canonical script stays")
        print("    with its figures; the canonical script TEMPLATE stays in the case's scripts/.")
        if exempt:
            print(f"    ({exempt} group(s) predate {TIER_RULE_EFFECTIVE} and are exempt.)")
        return 1

    if cross:
        return 1
    if exempt:
        print(f"  [note] {exempt} duplicated-script group(s) predate the rule "
              f"({TIER_RULE_EFFECTIVE}) and are exempt.")
    scope = "every case" if not args.site else ", ".join(sorted(args.site))
    print(f"✔ check_case_script_tier: no untemplated duplicate scripts across phase_results/ "
          f"folders ({scope})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
