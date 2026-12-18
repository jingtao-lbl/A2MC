#!/usr/bin/env python3
"""Is every command-line script named by the skill that uses it? A new one must be, at commit.

visibility: public

THE RULE. A skill names every tool its steps use. A tool the capability lookup finds, and the skill
for that work does not name, is added to that skill; a tool no skill is about gets a skill that
documents the tasks using it. A tool reached only by searching is one the next session will not
reach, because a skill is what an agent has in front of it while it works.

WHAT IT CHECKS. For each command-line script under `tools/`, `scripts/` or `phases/<phase>/` (a
Python file with a command-line entry point, or a shell script):

    ROUTED       its file name is written in some `.claude/skills/<name>/SKILL.md` ABOVE that skill's
                 `## Changelog` (a step, a table, the `gates:` field). A changelog entry is history,
                 not a route.
    NOT ROUTED   by declaration: its header carries `Not routed: <why>`, for a script only another
                 tool or a hook runs. The reason is printed, so it is read at review.
    UNROUTED     neither. In `--staged` mode this FAILS the commit for a script the commit ADDS.

A library (no command-line entry point) is not checked: a tool imports it, and that tool is.

    python3 tools/check_tool_routed.py --staged     # the commit check: scripts this commit adds
    python3 tools/check_tool_routed.py              # every tracked script, as a report (exit 0)
    python3 tools/check_tool_routed.py --unrouted   # only the unrouted ones, with the closest skill for each
    python3 tools/check_tool_routed.py <path> ...   # these scripts

FAILS (exit 1) in `--staged` mode when an added script is unrouted; exit 2 when git cannot be read.
It reads git's index in `--staged` mode, so a skill edit staged in the same commit counts, and an
unstaged one does not. A shipped copy is skipped.

Runs under Python 3.6. Author: Jing Tao with Claude on Perlmutter
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import generate_tool_index as gti       # noqa: E402  (git listing, names in a document, is_cli)

_SCRIPT = re.compile(r"^(?:tools/.+|scripts/.+|phases/[^/]+/[^/]+)\.(?:py|sh)$")
_SKILL = re.compile(r"^\.claude/skills/([^/]+)/SKILL\.md$")
_CHANGELOG = re.compile(r"^## Changelog\s*$", re.M)
_NOT_ROUTED = re.compile(r"^[\s#]*Not routed:\s*(.+?)\s*$", re.M)
MIN_REASON = 15


def is_script(rel):
    return bool(_SCRIPT.match(rel)) and Path(rel).name != "__init__.py"


def live(text):
    """A skill's text above its changelog: what routes."""
    m = _CHANGELOG.search(text)
    return text[:m.start()] if m else text


def routes(skill_texts):
    """{script file name: [skills whose live text names it]}."""
    named = {}
    for skill, text in sorted(skill_texts.items()):
        for name in gti.names_in(live(text)):
            named.setdefault(name, []).append(skill)
    return named


def judge(rel, text, named):
    """(state, detail): 'routed' with the skills, 'declared' with the reason, 'library', or 'unrouted'."""
    p = Path(rel)
    if not gti.is_cli(p, text):
        return "library", ""
    skills = named.get(p.name) or []
    if skills:
        return "routed", ", ".join(skills)
    m = _NOT_ROUTED.search(text[:4000])
    if m and len(m.group(1)) >= MIN_REASON:
        return "declared", m.group(1)
    return "unrouted", ("its `Not routed:` reason is shorter than %d characters" % MIN_REASON) if m else ""


def read_tree():
    files = gti.git_ls(REPO)

    def read(rel):
        try:
            p = REPO / rel
            return p.read_text(errors="replace") if p.is_file() else None
        except OSError:
            return None
    return files, read


def read_staged():
    rows = gti.git_ls_staged(REPO)
    wanted = [(rel, b) for rel, b in rows if is_script(rel) or _SKILL.match(rel)]
    blobs = gti.read_blobs(REPO, [b for _rel, b in wanted])
    texts = dict((rel, blobs[b]) for rel, b in wanted if b in blobs)
    return sorted(texts), texts.get


