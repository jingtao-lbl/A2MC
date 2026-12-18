#!/usr/bin/env python3
"""Index every script in `tools/` and `scripts/`, and name the ORPHANS no agent-facing doc mentions.

WHY THIS EXISTS. The capability surface is indexed unevenly. Memories have `MEMORY.md`, loaded every
session; skills have four registries and a checker; tools have `tools_reference.md`, a hand-written
narrative covering some of them. Without an index a session can work a case for hours without
knowing that a validator for exactly its problem exists and is already failing: discovery by "a
skill happens to mention the tool" works only if you enter at that skill. Account:
`memory/dev_logs_adapterkit/20261114g_The_Tool_Index_Is_Kept_Current_And_Shown_Before_A_New_Script_Is_Written.md`.

WHAT IT PRODUCES. One line per script: the first line of its own docstring (or, for a shell script,
its first comment line), whether it is a CLI or a library, and WHICH agent-facing document names it.
A script named by none is an ORPHAN: a candidate to be cited from the skill that should own it, or
to be retired. Being listed is not being read, and being read is not being run; the index fixes
only the first.

The agent-facing documents are the skills, the memories, `docs/a2mc_reference/`, the phase
`CLAUDE.md` files (Rule 9 says to read them), and the root CLAUDE.md, AGENTS.md, README.md and
TODO.md. The git hooks and the Claude Code hooks count too, labelled `hook:`: a checker the
pre-commit hook runs is enforced without anyone having to find it, and its output names it when it
fires. Other tools are deliberately not: a tool that only another tool knows about is the case this
exists to surface. A name matches only as a whole file name (`plot.py` does not match inside
`extract_and_plot.py`).

Enumeration is through `git ls-files`, never a filesystem walk, so the answer is the branch's and
not the clone's (feedback_a_gate_must_measure_the_branch_not_the_disk). Subfolders (`tools/reports/`,
`tools/model_evolution/`) and `.sh` scripts are included.

WHERE THE INDEX GOES. `docs/a2mc_reference/tools_index.md`, committed. A committed index drifts the
moment a tool is added unless something regenerates it, so the pre-commit hook does: when a commit
touches a script or a document that can name one and the index no longer matches the tree, the hook
regenerates it and adds it to that commit, saying so in one line. It regenerates instead of refusing
because the "named by" column changes whenever a document mentions a tool, and a refusal would fire
on most commits.

    python tools/generate_tool_index.py                 # write docs/a2mc_reference/tools_index.md
    python tools/generate_tool_index.py --orphans       # just the orphan list
    python tools/generate_tool_index.py --like NAME     # the indexed scripts whose name or summary
                                                        # shares words with NAME (before writing a new one)
    python tools/generate_tool_index.py --out F --check # exit 1 if F no longer matches the tree

Runs under Python 3.6.

Author: Jing Tao with Claude
"""
import argparse
import ast
import fnmatch
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DEFAULT_OUT = "docs/a2mc_reference/tools_index.md"
SCAN = ("tools/", "scripts/")
SUFFIXES = (".py", ".sh")

DOC_GLOBS = (
    ".claude/skills/*/SKILL.md",
    ".claude_memory/*.md",
    "docs/a2mc_reference/*.md",
    "phases/CLAUDE.md", "phases/*/CLAUDE.md",
    "CLAUDE.md", "AGENTS.md", "README.md", "TODO.md",
    ".githooks/*", ".claude/hooks/*",
)

GROUPS = [
    ("check_", "Checkers and gates"),
    ("validate_", "Validators"),
    ("build_", "Builders (RAG, indexes, cases)"),
    ("extract_", "Extraction"),
    ("plot_", "Plotting"),
    ("generate_", "Generators"),
    ("submit_", "Submission"),
    ("run_", "Runners"),
    ("diagnose_", "Diagnostics"),
    ("promote_", "Knowledge promotion"),
    ("sync_", "Sync"),
]


def git_ls(root):
    out = subprocess.run(["git", "ls-files"], cwd=str(root), stdout=subprocess.PIPE,
                         universal_newlines=True, check=True).stdout
    return [l for l in out.splitlines() if l]


def git_ls_staged(root):
    """[(path, blob)] for every file in the index (stage 0), submodules left out."""
    out = subprocess.run(["git", "ls-files", "-s", "-z"], cwd=str(root), stdout=subprocess.PIPE, check=True).stdout
    rows = []
    for rec in out.split(b"\0"):
        if not rec:
            continue
        meta, path = rec.split(b"\t", 1)
        mode, blob, stage = meta.split()
        if stage == b"0" and mode != b"160000":
            rows.append((path.decode("utf-8", "replace"), blob.decode()))
    return rows


