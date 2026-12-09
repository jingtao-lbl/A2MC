#!/usr/bin/env python3
"""Adopt the project-harness templates into a project agent's own folder.

visibility: public

`create-project-agent` Step 9b. A project repository built by `wrap_for_project_agent.sh --init` has
a board, a log checker, a setup checker, a session-start hook and chained git hooks. The rest of a
project's core harness lives as templates in `templates/project_harness/` (see its README): a
commit-debt counter and the agent-side reminder that shares it, an identity resolver, the project's
own memory bucket with its checker and wiring script, three project skills, and the registrations
inventory. This copies them into `<Project>/` and wires them:

  1. every template not already present is copied, with `__PROJECT__` replaced by the folder's
     name, a `.tmpl` suffix removed, and `claude/` and `claude_memory/` mapped to `.claude/` and
     `.claude_memory/`. A file that is already there is NEVER overwritten: identical is reported as
     unchanged, different as kept;
  2. each block in `githooks/pre-commit.blocks` missing from `<Project>/.githooks/pre-commit` is
     inserted above the line that chains the framework's hook. A hook without that line is refused,
     because a block below the chain would run after the framework's checks had already decided;
  3. the reminder hook is registered in the repository root's `.claude/settings.json`, under
     PostToolUse with matcher Bash, through `${CLAUDE_PROJECT_DIR}/<Project>/`, which is what the
     framework sync's settings merge reads as the project's own entry;
  4. the ignore rules the templates need are added to `<Project>/.gitignore`.

Every step is idempotent, so a second run changes nothing. It never commits: committing what it
wrote, by explicit path, is the adopter's step, and the commit-debt rule starts at that commit.

    python3 tools/adopt_project_harness.py --dry-run
    python3 tools/adopt_project_harness.py [--repo <project repo root>] [--project <folder>]

Exit 0 done or nothing to do; 2 refused (no single project folder, or a pre-commit hook without the
chain line). Plain stdlib, Python 3.6 compatible, since a project repository may run it under the
system python3.

Author: Jing Tao with Claude on Perlmutter.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
TEMPLATES = HERE / "templates" / "project_harness"
BLOCKS = "githooks/pre-commit.blocks"
NOT_COPIED = {"README.md", BLOCKS}            # the template set's own readme; blocks are inserted
TOKEN = "__PROJECT__"
CHAIN = "# --- the framework's own checks, chained"
BLOCK_RE = re.compile(r"^# --- harness: (.+?) ---$\n(.*?)^# --- end harness: \1 ---$\n", re.M | re.S)
HOOK_EVENTS = {"remind-session-log.py": ("PostToolUse", "Bash")}
IGNORES = [".me", ".claude/hooks/.last_log_debt_reminder"]
EXECUTABLE = (".py", ".sh")


def dest_rel(rel):
    """The path a template lands at, relative to <Project>/."""
    parts = rel.split("/")
    parts[0] = {"claude": ".claude", "claude_memory": ".claude_memory"}.get(parts[0], parts[0])
    out = "/".join(parts)
    return out[:-len(".tmpl")] if out.endswith(".tmpl") else out


def templates():
    """(relative path, text) for every template file, in a stable order."""
    out = []
    for f in sorted(TEMPLATES.rglob("*")):
        rel = f.relative_to(TEMPLATES).as_posix()
        if f.is_file() and rel not in NOT_COPIED:
            out.append((rel, f.read_text()))
    return out


def find_project(repo, name):
    if name:
        p = repo / name
        if not (p / "PROJECT_STATE.json").is_file():
            sys.exit("refused: %s has no PROJECT_STATE.json, so it is not a project folder" % p)
        return p
    found = [d for d in sorted(repo.iterdir())
             if d.is_dir() and not d.name.startswith(".") and (d / "PROJECT_STATE.json").is_file()]
    if len(found) != 1:
        print("refused: expected exactly one project folder (a top-level folder holding "
              "PROJECT_STATE.json) in %s, found %s. Name it with --project."
              % (repo, ", ".join(d.name for d in found) or "none"), file=sys.stderr)
        sys.exit(2)
    return found[0]


def copy_templates(proj, dry):
    added, report = [], []
    for rel, text in templates():
        target = proj / dest_rel(rel)
        body = text.replace(TOKEN, proj.name)
        shown = "%s/%s" % (proj.name, dest_rel(rel))
        if target.exists():
            same = target.read_text() == body
            report.append(("unchanged" if same else "kept, differs from the template", shown))
            continue
        report.append(("added", shown))
        added.append(shown)
        if not dry:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body)
            if target.suffix in EXECUTABLE:
                target.chmod(0o755)
    return added, report


def insert_blocks(proj, dry):
    hook = proj / ".githooks" / "pre-commit"
    blocks = BLOCK_RE.findall((TEMPLATES / BLOCKS).read_text())
    if not hook.is_file():
        return None, ["refused: %s/.githooks/pre-commit does not exist" % proj.name]
    text = hook.read_text()
    if CHAIN not in text:
        return None, ["refused: %s/.githooks/pre-commit has no line starting %r, so there is no place "
                      "above the framework's checks to insert into; add the blocks by hand"
                      % (proj.name, CHAIN)]
    report, changed = [], False
    for name, body in blocks:
        begin = "# --- harness: %s ---" % name
        if begin in text:
            report.append("unchanged: pre-commit block %r" % name)
            continue
        block = "%s\n%s# --- end harness: %s ---\n\n" % (begin, body, name)
        i = text.index(CHAIN)
        text = text[:i] + block + text[i:]
        report.append("added: pre-commit block %r" % name)
        changed = True
    if changed and not dry:
        hook.write_text(text)
    return changed, report


def register_hooks(repo, proj, dry):
    settings = repo / ".claude" / "settings.json"
    try:
        d = json.loads(settings.read_text()) if settings.is_file() else {}
    except ValueError:
        return ["refused: %s is not valid JSON; fix it before registering hooks" % settings]
    report, changed = [], False
    for hook, (event, matcher) in sorted(HOOK_EVENTS.items()):
        if not (proj / ".claude" / "hooks" / hook).is_file():
            continue
        command = 'python3 "${CLAUDE_PROJECT_DIR}/%s/.claude/hooks/%s"' % (proj.name, hook)
        groups = d.setdefault("hooks", {}).setdefault(event, [])
        if any(h.get("command") == command for g in groups for h in g.get("hooks", [])):
            report.append("unchanged: %s registered under %s" % (hook, event))
            continue
        entry = {"type": "command", "command": command, "timeout": 10}
        group = next((g for g in groups if g.get("matcher") == matcher), None)
        if group is None:
            groups.append({"matcher": matcher, "hooks": [entry]})
        else:
            group.setdefault("hooks", []).append(entry)
        report.append("added: %s registered under %s, matcher %s" % (hook, event, matcher))
        changed = True
    if changed and not dry:
        settings.parent.mkdir(parents=True, exist_ok=True)
        settings.write_text(json.dumps(d, indent=2) + "\n")
    return report


def ignore_rules(proj, dry):
    gi = proj / ".gitignore"
    have = gi.read_text().splitlines() if gi.is_file() else []
    missing = [x for x in IGNORES if x not in have]
    if not missing:
        return ["unchanged: %s/.gitignore" % proj.name]
    if not dry:
        head = [] if have else ["# This project's ignore rules. This file, not the repository root's: the root one is",
                                "# rewritten wholesale by the framework sync."]
        gi.write_text("\n".join(have + head + missing) + "\n")
    return ["added to %s/.gitignore: %s" % (proj.name, ", ".join(missing))]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", help="the project repository's root (default: the current git repository)")
    ap.add_argument("--project", help="the project folder's name (default: the one holding PROJECT_STATE.json)")
    ap.add_argument("--dry-run", action="store_true", help="report what would change, change nothing")
    a = ap.parse_args(argv)
    if a.repo:
        repo = Path(a.repo).resolve()
    else:
        r = subprocess.run(["git", "rev-parse", "--show-toplevel"], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, universal_newlines=True)
        repo = Path(r.stdout.strip() or os.getcwd()).resolve()
    if not TEMPLATES.is_dir():
        print("refused: no templates at %s" % TEMPLATES, file=sys.stderr)
        return 2
    proj = find_project(repo, a.project)
    tag = "[dry run] " if a.dry_run else ""
    print("%sadopting %s into %s" % (tag, TEMPLATES.relative_to(HERE), proj))

    added, report = copy_templates(proj, a.dry_run)
    for status, path in report:
        print("  %-34s %s" % (status, path))
    changed, block_report = insert_blocks(proj, a.dry_run)
    for line in block_report:
        print("  " + line)
    for line in register_hooks(repo, proj, a.dry_run) + ignore_rules(proj, a.dry_run):
        print("  " + line)
    if changed is None:
        return 2

    print("\nnext, by hand:")
    print("  1. commit what was added, by explicit path; the commit-debt rule starts at that commit")
    print("  2. bash %s/scripts/setup_memory.sh --wire        (each person, once per clone)" % proj.name)
    print("  3. add yourself to `people` in %s/PROJECT_STATE.json, then: echo <id> > %s/.me"
          % (proj.name, proj.name))
    print("  4. python3 %s/scripts/check_setup.py              (every row ok is onboarded)" % proj.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
