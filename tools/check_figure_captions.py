#!/usr/bin/env python3
"""Every figure added to a phase folder carries its own caption and names its script, in git, in the same commit.

visibility: public

WHY. `calibration-discipline` item 2 asks for a self-documenting `phase_results/{stem}/`: figure,
caption, generating script, data. The checks that existed did not hold a single figure to it.
`check_offline_log_evidence.py` looks at a stem only when a PHASE log is staged, so a stem paired
with a free-form log is never looked at, and it asks only whether the folder holds some `.md` or `.py`
anywhere, so one caption covers any number of uncaptioned figures and one script any number of
figures it never drew. Figures that bypass the agent's own plotting step (a batch job's outputs, a
`--figures-only` redraw, a script writing with `--out` into another stem) went in without captions,
were caught, and recurred.

A figure ADDED in the commit must have, in git (the index: tracked or staged):

  CAPTION   <name>.caption.md or <name>_caption.md beside it, or a NOTES.md / README.md /
            CAPTIONS.md in the same folder naming the file. A caption on disk but not staged does
            not count: the commit would ship the figure without it.
  SCRIPT    the script that drew it. Read from the figure's provenance stamp when it has one
            (`tools/figure_provenance.save_figure` writes it); otherwise from the caption, which must
            name a `.py` or `.sh` that resolves -- beside the figure, relative to it, in the case, or
            in the repo -- to a file git holds.

And no staged caption may still carry the draft marker `save_figure` writes into a new caption: a
draft has the provenance and none of the reading.

SCOPE. `--staged` (pre-commit check 36) BLOCKS on a figure the commit ADDS and on a staged draft
caption, and only warns on a figure it modifies, so figures committed before the rule are not
re-litigated; `--all` audits every tracked phase figure and reports, for a deliberate review.

    python3 tools/check_figure_captions.py --staged | --all | FILE ...

Exit 0 clean (warnings allowed), 1 a refusal.

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools.figure_provenance import DRAFT_MARKER, read_stamp  # noqa: E402

FIGURE = re.compile(r"^use_cases/[^/]+/memory/phase_results/.+\.png$")
CAPTION = re.compile(r"^use_cases/[^/]+/memory/phase_results/.+(\.caption\.md|_caption\.md|/(NOTES|README|CAPTIONS)\.md)$")
NOTES = ("NOTES.md", "README.md", "CAPTIONS.md")
SCRIPT_TOKEN = re.compile(r"[\w.\-/{}<>]*[\w-]+\.(?:py|sh)\b")


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True).stdout


def index_files(root: Path = ROOT) -> set[str]:
    """Every path in the index (tracked or staged), repo-relative POSIX."""
    return set(_git(root, "ls-files", "--cached").splitlines())


def index_text(rel: str, root: Path = ROOT) -> str:
    """A file's content as staged (the index), so an unstaged edit is not credited."""
    return _git(root, "show", f":{rel}")


def caption_of(rel: str, index: set[str], root: Path = ROOT) -> tuple[str | None, str]:
    """(the caption file that covers this figure, its staged text), or (None, '')."""
    p = Path(rel)
    for c in (p.with_suffix(".caption.md").as_posix(), p.with_name(p.stem + "_caption.md").as_posix()):
        if c in index:
            return c, index_text(c, root)
    for n in NOTES:
        note = (p.parent / n).as_posix()
        if note in index:
            text = index_text(note, root)
            if p.name in text:
                return note, text
    return None, ""


def caption_problem(rel: str, index: set[str], root: Path = ROOT) -> str | None:
    """Why this figure has no caption in git, or None."""
    if caption_of(rel, index, root)[0]:
        return None
    p = Path(rel)
    on_disk = [c for c in (p.with_suffix(".caption.md"), p.with_name(p.stem + "_caption.md"))
               if (root / c).is_file()]
    if on_disk:
        return f"{rel}: its caption `{on_disk[0].name}` is on disk but not staged"
    return (f"{rel}: no caption. Add `{p.stem}.caption.md` beside it (what it shows, how to read it, "
            f"provenance), or name the file in the folder's NOTES.md")


def _resolves(token: str, rel: str, index: set[str]) -> bool:
    """Does a script name from a caption resolve to a file git holds?"""
    parts = Path(rel).parts                      # use_cases/<Model>_<Case>/memory/phase_results/<stem>/...
    fig_dir, case_dir = Path(rel).parent, Path(*parts[:2])
    stem_dir = Path(*parts[:5]) if len(parts) > 5 else fig_dir
    for base in (fig_dir, stem_dir, case_dir, case_dir / "memory", Path(".")):
        cand = os.path.normpath((base / token).as_posix())
        if cand in index:
            return True
    return False


def script_problem(rel: str, index: set[str], root: Path = ROOT) -> str | None:
    """Why this figure names no script git holds, or None."""
    stamp = read_stamp(root / rel)
    if stamp:
        s = stamp.get("script", "")
        return None if s in index else f"{rel}: its stamp names `{s}`, which is not in git; stage the script"
    _cap, text = caption_of(rel, index, root)
    if any(_resolves(t, rel, index) for t in SCRIPT_TOKEN.findall(text)):
        return None
    return (f"{rel}: names no script git holds. Draw it with tools/figure_provenance.save_figure (which "
            f"stamps the script), or name its `.py` in the caption's provenance and stage it")


def draft_problem(rel: str, root: Path = ROOT) -> str | None:
    """Why this staged caption cannot be committed yet, or None."""
    if DRAFT_MARKER in index_text(rel, root):
        return (f"{rel}: still a caption DRAFT. Write the finding sentence, what the figure shows and how "
                f"to read it, check each label against its Arguments, then delete the marker line")
    return None


def staged(root: Path = ROOT) -> tuple[list[str], list[str], list[str]]:
    """(figures ADDED, figures MODIFIED, captions added or modified) in the staged diff."""
    out = _git(root, "diff", "--cached", "--name-status", "--diff-filter=AM")
    added, modified, captions = [], [], []
    for line in out.splitlines():
        status, _, path = line.partition("\t")
        if FIGURE.match(path):
            (added if status.startswith("A") else modified).append(path)
        elif CAPTION.match(path):
            captions.append(path)
    return added, modified, captions


def judge(added, modified, captions, index, root: Path = ROOT) -> tuple[list[str], list[str]]:
    errors = [m for f in added for m in (caption_problem(f, index, root), script_problem(f, index, root)) if m]
    errors += [m for c in captions if (m := draft_problem(c, root))]
    warnings = [m for f in modified if (m := caption_problem(f, index, root))]
    return errors, warnings


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", help="figures to check (repo-relative)")
    ap.add_argument("--staged", action="store_true", help="figures and captions in the staged diff")
    ap.add_argument("--all", action="store_true", help="audit every tracked phase figure")
    a = ap.parse_args(argv)
    index = index_files()
    if a.staged:
        added, modified, captions = staged()
    elif a.all:
        added, modified, captions = sorted(f for f in index if FIGURE.match(f)), [], []
    else:
        added, modified, captions = [Path(f).as_posix() for f in a.files], [], []
    errors, warnings = judge(added, modified, captions, index)
    for m in errors:
        print("ERROR  " + m)
    for m in warnings:
        print("warn   " + m + " (modified, not added: not blocking)")
    n = len(added) + len(modified)
    if errors:
        print(f"check_figure_captions: {len(errors)} refusal(s) over {n} figure(s) and {len(captions)} caption(s)")
        return 1
    print(f"check_figure_captions: {n} figure(s) and {len(captions)} caption(s) checked, {len(warnings)} warning(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
