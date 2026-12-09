#!/usr/bin/env python3
"""What a script WRITES, DELETES and EXECUTES, read from its code: the lines to know before running it.

visibility: public

WHY. Running a script safely needs its side effects, not every line of it. The rule this serves began
with two scripts run unread: a test whose `git config --unset` reached the enclosing repository, and a
setup script that renames a folder when run for real. Reading each script in full before every run
costs hundreds of lines per script and has to be repeated whenever the conversation is compacted, so
the reminder asking for it was read past. This prints the lines that matter in a few lines of output,
taken from the CODE and never from the header, because a header can be wrong or thin.

    python3 tools/script_effects.py tools/x.py scripts/y.sh     # the digest
    python3 tools/script_effects.py --json tools/x.py

WHAT IT REPORTS, one line per effect, as `L<line> [kind] <the code>`:

    write    a file or folder created, written, copied, moved, linked or its mode changed
    delete   a file or folder removed
    exec     a subprocess or shell command whose command is not a read-only git query
    git      a git command that changes a repository or its configuration
    submit   a scheduler submission or cancellation (sbatch, srun, scancel, qsub)
    env      the working directory or the environment changed (Python only)
    net      a network call

It then follows ONE call deep: each repository script this one names (`scripts/setup_clone.sh`,
`REPO / "tools" / "x.py"`) gets a one-line count of its own effects and its first few lines.

A script with none of these is reported READ-ONLY.

WHAT IT CANNOT SEE, so that READ-ONLY is read for what it is:
  * an effect more than one call away, or in an imported module;
  * a command or a path assembled at run time (`getattr`, a variable holding the verb, `eval`);
  * code quoted inside a string is read as code, so a test that holds a script as text, and this
    file's own patterns, are over-reported. The error is on the side of showing too much;
  * what a line writes TO: `write_text` under pytest's scratch folder and under the repository look
    the same here. The line is shown so the reader can tell.
It is a pattern scan, not an interpreter. Before EDITING a script, read the whole file.

Standard library only and Python 3.6 compatible: the hook that calls this runs under the system python3.

Author: Jing Tao with Claude on Perlmutter
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT_EXT = (".py", ".sh", ".bash")
#: Where a script named only by its basename is looked for. Listed, never walked.
FOLLOW_DIRS = ("tools", "scripts", ".claude/hooks", ".githooks", "tests", "phases")
MAX_LINES = 12          # effect lines printed per script
MAX_FOLLOWED = 6        # followed scripts printed per script
WINDOW = 4              # a call's arguments often sit on the lines after it

#: A git verb that changes nothing: a query. A git command with only these is not an effect.
GIT_READ = ("diff", "log", "show", "ls-files", "ls-tree", "rev-parse", "rev-list", "status", "grep",
            "hash-object", "check-ignore", "cat-file", "describe", "blame", "merge-base", "ls-remote",
            "for-each-ref", "symbolic-ref", "shortlog", "name-rev", "var", "version", "merge-tree")
GIT_WRITE = ("config", "init", "commit", "add", "push", "pull", "fetch", "checkout", "switch", "reset",
             "rm", "mv", "worktree", "update-index", "clean", "stash", "clone", "merge", "rebase",
             "cherry-pick", "tag", "branch", "remote", "restore", "apply", "am", "gc", "submodule")
_GIT_ANY = re.compile(r"""\bgit\b["',\s\[\]]*(?:-C["',\s]+[^,\]\s]+[,\s]+)?["',\s]*([a-z][a-z-]+)""")
#: `git config --get x`, `git branch --show-current`, `git remote -v`, `git tag -l`, `git stash list`:
#: a changing verb used as a query.
_GIT_QUERY_FORM = re.compile(r"""\b(?:config["',\s]+(?:--local["',\s]+|--global["',\s]+)?--(?:get|list|show-origin|name-only|get-regexp)
                                 |branch["',\s]+(?:--show-current|--list|-a\b|-r\b|-v)
                                 |remote["',\s]+(?:-v|get-url|show)
                                 |tag["',\s]+(?:-l|--list)
                                 |stash["',\s]+list
                                 |worktree["',\s]+list)""", re.X)

PY = (
    ("delete", re.compile(r"\b(?:os\.(?:remove|unlink|rmdir|removedirs)|shutil\.rmtree)\s*\(|\.(?:unlink|rmdir)\s*\(")),
    ("write", re.compile(r"\.write_(?:text|bytes)\s*\(|\bopen\s*\([^)\n]*,\s*[\"'][wax+][bt+]*[\"']"
                         r"|\bos\.(?:makedirs|mkdir|rename|replace|symlink|link|chmod|chown|utime)\s*\("
                         r"|\bshutil\.(?:copy|copy2|copyfile|copytree|move|chown)\s*\("
                         r"|\.(?:mkdir|symlink_to|touch|chmod)\s*\("
                         r"|\b(?:np|numpy)\.save\w*\s*\(|\.to_(?:csv|netcdf|json|pickle)\s*\(|\.savefig\s*\(")),
    ("submit", re.compile(r"\b(?:sbatch|scancel|srun|qsub|salloc)\b")),
    ("exec", re.compile(r"\bsubprocess\.\w+\s*\(|\bos\.(?:system|popen|exec\w*|spawn\w*)\s*\(|\bPopen\s*\(")),
    ("env", re.compile(r"\bos\.(?:chdir|putenv|unsetenv)\s*\(|\bos\.environ\s*\[[^\]]+\]\s*=|\bos\.environ\.(?:update|pop|setdefault)\s*\(")),
    ("net", re.compile(r"\burllib\.request\.|\brequests\.(?:get|post|put|delete|head)\s*\(|\bsocket\.socket\s*\(|\bhttp\.client\.")),
)
_SH_CMD = r"(?:^|[;&|(]|\$\(|`|\bthen\b|\bdo\b|\belse\b|&&|\|\|)\s*(?:sudo\s+|command\s+|exec\s+|env\s+(?:\w+=\S+\s+)*)?"
SH = (
    ("delete", re.compile(_SH_CMD + r"(?:rm|rmdir|unlink|shred)\b")),
    ("write", re.compile(_SH_CMD + r"(?:mv|cp|ln|mkdir|touch|chmod|chown|tee|install|rsync|truncate|dd)\b"
                         r"|\bsed\s+(?:-\w*\s+)*-\w*i\b"
                         r"|(?<![0-9&<>])>>?\s*(?!&|/dev/null|/dev/std)[\w\"'$./~{-]")),
    ("submit", re.compile(_SH_CMD + r"(?:sbatch|scancel|srun|qsub|salloc)\b")),
    ("net", re.compile(_SH_CMD + r"(?:curl|wget|scp|ssh|pip3?|conda)\b")),
)
#: A quoted shell string is text, not a command: `echo "mv a b -> c"` moves nothing. Its content is
#: blanked before matching, and the quotes kept so that a redirect to a quoted path still shows.
_SH_STRING = re.compile(r""""(?:\\.|\$\([^)]*\)|[^"\\])*"|'[^']*'""")


def _sh_blank_strings(line):
    def keep_substitutions(m):
        inner = " ".join(re.findall(r"\$\([^)]*\)", m.group(0)))
        return '"%s"' % inner
    return _SH_STRING.sub(keep_substitutions, line)
#: A token that names a script: a path ending in a script suffix, in code or in a string.
_NAMED = re.compile(r"""([A-Za-z0-9_.$/{}~-]*[A-Za-z0-9_-]\.(?:py|sh|bash))\b""")


def rel(path, root=None):
    p, r = os.path.realpath(path), os.path.realpath(root or ROOT)
    return p[len(r) + 1:] if p.startswith(r + os.sep) else path


def _git_kind(window):
    """'git' when the text holds a git command that changes something, 'read' when every git command
    in it is a query, None when it holds none."""
    verbs = [m for m in _GIT_ANY.finditer(window)]
    if not verbs:
        return None
    for m in verbs:
        v = m.group(1)
        if v in GIT_WRITE and not _GIT_QUERY_FORM.search(window[m.start(1):m.start(1) + 80]):
            return "git"
        if v not in GIT_READ and v not in GIT_WRITE:
            return "git"            # an unknown verb is reported, never assumed harmless
    return "read"


def _py_code_lines(text):
    """(lineno, line) for the lines of a Python file that are code: not a comment, not inside a
    docstring or another statement-level string."""
    out, in_doc, quote = [], False, ""
    for i, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if in_doc:
            if quote in s:
                in_doc = False
            continue
        if not s or s.startswith("#"):
            continue
        m = re.match(r"""^[rRbBuUfF]{0,2}(\"\"\"|''')""", s)
        if m:
            quote = m.group(1)
            if s.count(quote) < 2:
                in_doc = True
            continue
        out.append((i, line))
    return out


def _sh_code_lines(text):
    out, heredoc = [], None
    for i, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if heredoc:
            if s == heredoc:
                heredoc = None
            continue
        if not s or s.startswith("#"):
            continue
        m = re.search(r"<<-?\s*['\"]?([A-Za-z_][A-Za-z0-9_]*)['\"]?", line)
        out.append((i, line))
        if m:
            heredoc = m.group(1)
    return out


def scan(path):
    """[(lineno, kind, code)] for the effect lines of one script. [] when it has none or cannot be read."""
    try:
        with open(path, errors="replace") as fh:
            text = fh.read()
    except OSError:
        return []
    is_py = path.endswith(".py") or text.startswith("#!") and "python" in text.split("\n", 1)[0]
    lines = _py_code_lines(text) if is_py else _sh_code_lines(text)
    # A shell function that runs its arguments (`do_or_echo git config ...`, `run mv a b`) is a
    # wrapper: the word after it is the command. Its own name is dropped before matching.
    wrappers = sorted(set(re.findall(r"^\s*(?:function\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*\(\)\s*\{?", text, re.M)))
    unwrap = re.compile(r"(^|[;&|(]\s*|\$\(\s*|\b(?:then|do|else)\s+|&&\s*|\|\|\s*)(?:%s)\s+(?=[A-Za-z./])"
                        % "|".join(re.escape(w) for w in wrappers)) if wrappers and not is_py else None
    out = []
    for n, (i, line) in enumerate(lines):
        code = line.strip()
        window = " ".join(l.strip() for _i, l in lines[n:n + WINDOW])
        kind = None
        if is_py:
            for k, rx in PY:
                if rx.search(code):
                    kind = k
                    break
            if kind == "exec":
                g = _git_kind(window)
                kind = {"git": "git", "read": None}.get(g, "exec")
                if kind == "exec" and PY[2][1].search(window):
                    kind = "submit"
            elif kind is None and re.search(r"""[\"']git[\"']""", code):
                kind = "git" if _git_kind(window) == "git" else None
        else:
            body = _sh_blank_strings(re.sub(r"\s+#.*$", "", code))
            if unwrap:
                body = unwrap.sub(r"\1", body)
            g = _git_kind(body) if re.search(_SH_CMD + r"git\b", body) else None
            if g == "git":
                kind = "git"
            else:
                for k, rx in SH:
                    if rx.search(body):
                        kind = k
                        break
        if kind:
            out.append((i, kind, code))
    return out


_RUNS_SOMETHING = re.compile(r"\bsubprocess\.|\bos\.(?:system|popen|exec|spawn)|\bPopen\s*\("
                             r"|\bimportlib\.|\brunpy\.|(?:^|\s)(?:bash|sh|source|python[0-9.]*|\.)\s")


def followed(path, root=None):
    """The repository scripts this one names IN CODE, resolved without walking the tree. [abs paths]

    Only a script that executes something is followed: a checker that merely names another tool in
    a message runs nothing of it."""
    try:
        with open(path, errors="replace") as fh:
            text = fh.read()
    except OSError:
        return []
    is_py = path.endswith(".py") or text.startswith("#!") and "python" in text.split("\n", 1)[0]
    code = [l for _i, l in (_py_code_lines(text) if is_py else _sh_code_lines(text))]
    if not _RUNS_SOMETHING.search("\n".join(code)):
        return []
    keep = []
    for n, line in enumerate(code):
        near = "\n".join(code[max(0, n - 1):n + WINDOW])
        if _RUNS_SOMETHING.search(near) or re.match(r"^[A-Z][A-Z0-9_]*\s*=", line):
            keep.append(line)
    text = "\n".join(keep)
    root = root or ROOT
    here, me, found = os.path.dirname(os.path.abspath(path)), os.path.realpath(path), []
    listing = {}
    for d in FOLLOW_DIRS:
        try:
            listing[d] = set(os.listdir(os.path.join(root, d)))
        except OSError:
            listing[d] = set()
    for tok in _NAMED.findall(text):
        tok = tok.strip("\"'")
        base = os.path.basename(tok)
        cands = []
        if "$" not in tok and "{" not in tok:
            cands += [os.path.join(root, tok), os.path.join(here, tok)]
        cands += [os.path.join(root, d, base) for d in FOLLOW_DIRS if base in listing[d]]
        for c in cands:
            c = os.path.realpath(c)
            if os.path.isfile(c) and c != me and c.endswith(SCRIPT_EXT) and c not in found \
                    and c.startswith(os.path.realpath(root) + os.sep):
                found.append(c)
                break
    return found


def effects(path, root=None):
    """{'path', 'lines': [(n, kind, code)], 'followed': [{'path', 'counts', 'lines'}]} for one script.

    `root` is the repository the script belongs to, when it is not the one this tool lives in."""
    out = {"path": rel(path, root), "lines": scan(path), "followed": []}
    for f in followed(path, root):
        ls = scan(f)
        if ls:
            counts = {}
            for _n, k, _c in ls:
                counts[k] = counts.get(k, 0) + 1
            out["followed"].append({"path": rel(f, root), "counts": counts, "lines": ls})
    return out


def is_read_only(e):
    return not e["lines"] and not e["followed"]


def render(e, max_lines=MAX_LINES):
    """The digest of one script, as lines of text."""
    if is_read_only(e):
        return ["  %s: READ-ONLY (no write, delete, subprocess, scheduler or repository-changing line "
                "found, one call deep)" % e["path"]]
    out = ["  %s:" % e["path"]] if e["lines"] else ["  %s: no effect line of its own" % e["path"]]
    for n, kind, code in e["lines"][:max_lines]:
        out.append("    L%-4d [%s] %s" % (n, kind, code[:104]))
    if len(e["lines"]) > max_lines:
        out.append("    ... and %d more effect line(s)" % (len(e["lines"]) - max_lines))
    for f in e["followed"][:MAX_FOLLOWED]:
        c = ", ".join("%d %s" % (v, k) for k, v in sorted(f["counts"].items()))
        out.append("    calls or names %s (%s):" % (f["path"], c))
        for n, kind, code in f["lines"][:3]:
            out.append("      L%-4d [%s] %s" % (n, kind, code[:100]))
    if len(e["followed"]) > MAX_FOLLOWED:
        out.append("    ... and %d more script(s) with effects named here" % (len(e["followed"]) - MAX_FOLLOWED))
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    as_json = "--json" in argv
    paths = [a for a in argv if not a.startswith("--")]
    if not paths:
        print(__doc__.strip().splitlines()[0])
        print("usage: script_effects.py [--json] <script> [<script> ...]")
        return 2
    missing = [p for p in paths if not os.path.isfile(p)]
    if missing:
        print("no such file: %s" % ", ".join(missing))
        return 2
    found = [effects(p) for p in paths]
    if as_json:
        print(json.dumps(found, indent=1))
        return 0
    print("EFFECTS, read from the code (it cannot see an effect built at run time or more than one call away):")
    for e in found:
        print("\n".join(render(e)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
