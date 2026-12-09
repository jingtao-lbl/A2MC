#!/usr/bin/env python3
"""Validate this project's own memory bucket: frontmatter, index parity, no personal paths.

visibility: public

Separate from A2MC's `tools/check_memory_bucket.py`, which scans the REPOSITORY ROOT's
`.claude_memory/` with the framework's own schema. This one governs `<Project>/.claude_memory/`
only, with the schema in that folder's `CLAUDE.md`. What it checks, and why each is a check rather
than left to review:

  M1  required frontmatter, valid enums   an agent recalls a memory with the same confidence
                                          whether or not anyone vetted it
  M2  name == filename stem               a divergence makes every [[link]] unresolvable
  M3  author is on the roster             a claim whose origin cannot be traced cannot be checked
  M4  snake_case, no hyphens              hyphens are reserved for model names (ELM-FATES),
                                          never a word break
  M5  no personal host path               the bucket is committed; a path only one person can
                                          resolve is noise at best and a leak at worst
  M6  index parity, both directions       a memory missing from MEMORY.md is never recalled, and
                                          an index line pointing at nothing wastes a lookup
  M7  a source is named                   a memory with no provenance is an assertion

`scope` is one of `project`, `process`, `hpc`, or the id of an area the board declares (its
optional `areas` or `streams` list), so the allowed values follow the board rather than this file.
`shared` is optional; when present it must be `true`.

    python3 scripts/check_memory.py

Exit 0 clean, 1 problems. Adopted from A2MC's `templates/project_harness/`; `create-project-agent`
Step 9b. Plain stdlib, Python 3.6 compatible.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.basename(ROOT)
BUCKET = os.path.join(ROOT, ".claude_memory")
STATE = os.path.join(ROOT, "PROJECT_STATE.json")
SKIP = {"MEMORY.md", "CLAUDE.md"}

BASE_SCOPES = {"project", "process", "hpc"}
TYPE = {"reference", "feedback", "project"}
REQUIRED = ("name", "description", "author", "scope", "type", "source")
# A path under someone's home or scratch. The bucket is committed and read by everyone on the project.
PERSONAL = re.compile(r"/Users/[A-Za-z]|/home/[A-Za-z]|/global/homes/|/global/u[12]/|/pscratch/|/dvs_ro/cfs/")
FM = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)


def field(fm, key):
    m = re.search(r"^%s:\s*(.+?)\s*$" % key, fm, re.M)
    return m.group(1).strip() if m else None


def board():
    try:
        with open(STATE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def main():
    if not os.path.isdir(BUCKET):
        print("no .claude_memory/ in %s - nothing to check" % P)
        return 0
    d = board()
    people = {p["id"] for p in d.get("people", []) if p.get("id")}
    scopes = BASE_SCOPES | {a["id"] for a in d.get("areas", []) + d.get("streams", []) if a.get("id")}

    files = sorted(f for f in os.listdir(BUCKET)
                   if f.endswith(".md") and f not in SKIP and not f.startswith("."))
    problems = []

    def bad(code, name, msg):
        problems.append("  [%s] %s: %s" % (code, name, msg))

    indexed = set()
    index_path = os.path.join(BUCKET, "MEMORY.md")
    if os.path.isfile(index_path):
        with open(index_path) as f:
            for target in re.findall(r"\]\(([^)]+\.md)\)", f.read()):
                indexed.add(os.path.basename(target))
    else:
        problems.append("  [M6] MEMORY.md is missing - it is the index an agent loads at session "
                        "start, so without it nothing here is ever recalled")

    stems = set()
    for name in files:
        with open(os.path.join(BUCKET, name)) as f:
            text = f.read()
        stem = name[:-3]
        stems.add(stem)
        m = FM.match(text)
        if not m:
            bad("M1", name, "no YAML frontmatter block")
            continue
        fm = m.group(1)
        for key in REQUIRED:
            if field(fm, key) is None:
                bad("M1" if key != "source" else "M7", name, "missing frontmatter field `%s`" % key)
        for key, allowed in (("scope", scopes), ("type", TYPE)):
            v = field(fm, key)
            if v is not None and v not in allowed:
                bad("M1", name, "invalid `%s: %s` (allowed: %s)" % (key, v, ", ".join(sorted(allowed))))
        if field(fm, "shared") not in (None, "true"):
            bad("M1", name, "`shared` must be true when present")
        nm = field(fm, "name")
        if nm and nm != stem:
            bad("M2", name, "`name: %s` does not match the filename stem `%s` - every [[link]] "
                            "to it will fail to resolve" % (nm, stem))
        au = field(fm, "author")
        if au and au not in people:
            bad("M3", name, "author '%s' is not on the roster (%s)"
                % (au, ", ".join(sorted(people)) or "the board's `people` list is empty"))
        if "-" in stem:
            bad("M4", name, "filenames are snake_case; rename to `%s.md`" % stem.replace("-", "_"))
        hit = PERSONAL.search(text)
        if hit:
            bad("M5", name, "contains a personal host path ('%s...') - this bucket is committed"
                % hit.group(0))
        if name not in indexed:
            bad("M6", name, "not listed in MEMORY.md - it will never be recalled")

    for entry in sorted(indexed):
        if entry not in files and entry not in SKIP:
            bad("M6", "MEMORY.md", "indexes '%s', which does not exist" % entry)

    # A [[link]] to a memory not here is legitimate when it is forward-looking, but one that differs
    # from an existing file only by hyphen-versus-underscore is a typo.
    for name in files:
        with open(os.path.join(BUCKET, name)) as f:
            for link in set(re.findall(r"\[\[([A-Za-z0-9_-]+)\]\]", f.read())):
                if link not in stems and link.replace("-", "_") in stems:
                    bad("M2", name, "[[%s]] should be [[%s]]" % (link, link.replace("-", "_")))

    print("%s memory bucket - %d memories" % (P, len(files)))
    if problems:
        print("\n".join(problems))
        print("\n%d problem(s). Schema: %s/.claude_memory/CLAUDE.md" % (len(problems), P))
        return 1
    print("  ok - frontmatter valid, index in parity, no personal paths")
    return 0


if __name__ == "__main__":
    sys.exit(main())
