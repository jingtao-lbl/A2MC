#!/usr/bin/env python3
"""A report's figure names the script that produced it in its own caption, and the report carries no copy of that script.

visibility: public

THE RULE (`write-report`; Decision 2 of the checker-wiring plan, settled by the PI on 2026-10-27,
`memory/dev_logs_adapterkit/20261023o_Plan_Wire_The_Fourteen_Rarely_Run_Checkers_Into_Skills_Hooks_And_Memory.md` §8).
A report embeds a COPY of a figure whose canonical home is a phase folder, and it cites the script
that produced the figure rather than copying it. Two checks already hold the copy itself: check 20
(`tools/check_report_figure_freshness.py`) that it is byte-identical to its declared source, and
check 36 (`tools/check_figure_captions.py`) that the source carries a caption and names a script git
holds. This one holds the REPORT's side, for every figure embedded in a report:

  F1  ORIGIN. The figure is mapped to a source in the folder's `figure_sources.tsv`, or declared
      `# report-native` there. This is check 20's rule, read with check 20's own `read_manifest` and
      `read_native`; an unmapped figure is check 20's error, not a second one here, and is skipped.
  F2  THE PRODUCING SCRIPT RESOLVES. A mapped figure: from the source figure's provenance stamp
      (`tools/figure_provenance.read_stamp`), else from the source's caption by check 36's rules. A
      library tool's own stamp satisfies this, since a library tool is canonical by construction. A
      report-native figure: a script in the report folder, named by its stamp or by its caption.
  F3  THE CAPTION CITES IT, and only the caption counts: the bold **Figure N.** paragraph after the
      embed, which is where a reader looks. Naming a different script is an error, as is naming none.
  F4  NO COPY. The report folder holds no `.py` or `.sh` matching a mapped figure's producing script
      by name or by bytes. A report-native figure's own script is not a copy, and neither is the
      producing script beside a GRADUATED figure, whose document is `NOTES.md`: `write-report` allows
      that one copy as a frozen public snapshot. F2 and F3 still apply to it.

Alt text is not checked here: check 16 (`tools/check_report_conformance.py`, rule R7) refuses any
non-empty alt text on every staged report.

EFFECTIVE FROM 2026-10-27 (`RULE_FROM`). A report folder dated before it (its `YYYYMMDDx_` prefix,
read as checks 16 and 20 read it) is exempt, and the exemption is counted on every run, never silent.

Usage:
    python3 tools/check_report_figures.py <report.md | report_dir | reports_dir> [...]
    python3 tools/check_report_figures.py --staged        # pre-commit: staged reports, read from the index
Exit 0 clean, 2 errors (or an explicit target that names no report, which is never a pass).

Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from check_report_figure_freshness import MANIFEST, read_manifest, read_native  # noqa: E402  check 20's readers
from check_figure_captions import SCRIPT_TOKEN, _resolves, caption_of, index_files  # noqa: E402  check 36's rules
from figure_provenance import read_stamp  # noqa: E402

RULE_FROM = "20261027"
REPORT_DOC = re.compile(r"^use_cases/[^/]+/reports/[^/]+/[^/]+\.md$")
CAPTION_DOC = re.compile(r"(\.caption|_caption)\.md$")
GRADUATED_DOC = "NOTES.md"                            # write-report: a graduated figure's document
EMBED = re.compile(r"^\s*!\[[^\]]*\]\(([^)\s]+)[^)]*\)", re.M)
FIG_PARA = re.compile(r"^\*\*Figure\b")


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout


def report_date(folder: Path) -> str | None:
    head = folder.name[:8]
    return head if head.isdigit() else None


def caption_paragraph(text: str, embed_end: int) -> str:
    """The first paragraph after an embed, which `write-report` makes the bold **Figure N.** caption."""
    rest = text[embed_end:].lstrip("\n")
    para = []
    for line in rest.splitlines():
        if not line.strip():
            if para:
                break
            continue
        if line.lstrip().startswith("!["):
            break
        para.append(line)
    return "\n".join(para)


def _script_names(tokens) -> set:
    return {Path(t).name for t in tokens}


def producing_scripts(fig: str, folder_rel: str, manifest: dict, native: set, index: set, caption: str):
    """(kind, {script paths}) for one embedded figure, or (kind, None) when F2 cannot resolve it.

    kind is "mapped", "native" or "unmapped" (check 20's to report)."""
    if fig in manifest:
        src = manifest[fig]
        stamp = read_stamp(ROOT / src)
        if stamp and stamp.get("script"):
            return "mapped", {stamp["script"]}
        _cap, text = caption_of(src, index, ROOT)
        found = set()
        for tok in SCRIPT_TOKEN.findall(text):
            if _resolves(tok, src, index):
                found.add(tok)
        return "mapped", found or None
    if fig in native:
        stamp = read_stamp(ROOT / folder_rel / fig)
        if stamp and stamp.get("script") and Path(stamp["script"]).parent.as_posix() == folder_rel:
            return "native", {stamp["script"]}
        here = {f"{folder_rel}/{Path(t).name}" for t in SCRIPT_TOKEN.findall(caption)}
        found = {p for p in here if p in index or (ROOT / p).is_file()}
        return "native", found or None
    return "unmapped", None


def check_report(doc_rel: str, text: str, index: set) -> tuple[list, dict]:
    """(errors, counts) for one report document."""
    folder_rel = Path(doc_rel).parent.as_posix()
    folder = ROOT / folder_rel
    manifest = read_manifest(folder)
    native = read_native(folder / MANIFEST)
    copies = {p.name: p for p in folder.iterdir() if p.suffix in (".py", ".sh")} if folder.is_dir() else {}
    errs, counts = [], {"figures": 0, "unmapped": 0}
    for m in EMBED.finditer(text):
        target = m.group(1)
        if "://" in target:
            continue
        fig = os.path.normpath(target).replace(os.sep, "/")
        if fig.startswith("../") or "/" in fig:
            fig = Path(fig).name                         # a report embeds figures from its own folder
        counts["figures"] += 1
        line = text.count("\n", 0, m.start()) + 1
        where = f"{doc_rel}:{line} ({fig})"
        para = caption_paragraph(text, m.end())
        kind, scripts = producing_scripts(fig, folder_rel, manifest, native, index, para)
        if kind == "unmapped":
            counts["unmapped"] += 1
            continue
        if scripts is None:
            errs.append(f"F2 {where}: the script that produced it does not resolve -- "
                        + ("its source carries no provenance stamp and its caption names no script git holds"
                           if kind == "mapped" else
                           "it is report-native, so its script belongs in the report folder and its caption names it"))
            continue
        if not FIG_PARA.match(para):
            errs.append(f"F3 {where}: no **Figure N.** caption paragraph after the embed, so nothing cites "
                        f"its script ({', '.join(sorted(scripts))})")
        else:
            named = _script_names(SCRIPT_TOKEN.findall(para))
            want = _script_names(scripts)
            if not named:
                errs.append(f"F3 {where}: its caption names no script; cite {', '.join(sorted(scripts))}")
            elif not (named & want):
                errs.append(f"F3 {where}: its caption names {', '.join(sorted(named))}, but the figure was "
                            f"produced by {', '.join(sorted(scripts))}")
        if kind == "mapped" and Path(doc_rel).name != GRADUATED_DOC:
            for s in scripts:
                src = ROOT / s
                same_name = copies.get(Path(s).name)
                same_bytes = [c for c in copies.values()
                              if src.is_file() and c.stat().st_size == src.stat().st_size
                              and c.read_bytes() == src.read_bytes()]
                for c in ([same_name] if same_name else []) + [c for c in same_bytes if c is not same_name]:
                    errs.append(f"F4 {where}: the report folder carries a copy of its script, {c.name}; "
                                f"cite {s} instead of copying it")
    return errs, counts


def staged_docs() -> list:
    out = _git("diff", "--cached", "--name-only", "--diff-filter=ACMR").splitlines()
    return [p for p in out if REPORT_DOC.match(p) and not CAPTION_DOC.search(p)]


def docs_from(targets) -> list:
    docs = []
    for t in targets:
        p = Path(t)
        p = p if p.is_absolute() else (Path.cwd() / p)
        try:
            rels = [p.resolve().relative_to(ROOT).as_posix()]
        except ValueError:
            continue
        cand = []
        if p.is_file():
            cand = rels
        elif p.is_dir():                                  # the branch's files, never the disk's
            cand = _git("ls-files", "--cached", "--others", "--exclude-standard", "--", rels[0]).splitlines()
        docs += [d for d in cand if REPORT_DOC.match(d) and not CAPTION_DOC.search(d)]
    return sorted(set(docs))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("targets", nargs="*")
    ap.add_argument("--staged", action="store_true", help="staged report documents, read from the index")
    a = ap.parse_args(argv)
    docs = staged_docs() if a.staged else docs_from(a.targets)
    if not docs:
        if a.staged:
            return 0
        print("check_report_figures: no report document in the given targets -- not a pass", file=sys.stderr)
        return 2
    index = index_files(ROOT)
    errs, exempt, checked, figures, unmapped = [], set(), 0, 0, 0
    for d in docs:
        folder = Path(d).parent
        day = report_date(folder)
        if day is None or day < RULE_FROM:
            exempt.add(folder.as_posix())
            continue
        text = _git("show", f":{d}") if a.staged else (ROOT / d).read_text(errors="replace")
        e, c = check_report(d, text, index)
        errs += e
        checked += 1
        figures += c["figures"]
        unmapped += c["unmapped"]
    for e in errs:
        print(f"  ERROR {e}")
    print(f"report figures -- {checked} report document(s) checked, {figures} figure(s); "
          f"{len(exempt)} report folder(s) dated before {RULE_FROM} exempt; "
          f"{unmapped} unmapped figure(s) left to check 20")
    if errs:
        print(f"✘ {len(errs)} figure provenance error(s): a report cites the script that produced each "
              f"figure in its **Figure N.** caption, and copies no script (write-report)")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