def read_blobs(root, blobs):
    """{blob: text} for each blob, through one `git cat-file --batch`."""
    if not blobs:
        return {}
    out = subprocess.run(["git", "cat-file", "--batch"], cwd=str(root), input="".join(b + "\n" for b in blobs).encode(),
                         stdout=subprocess.PIPE, check=True).stdout
    texts, i = {}, 0
    for blob in blobs:
        nl = out.index(b"\n", i)
        head = out[i:nl].split()
        if len(head) < 3:                      # "<blob> missing"
            i = nl + 1
            continue
        start = nl + 1
        texts[blob] = out[start:start + int(head[2])].decode("utf-8", "replace")
        i = start + int(head[2]) + 1
    return texts


#: a module docstring before any code: optional shebang/comments/blank lines, then the string.
_LEADING_DOC = re.compile(r'\A(?:[ \t]*(?:#[^\n]*)?\n)*[ \t]*[rRuU]?("""|\'\'\')(.*?)\1', re.S)


def _first_text(lines):
    for line in lines:
        line = line.strip()
        if line and re.search(r"[A-Za-z]", line):
            return re.sub(r"\s+", " ", line).rstrip(".")
    return None


def summary_of(path, txt=None):
    """The author's own one-liner: a Python module docstring's first line, or a shell script's first
    comment line with words in it (skipping the shebang and ruler lines). `txt` is the file's text
    when it was read already (from the index)."""
    if txt is None:
        try:
            txt = path.read_text(errors="replace")
        except OSError:
            return "_(unreadable)_"
    if path.suffix == ".sh":
        comments = [l.lstrip("#") for l in txt.splitlines()[:40]
                    if l.startswith("#") and not l.startswith("#!")]
        return _first_text(comments) or "_(no header comment)_"
    try:
        doc = ast.get_docstring(ast.parse(txt))
    except (SyntaxError, ValueError):
        # Syntax newer than the running interpreter (3.6 under the hook's fallback) must not change
        # the index, so read the leading docstring directly.
        m = _LEADING_DOC.match(txt)
        if not m:
            return "_(unparseable)_"
        doc = m.group(2)
    if not doc:
        return "_(no module docstring)_"
    return _first_text(doc.splitlines()) or "_(empty docstring)_"


def is_cli(path, txt=None):
    if path.suffix == ".sh":
        return True
    txt = path.read_text(errors="replace") if txt is None else txt
    return "argparse" in txt or '__name__ == "__main__"' in txt or "__name__ == '__main__'" in txt


#: a script-like file name in a document, taken whole: `extract_and_plot.py` is one name, so it never
#: counts as a mention of `plot.py`. A path prefix (`tools/`) ends at the slash, so it does not matter.
_NAME = re.compile(r"(?<![\w-])([\w-]+\.(?:py|sh))(?!\w)")


def names_in(text):
    return set(_NAME.findall(text))


def namers(filename, names_by_doc):
    """Which agent-facing documents name this script, as `tools/foo.py` or a bare `foo.py`."""
    return [label for label, names in names_by_doc.items() if filename in names]


def _label(rel):
    if rel.startswith(".claude/skills/"):
        return "skill:" + rel.split("/")[2]
    if rel.startswith(".claude_memory/"):
        return "memory:" + Path(rel).stem
    if rel.startswith((".githooks/", ".claude/hooks/")):
        return "hook:" + Path(rel).name
    return rel


def collect(root=REPO, out_rel=DEFAULT_OUT):
    files = git_ls(root)
    corpus = {}
    for rel in files:
        # The output must not be part of the input: an index written into a scanned folder would
        # name every script on the next run (adapter-kit's second run fell from 18 orphans to 0).
        if rel == out_rel or not any(fnmatch.fnmatchcase(rel, g) and rel.count("/") == g.count("/")
                                     for g in DOC_GLOBS):
            continue
        try:
            corpus[_label(rel)] = names_in((root / rel).read_text(errors="replace"))
        except OSError:
            continue
    rows = []
    for rel in sorted(files):
        if not rel.startswith(SCAN) or not rel.endswith(SUFFIXES):
            continue
        p = root / rel
        if p.name == "__init__.py" or not p.is_file():
            continue
        rows.append({"rel": rel, "name": p.name, "summary": summary_of(p), "cli": is_cli(p),
                     "namers": namers(p.name, corpus)})
    return rows


def _row(r):
    kind = "CLI" if r["cli"] else "lib"
    nm = ", ".join("`%s`" % x for x in r["namers"][:3]) or "**ORPHAN**"
    if len(r["namers"]) > 3:
        nm += " +%d" % (len(r["namers"]) - 3)
    return "| `%s` | %s | %s | %s |" % (r["rel"], kind, r["summary"].replace("|", "\\|"), nm)