def added_in_commit():
    out = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=A"], cwd=str(REPO),
                         stdout=subprocess.PIPE, universal_newlines=True, check=True).stdout
    return [l for l in out.splitlines() if l]


def closest_skill(rel, text):
    """The skill the capability lookup ranks first for this script's own summary, or ''."""
    try:
        import capability_lookup as cl
        found = cl.Lookup(str(REPO), parts=("public", "private")).lookup(
            Path(rel).stem.replace("_", " ") + " " + gti.summary_of(Path(rel), text), kinds=("skill",), k=1,
            min_score=8.0, exact=False)
        return found[0]["entry"]["name"] if found else ""
    except Exception:
        return ""


HOW = ("  A skill names every tool its steps use. For each script above, either\n"
       "    - name it, by path, at the step that uses it, in the skill that owns that task (`refine-skill`); or\n"
       "    - if no skill is about that task, add one that documents it (`add-skill`); or\n"
       "    - if only another tool or a hook ever runs it, say so in its header: `Not routed: <why, and what runs it>`.\n"
       "  Stage the skill with the script: this check reads what the commit holds.")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", help="scripts to judge (default: every tracked one)")
    ap.add_argument("--staged", action="store_true", help="the commit check: judge the scripts this commit adds, from git's index")
    ap.add_argument("--unrouted", action="store_true", help="print only the unrouted scripts, each with the closest skill")
    a = ap.parse_args(argv)
    try:
        if a.staged:
            from downstream import is_downstream
            if is_downstream(REPO):
                print("check_tool_routed: a shipped copy (skip); its skills and scripts were routed in the development tree")
                return 0
            files, read = read_staged()
            targets = [rel for rel in added_in_commit() if is_script(rel)]
        else:
            files, read = read_tree()
            targets = [os.path.relpath(os.path.realpath(p), str(REPO)) for p in a.paths] or \
                [rel for rel in files if is_script(rel)]
    except (subprocess.CalledProcessError, OSError) as e:
        print("check_tool_routed: could not read git: %s" % e)
        return 2
    skill_texts = dict((_SKILL.match(rel).group(1), read(rel) or "") for rel in files if _SKILL.match(rel))
    named = routes(skill_texts)
    rows = []
    for rel in sorted(targets):
        text = read(rel)
        if text is None:
            if a.paths:
                print("check_tool_routed: no such tracked script: %s" % rel)
                return 2
            continue
        rows.append((rel, text) + judge(rel, text, named))
    counts = {}
    for _rel, _text, state, _detail in rows:
        counts[state] = counts.get(state, 0) + 1
    unrouted = [(rel, text, detail) for rel, text, state, detail in rows if state == "unrouted"]
    if a.staged:
        for rel, _text, state, detail in rows:
            if state == "declared":
                print("  not routed, by its own header: %s -- %s" % (rel, detail))
        if not unrouted:
            if rows:
                print("check_tool_routed: %d new script(s), each named by a skill, declared not routed, or a library"
                      % len(rows))
            return 0
        print("check_tool_routed: %d new command-line script(s) named by no skill:" % len(unrouted))
        for rel, text, detail in unrouted:
            near = closest_skill(rel, text)
            print("    %s%s%s" % (rel, "  (%s)" % detail if detail else "",
                                  "  -- closest skill: %s" % near if near else "  -- no skill is close: it may need one"))
        print(HOW)
        return 1
    if a.unrouted:
        print("%d unrouted command-line script(s) of %d judged:" % (len(unrouted), len(rows)))
        for rel, text, _detail in unrouted:
            near = closest_skill(rel, text)
            print("  %-58s %s" % (rel, ("closest skill: " + near) if near else "no skill is close"))
        return 0
    for rel, _text, state, detail in rows:
        print("  %-9s %-58s %s" % (state, rel, detail[:90]))
    print("%d script(s): %s" % (len(rows), ", ".join("%d %s" % (n, s) for s, n in sorted(counts.items()))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
