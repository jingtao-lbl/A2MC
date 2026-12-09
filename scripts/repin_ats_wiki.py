#!/usr/bin/env python3
"""repin_ats_wiki.py -- carry the ATS codebase wiki to another ATS commit, re-pinning every citation.

visibility: public

The ATS member of the per-model knowledge-base tool family. `tools/kb_patch.py` re-anchors citations
through a line diff, which is the right tool for a fix on top of a profile's commit. ATS's move to a
case's commit can need more: the new commit may be an ANCESTOR of the wiki's (a published case ran an
older build), and between them sits ATS's clang-format commit, which reflowed 400+ files, so nearly
every cited line sits inside a whitespace-only hunk and a line diff calls it "changed".

So the citation is mapped through a TOKEN alignment instead: each version of a cited file is split
into identifier, number and punctuation tokens with whitespace dropped, the two token streams are
aligned with difflib, and the cited line goes wherever its tokens went. A reflow moves tokens between
lines without changing them, so it re-pins cleanly; a substantive edit leaves some of the cited
line's tokens unmatched, and the citation is reported for a hand review instead of being trusted.

Citations read: `path/File.cc:NNN`, `File.cc:NNN-MMM`, `File.cc:NNN,MMM` (a bare file name is
resolved when it is unique in the tree). Pages are written to a NEW directory; the old one is not
touched. Each page's `**Source pin:**` line names the new commit.

Statuses per citation:
  same      every token of the cited line(s) matched, in the same order, and the line text is identical
  moved     every token matched; only the line number or the whitespace changed
  changed   some tokens of the cited line did not match: review the claim against the new source
  gone      the file does not exist at the new commit, or the cited lines were deleted
  unresolved the file is not in the old tree, or a bare name matches several files

The report also lists every cited file that differs beyond whitespace between the two commits,
with the pages citing it: a claim can sit beside its citation rather than on the cited line, so
those pages are re-read against the new source whatever their citations' statuses say.

usage: repin_ats_wiki.py --repo ATS_GIT_CLONE --from OLD --to NEW --wiki-in DIR --wiki-out DIR
                         [--report REPORT.json] [--today YYYY-MM-DD]

Author: Jing Tao with Claude
"""
from __future__ import annotations

import argparse
import datetime as _dt
import difflib
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

CITE = re.compile(
    r"(?P<path>(?<![\w./-])[A-Za-z0-9_][A-Za-z0-9_./-]*\.(?:cc|hh|cpp|hpp|h|xml|py|cmake|txt))"
    r":(?P<lines>\d+(?:[-–]\d+)?(?:,\d+(?:[-–]\d+)?)*)")
TOKEN = re.compile(r"\w+|[^\w\s]")


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                          text=True, errors="replace").stdout


class Tree:
    def __init__(self, repo: Path, commit: str):
        self.repo, self.commit = repo, commit
        self.files = set(git(repo, "ls-tree", "-r", "--name-only", commit).split("\n")) - {""}
        self.by_base: dict[str, list[str]] = defaultdict(list)
        for f in self.files:
            self.by_base[f.rsplit("/", 1)[-1]].append(f)

    def resolve(self, text: str) -> str | None:
        """A full path, else a unique path SUFFIX (`column_integrators/X.hh`, a bare `X.cc`)."""
        if text in self.files:
            return text
        hits = [f for f in self.by_base.get(text.rsplit("/", 1)[-1], [])
                if f == text or f.endswith("/" + text)]
        return hits[0] if len(hits) == 1 else None


def _tokens(src: str):
    toks, lines = [], []
    for n, line in enumerate(src.split("\n"), 1):
        for t in TOKEN.findall(line):
            toks.append(t)
            lines.append(n)
    return toks, lines