def render(rows):
    orphans = [r for r in rows if not r["namers"]]
    n_cli = sum(1 for r in rows if r["cli"])
    out = [
        "# A2MC Tool Index (GENERATED; do not hand-edit)",
        "",
        "**Regenerate:** `python tools/generate_tool_index.py`",
        "",
        "Every script in `tools/` and `scripts/`, with the first line of its own docstring or header "
        "comment, and **which agent-facing document or hook names it**. A script named by no skill, "
        "memory, reference doc, phase `CLAUDE.md`, top-level doc or hook is an **ORPHAN**: a candidate to be cited "
        "from the skill that should own it, or to be retired. `tools_reference.md` is the hand-written "
        "narrative reference for a subset; this is the complete one-line lookup.",
        "",
        "**%d scripts** (%d CLI, %d library) · **%d orphans** (%d %%)" % (
            len(rows), n_cli, len(rows) - n_cli, len(orphans), 100 * len(orphans) // max(1, len(rows))),
        "",
        "---",
        "",
        "## Orphans",
        "",
    ]
    if orphans:
        out += ["| script | | summary | named by |", "|---|---|---|---|"] + [_row(r) for r in orphans]
    else:
        out.append("_None: every script is named by at least one agent-facing document._")
    out += ["", "---", "", "## All scripts, by purpose", ""]
    used = set()
    groups = [(p, t, [r for r in rows if r["name"].startswith(p)]) for p, t in GROUPS]
    for _p, title, grp in groups + [("", "Other", None)]:
        if grp is None:
            grp = [r for r in rows if r["rel"] not in used]
        if not grp:
            continue
        used |= {r["rel"] for r in grp}
        out += ["### " + title, "", "| script | | summary | named by |", "|---|---|---|---|"]
        out += [_row(r) for r in grp] + [""]
    return "\n".join(out) + "\n"


#: words too common in script names and summaries to say what a script is about.
COMMON = frozenset("""a an and are as at be by case cases check each every file files for from generate get in is
it its make new of on one or per py run script scripts sh test that the this to tool tools use with""".split())


def words(text):
    """The telling words of a name or a summary: lower case, three letters or more, not common ones.
    A plural matches its singular (`figures` and `figure`)."""
    out = set()
    for w in re.findall(r"[A-Za-z][A-Za-z0-9]+", text.replace("_", " ").replace("-", " ").lower()):
        if len(w) >= 3 and w not in COMMON:
            out.add(w[:-1] if w.endswith("s") and len(w) > 4 else w)
    return out


def alike(name, pairs, limit=6):
    """The (script, summary) pairs that share telling words with `name`, best first. A script must
    share two words, or one word that is in its own file name; ties go to the shorter path."""
    want = words(Path(name).stem)
    scored = []
    for rel, summary in pairs:
        in_name = want & words(Path(rel).stem)
        shared = in_name | (want & words(summary))
        if len(shared) >= 2 or in_name:
            scored.append((-len(in_name), -len(shared), len(rel), rel, summary))
    return [(rel, summary) for _a, _b, _c, rel, summary in sorted(scored)[:limit]]


#: one script row of a written index: its path and its summary.
INDEX_ROW = re.compile(r"^\| `((?:tools|scripts)/[^`]+)` \| (?:CLI|lib) \| (.*) \| [^|]*\|$")


def index_pairs(text):
    """(script, summary) for every script row of a written index, each script once."""
    seen, out = set(), []
    for line in text.splitlines():
        m = INDEX_ROW.match(line)
        if m and m.group(1) not in seen:
            seen.add(m.group(1))
            out.append((m.group(1), m.group(2).replace("\\|", "|")))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=DEFAULT_OUT, help="repo-relative output (default %(default)s)")
    ap.add_argument("--check", action="store_true", help="exit 1 if --out no longer matches the tree")
    ap.add_argument("--orphans", action="store_true", help="print only the orphan list")
    ap.add_argument("--like", metavar="NAME", help="print the indexed scripts that share words with NAME")
    a = ap.parse_args(argv)

    out_rel = a.out
    rows = collect(REPO, out_rel)
    orphans = [r for r in rows if not r["namers"]]
    if a.like:
        found = alike(a.like, [(r["rel"], r["summary"]) for r in rows])
        print("%d indexed script(s) share words with %s:" % (len(found), a.like))
        for rel, summary in found:
            print("  %-52s %s" % (rel, summary[:80]))
        return 0
    if a.orphans:
        print("%d orphan(s) of %d script(s), named by no agent-facing document or hook:" % (len(orphans), len(rows)))
        for r in orphans:
            print("  %-52s %s" % (r["rel"], r["summary"][:80]))
        return 0

    new = render(rows)
    out = REPO / out_rel
    if a.check:
        old = out.read_text() if out.is_file() else ""
        if old != new:
            print("STALE: %s does not match the tree. Regenerate with:" % out_rel)
            print("  python tools/generate_tool_index.py --out %s" % out_rel)
            return 1
        print("index up to date (%d scripts, %d orphans)" % (len(rows), len(orphans)))
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(new)
    print("wrote %s: %d scripts, %d orphans (%d %%)" % (
        out_rel, len(rows), len(orphans), 100 * len(orphans) // max(1, len(rows))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
