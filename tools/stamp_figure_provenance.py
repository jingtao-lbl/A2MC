#!/usr/bin/env python3
# visibility: public
"""Which version of its script drew this figure, and has the computation changed since?

    python tools/stamp_figure_provenance.py stamp <figure.png> [--script <plot.py>]
    python tools/stamp_figure_provenance.py check <phase_results/{stem}/ or a figure> [...]
    python tools/stamp_figure_provenance.py repair <caption.md or a folder> [...] [--write]

A figure's folder holds the figure, its caption and the script that drew it (`plotting`,
`calibration-log`). The script is edited afterwards for the next figure, and nothing says whether
this figure still matches it. `stamp` writes one line into the figure's caption,

    **Script version:** plot_x.py code 3f9a1c0b2d4e (2026-10-09)

where the code fingerprint is a hash of the script's tokens with comments and layout removed, so a
reworded comment does not make a figure stale and a changed computation does. `check` recomputes it
for every stamped caption and reports each figure whose script now computes something else (STALE),
or whose script is gone.

The stamp names a script in the caption's own folder by its file name, and any other (a tool under
`tools/`, a case's `scripts/`) by its path from the repository root, so `check` can find it: the name
is resolved from the caption's folder, then from the repository root. `repair` rewrites a stamp whose
bare name resolves to nothing to the one tracked file of that name whose current or committed version
has the stamp's fingerprint (among several, the one in the caption's own case), keeping the fingerprint
and date, so `check` can then say whether the figure is current; it writes only with `--write`, and
leaves a stamp that no file, or several outside its case, match.

The caption is `<figure name>.md` beside the figure, else the folder's `caption.md`. A caption `stamp`
creates carries a draft line (DRAFT_LINE) until the reading is written; a commit refuses it. The script is
`--script`, else the folder's only `.py`. A script that imports a helper is fingerprinted alone: a
change in the helper is not seen.

Exit 0 all current; 1 a figure is stale, its script missing, or (stamp) nothing could be stamped.
Dev log 20261009zh_Check_Spinup_Equilibrium_And_Figure_Provenance.

Author: Jing Tao with Claude on Perlmutter
"""
import argparse
import glob
import hashlib
import io
import os
import re
import subprocess
import sys
import tokenize
from datetime import date

STAMP = re.compile(r"^\*\*Script version:\*\*\s+(\S+)\s+code\s+([0-9a-f]{12}).*$", re.M)
#: A caption this tool creates is a DRAFT until someone writes what the figure shows: it carries this
#: line, and pre-commit checks 38 and 24 refuse a staged caption that still does (dev log 20261103k).
DRAFT_MARKER = "<!-- caption-draft:"
DRAFT_LINE = (DRAFT_MARKER + " write the bold finding sentence, what the figure shows and how to read it; "
              "then delete this line -->")
IMAGES = (".png", ".pdf", ".jpg", ".svg")
SKIP = (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT)


def code_fingerprint(text):
    """12 hex characters of the script's tokens, comments and layout removed.

    Each token is hashed by its type NAME, not its number: the numbers differ between Python versions
    (3.6 and 3.11 number them differently), and a stamp is written under one interpreter and checked
    under another (the end-of-turn hook runs the system python3, a plotting script `a2mc_env`'s). The
    walrus operator, which 3.6 tokenizes as ':' then '=', is joined back into one ':=' token, so a script
    using it hashes the same under both. A Python whose tokenizer splits another construct differently
    (3.12's f-strings) still gives another value.
    """
    try:
        raw = [t for t in tokenize.generate_tokens(io.StringIO(text).readline) if t.type not in SKIP]
        toks, i = [], 0
        while i < len(raw):
            t = raw[i]
            if (t.type == tokenize.OP and t.string == ":" and i + 1 < len(raw) and raw[i + 1].type == tokenize.OP
                    and raw[i + 1].string == "=" and raw[i + 1].start == t.end):
                toks.append(("OP", ":="))
                i += 2
                continue
            toks.append((tokenize.tok_name[t.type], t.string))
            i += 1
        body = repr(toks)
    except (tokenize.TokenError, IndentationError, SyntaxError):
        body = text
    return hashlib.sha256(body.encode("utf-8")).hexdigest()[:12]


def caption_of(figure):
    base = os.path.splitext(figure)[0] + ".md"
    folder = os.path.join(os.path.dirname(figure), "caption.md")
    return base if os.path.isfile(base) else (folder if os.path.isfile(folder) else base)


def repo_root(path):
    """The nearest directory at or above `path` holding `.git`, or None."""
    d = os.path.abspath(path if os.path.isdir(path) else os.path.dirname(path) or ".")
    while True:
        if os.path.exists(os.path.join(d, ".git")):
            return d
        up = os.path.dirname(d)
        if up == d:
            return None
        d = up


def stamp_name(script, cap):
    """The script's name on the stamp line: its file name beside the caption, else its repository path."""
    script, folder = os.path.abspath(script), os.path.abspath(os.path.dirname(cap) or ".")
    if os.path.dirname(script) == folder:
        return os.path.basename(script)
    root = repo_root(folder)
    base = root if root and script.startswith(root + os.sep) else folder
    return os.path.relpath(script, base)