@lru_cache(maxsize=None)
def _alignment(repo: str, old: str, path_old: str, new: str, path_new: str):
    a = git(Path(repo), "show", f"{old}:{path_old}")
    b = git(Path(repo), "show", f"{new}:{path_new}")
    ta, la = _tokens(a)
    tb, lb = _tokens(b)
    m = {}
    for blk in difflib.SequenceMatcher(None, ta, tb, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            m[blk.a + k] = blk.b + k
    first_tok = {}
    for i, n in enumerate(la):
        first_tok.setdefault(n, i)
    return {"ta": ta, "la": la, "tb": tb, "lb": lb, "map": m, "first": first_tok,
            "a_lines": a.split("\n"), "b_lines": b.split("\n")}


def map_line(al: dict, n: int, end: bool):
    """Map line n of the old file; returns (new line or None, all tokens matched?, identical?)."""
    idx = [i for i, ln in enumerate(al["la"]) if ln == n] if n in al["first"] else []
    if not idx:  # a blank or comment-only-punctuation line: anchor on the next token
        nxt = [i for i, ln in enumerate(al["la"]) if ln > n][:1]
        if not nxt or nxt[0] not in al["map"]:
            return None, False, False
        return al["lb"][al["map"][nxt[0]]], True, False
    mapped = [al["map"][i] for i in idx if i in al["map"]]
    if not mapped:
        return None, False, False
    full = len(mapped) == len(idx) and mapped == list(range(mapped[0], mapped[0] + len(mapped)))
    new_n = al["lb"][mapped[-1] if end else mapped[0]]
    same = full and al["a_lines"][n - 1].strip() == al["b_lines"][new_n - 1].strip()
    return new_n, full, same


def repin_citation(old_tree: Tree, new_tree: Tree, path_text: str, lines_text: str):
    p_old = old_tree.resolve(path_text)
    if p_old is None:
        return None, "unresolved", []
    p_new = p_old if p_old in new_tree.files else None
    if p_new is None:
        return None, "gone", []
    al = _alignment(str(old_tree.repo), old_tree.commit, p_old, new_tree.commit, p_new)
    out_parts, statuses, detail = [], [], []
    for part in lines_text.split(","):
        ends = re.split(r"[-–]", part)
        sep = "-" if "-" in part else ("–" if "–" in part else "")
        new_ends = []
        for j, e in enumerate(ends):
            n = int(e)
            nn, full, same = map_line(al, n, end=(j == len(ends) - 1 and len(ends) > 1))
            if nn is None:
                statuses.append("gone")
                new_ends.append(e)
                detail.append({"old_line": n, "old_text": al["a_lines"][n - 1].strip()
                               if n <= len(al["a_lines"]) else ""})
                continue
            statuses.append("same" if same and nn == n else ("moved" if full else "changed"))
            if not full:
                detail.append({"old_line": n, "new_line": nn,
                               "old_text": al["a_lines"][n - 1].strip(),
                               "new_text": al["b_lines"][nn - 1].strip()})
            new_ends.append(str(nn))
        out_parts.append(sep.join(new_ends))
    rank = ["unresolved", "gone", "changed", "moved", "same"]
    status = min(statuses, key=rank.index)
    return ",".join(out_parts), status, detail


def repin_page(text: str, old_tree: Tree, new_tree: Tree, records: list, page: str) -> str:
    def sub(m):
        new_lines, status, detail = repin_citation(old_tree, new_tree, m.group("path"),
                                                   m.group("lines"))
        records.append({"page": page, "citation": m.group(0), "status": status,
                        "new": f"{m.group('path')}:{new_lines}" if new_lines else None,
                        "detail": detail})
        return f"{m.group('path')}:{new_lines}" if new_lines else m.group(0)
    return CITE.sub(sub, text)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--repo", required=True, type=Path)
    ap.add_argument("--from", dest="old", required=True)
    ap.add_argument("--to", dest="new", required=True)
    ap.add_argument("--wiki-in", required=True, type=Path)
    ap.add_argument("--wiki-out", required=True, type=Path)
    ap.add_argument("--report", type=Path)
    ap.add_argument("--today", default=_dt.date.today().isoformat())
    a = ap.parse_args(argv)
    if a.wiki_out.exists():
        print(f"ERROR: {a.wiki_out} exists; a re-pin writes a NEW directory", file=sys.stderr)
        return 2
    old_tree, new_tree = Tree(a.repo, a.old), Tree(a.repo, a.new)
    new_desc = git(a.repo, "describe", "--tags", "--always", a.new).strip()
    new_short = git(a.repo, "rev-parse", "--short=8", a.new).strip()
    records: list = []
    pages = sorted(p for p in a.wiki_in.glob("**/*.md"))
    for src in pages:
        rel = src.relative_to(a.wiki_in)
        text = repin_page(src.read_text(), old_tree, new_tree, records, str(rel))
        text = re.sub(r"^\*\*Source pin:\*\*.*$",
                      f"**Source pin:** ATS commit `{new_short}` (`{new_desc}`)", text, count=1,
                      flags=re.M)
        text = re.sub(r"^\*\*Last verified:\*\*.*$", f"**Last verified:** {a.today}", text,
                      count=1, flags=re.M)
        dst = a.wiki_out / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(text)
    # Every cited file whose content differs beyond whitespace, with the pages citing it. A claim
    # can sit next to its citation rather than on the cited line, so this list, not the per-line
    # status, is what a reviewer reads to know which pages to re-check against the new source.
    cited: dict[str, set] = defaultdict(set)
    for r in records:
        p_old = old_tree.resolve(r["citation"].rsplit(":", 1)[0])
        if p_old:
            cited[p_old].add(r["page"])
    substantive = {}
    for f, pgs in sorted(cited.items()):
        if f not in new_tree.files:
            substantive[f] = {"status": "gone", "pages": sorted(pgs)}
            continue
        al = _alignment(str(a.repo), a.old, f, a.new, f)
        lost, added = len(al["ta"]) - len(al["map"]), len(al["tb"]) - len(al["map"])
        if lost or added:
            substantive[f] = {"tokens_only_in_from": lost, "tokens_only_in_to": added,
                              "pages": sorted(pgs)}
    counts = Counter(r["status"] for r in records)
    by_page = defaultdict(Counter)
    for r in records:
        by_page[r["page"]][r["status"]] += 1
    report = {"from": a.old, "to": a.new, "pages": len(pages), "citations": len(records),
              "counts": dict(counts), "by_page": {k: dict(v) for k, v in by_page.items()},
              "review": [r for r in records if r["status"] in ("changed", "gone", "unresolved")],
              "files_changed_beyond_whitespace": substantive}
    if a.report:
        a.report.write_text(json.dumps(report, indent=2) + "\n")
    print(f"re-pinned {len(pages)} pages, {len(records)} citations: "
          + ", ".join(f"{k} {counts.get(k, 0)}" for k in ("same", "moved", "changed", "gone",
                                                           "unresolved")))
    print(f"{len(substantive)} of {len(cited)} cited files differ beyond whitespace; re-read every "
          f"page citing one: {sorted({p for v in substantive.values() for p in v['pages']})}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