def resolve(name, cap):
    """The file a stamp's script name points to, or None: from the caption's folder, then the repository root."""
    folder = os.path.dirname(cap) or "."
    here = os.path.join(folder, name)
    if os.path.isfile(here):
        return here
    root = repo_root(folder)
    there = os.path.join(root, name) if root else None
    return there if there and os.path.isfile(there) else None


def script_of(figure, given=None):
    if given:
        return given if os.path.isabs(given) or os.path.isfile(given) else os.path.join(os.path.dirname(figure), given)
    pys = sorted(glob.glob(os.path.join(os.path.dirname(figure) or ".", "*.py")))
    return pys[0] if len(pys) == 1 else None


def stamp(figure, script=None):
    given, script = script, script_of(figure, script)
    if not script or not os.path.isfile(script):
        n_py = len(glob.glob(os.path.join(os.path.dirname(figure) or ".", "*.py")))
        print("✘ %s: no script (pass --script; %s)" % (
            figure, "%s does not exist" % given if given else
            ("the folder holds several .py files" if n_py > 1 else "the folder holds no .py")))
        return 1
    cap = caption_of(figure)
    with open(script) as fh:
        line = "**Script version:** %s code %s (%s)" % (stamp_name(script, cap), code_fingerprint(fh.read()),
                                                         date.today().isoformat())
    text = open(cap).read() if os.path.isfile(cap) else "# %s\n\n%s\n" % (os.path.basename(figure), DRAFT_LINE)
    text = STAMP.sub(line, text) if STAMP.search(text) else text.rstrip("\n") + "\n\n" + line + "\n"
    with open(cap, "w") as fh:
        fh.write(text)
    print("✔ %s: %s" % (cap, line))
    return 0


def check(paths):
    caps = []
    for p in paths:
        if os.path.isdir(p):
            caps += sorted(glob.glob(os.path.join(p, "*.md")))
        elif p.endswith(IMAGES):
            caps.append(caption_of(p))
        else:
            caps.append(p)
    bad = n = 0
    for cap in caps:
        if not os.path.isfile(cap):
            continue
        for name, fp in STAMP.findall(open(cap).read()):
            n += 1
            script = resolve(name, cap)
            if not script:
                print("✘ %s: its script %s is gone (a shared script stamped by its bare name: `repair`)" % (cap, name))
                bad += 1
                continue
            now = code_fingerprint(open(script).read())
            if now != fp:
                print("✘ STALE %s: %s now computes something else (code %s, drawn with %s); redraw it"
                      % (cap, name, now, fp))
                bad += 1
    print("%d stamped figure caption(s) checked, %d stale or missing" % (n, bad))
    return 1 if bad else 0


def _git(root, *args):
    return subprocess.run(["git", "-C", root] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          universal_newlines=True).stdout


def _versions(root, rel):
    """The text of a tracked file now and at every commit that changed it."""
    texts = []
    if os.path.isfile(os.path.join(root, rel)):
        texts.append(open(os.path.join(root, rel)).read())
    for rev in _git(root, "log", "--format=%H", "--", rel).split():
        texts.append(_git(root, "show", "%s:%s" % (rev, rel)))
    return texts


def repair(paths, write=False):
    caps = []
    for p in paths:
        caps += sorted(glob.glob(os.path.join(p, "**", "*.md"), recursive=True)) if os.path.isdir(p) else [p]
    fixed = left = 0
    found = {}
    for cap in caps:
        if not os.path.isfile(cap):
            continue
        text = open(cap).read()
        new = text
        for m in STAMP.finditer(text):
            name, fp = m.group(1), m.group(2)
            if resolve(name, cap) or "/" in name:
                continue
            root = repo_root(cap)
            if not root:
                continue
            if (name, fp) not in found:
                tracked = [f for f in _git(root, "ls-files").splitlines() if os.path.basename(f) == name]
                found[(name, fp)] = [f for f in tracked
                                     if any(code_fingerprint(t) == fp for t in _versions(root, f))]
            hits = found[(name, fp)]
            case = re.match(r"(use_cases/[^/]+/)", os.path.relpath(os.path.abspath(cap), root))
            own = [h for h in hits if case and h.startswith(case.group(1))]
            if len(hits) > 1 and len(own) == 1:
                hits = own                       # copies of one script: the caption's own case drew it
            if len(hits) == 1:
                new = new.replace(m.group(0), m.group(0).replace(" %s code " % name, " %s code " % hits[0], 1), 1)
                print("%s %s: %s -> %s" % ("✔" if write else "would fix", cap, name, hits[0]))
                fixed += 1
            else:
                print("✘ %s: %s code %s matches %s" % (cap, name, fp, ", ".join(hits) if hits else "no tracked file"))
                left += 1
        if write and new != text:
            with open(cap, "w") as fh:
                fh.write(new)
    print("%d stamp(s) %s, %d left as they were" % (fixed, "repaired" if write else "repairable", left))
    return 1 if left else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("stamp")
    s.add_argument("figure")
    s.add_argument("--script")
    c = sub.add_parser("check")
    c.add_argument("paths", nargs="+")
    r = sub.add_parser("repair")
    r.add_argument("paths", nargs="+")
    r.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "stamp":
        return stamp(a.figure, a.script)
    if a.cmd == "check":
        return check(a.paths)
    if a.cmd == "repair":
        return repair(a.paths, a.write)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
