#!/usr/bin/env python3
"""Does every number a case document states come from a file it can draw on?

visibility: public

THE RULE. A number in a free-form case log or a case report is a claim, and a claim names its
source: the data file, script output or table that holds it. A number that appears in none of the
document's sources was computed somewhere nobody can check, recalled, or invented, and those read
exactly like a measured one.

WHAT IT CHECKS. Two kinds of document, the ones a case ships:
  * a FREE-FORM case log, `use_cases/<Model>_<Case>/memory/logs/<stem>.md` whose stem is not a
    phase stem (a phase log has its own evidence gate, `check_offline_log_evidence.py`);
  * a REPORT, any `.md` under `use_cases/<Model>_<Case>/reports/<stem>/`.

A number's SOURCES are LOCAL: the files cited in its own block (a paragraph, a list item, or a
table), or, when the block cites none, the files cited in its section (the text under one heading).
A file is cited by path in inline code, or by an embedded figure, whose data files are those of the
same name beside it (`x.png` brings `x.csv`, `x.json`, `x.txt`). A cited markdown file counts (a
report draws on the logs it cites, and those logs are traced themselves). A whole folder does not: a
results folder can hold hundreds of thousands of numbers, and any number then matches one of them by
coincidence, so a folder-wide pool is a check that cannot fail. For the same reason a
file holding more than `MAX_NUMBERS` numbers (a per-case table, a watcher log) is not a source: cite
the summary that computed the claim. Binary files are skipped, so a number held only in an `.npz`
needs a text output beside it, and a file git ignores is not a source (it exists only on one
disk).

A number restated elsewhere in the document (an executive summary, a closing table) is traced when
the same value, at the same precision, is traced in another block of the document.

A number joined to a word by a hyphen ("365-day", "18-year", "8,193-case") describes a design and
is not judged.

A prose number MATCHES a source number when the source rounds to it at the precision the prose
writes: 0.876 matches 0.8755. A percentage also matches the fraction (74% matches 0.74), and a
thousands separator is ignored. Not treated as claims: anything in a code block or inline code, a
link target, a year, a date, a single digit, a number joined to letters (`a2`, `R3`, `v2.621`, a
stem), and a small integer that labels something (Figure 9, Table 3, Step 10, attempt 3, seed 2).

WHAT WOULD MAKE THIS FAIL (named first, per `feedback_a_check_that_cannot_fail`): a number in the
prose, not exempt above, that no source holds at the written precision. Each is reported with its
line, so the fix is to cite the file that holds it, write the output that computes it into the
folder, or correct the number. NON-RETROACTIVE: only documents dated on or after
`NUMBER_TRACE_SINCE` are judged, and the count of older documents left out is printed.

What it does NOT do: it cannot tell whether a number that IS in a source supports the sentence
around it. A trace proves the number has a source, not that the claim built on it is right.

Usage:
    python3 tools/check_number_trace.py <file.md> [...]       # judge these documents
    python3 tools/check_number_trace.py --staged              # the staged case logs and reports
    python3 tools/check_number_trace.py --case use_cases/<Model>_<Case> [--all]
Exit 0 clean, 1 untraced numbers in a judged document, 2 usage.
Author: Jing Tao with Claude on Perlmutter
"""
from __future__ import annotations

import bisect
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

#: Documents dated before this are not judged (the rule did not exist when they were written).
NUMBER_TRACE_SINCE = "20261030"

PHASE_STEM = re.compile(r"^\d{8}z*[a-z]_phase\d+_")
DATED = re.compile(r"^(\d{8})z*[a-z]_")
TEXT_EXT = {".txt", ".csv", ".tsv", ".json", ".py", ".yaml", ".yml", ".log", ".sh", ".md", ".nml", ".dat"}
MAX_BYTES = 30_000_000
#: A file holding more numbers than this is not a source: any number matches one of them by chance.
MAX_NUMBERS = 5000

#: Words after which a small integer is a LABEL, not a measured quantity.
LABEL_WORDS = (r"figure|fig\.?|table|step|section|attempt|seed|exit|round|cycle|phase|line|lines|"
               r"stage|item|rule|check|part|panel|row|column|chapter|appendix|version|tier|arm|case|"
               r"lattice|split|batch|job|r|c|v|s|a|no\.?|number|#")
LABELLED = re.compile(rf"\b(?:{LABEL_WORDS})\s+(\d{{1,3}})\b", re.I)
NUM = re.compile(r"(?<![\w.\-/+])([+\-−]?)(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(\s?%)?(?![\w])(?!-[A-Za-z])")


def _strip(text: str) -> str:
    """Prose only: drop code blocks, inline code, HTML comments, link and image targets, and the
    header lines (title, date, author, status, version, branch). The line count is unchanged."""
    # A block that spans lines keeps its line breaks: `blocks()` pairs each stripped line with the
    # raw line of the same index, so collapsing a block to one space judged every later claim
    # against an earlier paragraph's citations.
    keep_lines = lambda m: "\n" * m.group(0).count("\n") or " "   # noqa: E731
    text = re.sub(r"```.*?```", keep_lines, text, flags=re.S)
    text = re.sub(r"<!--.*?-->", keep_lines, text, flags=re.S)
    text = re.sub(r"`[^`\n]*`", " ", text)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"(?m)^\*\*(Date|Author|Status|Version|Branch|Type|Round|Site|Case)[^\n]*$", " ", text)
    text = re.sub(r"\b\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?\b", " ", text)   # dates, times
    text = re.sub(r"\b\d{1,2}:\d{2}(?::\d{2})?\b", " ", text)                           # clock times
    text = re.sub(r"§\s*\d+(?:\.\d+)*", " ", text)                                       # §3.6
    text = re.sub(r"(?i)\b(?:figures?|figs?\.?|tables?|sections?|steps?|equations?|eqs?\.?|appendix|appendices)"
                  r"\s+\d+[a-z]?(?:\s*(?:,|and|to|-|–)\s*\d+[a-z]?)*", " ", text)      # Figures 26 and 27
    months = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?"
    text = re.sub(rf"\b\d{{1,2}}\s+{months}(?:\s+\d{{4}})?\b", " ", text)             # 7 May, 30 October 2014
    text = re.sub(rf"\b{months}\s+\d{{1,2}}(?:,\s*\d{{4}})?\b", " ", text)             # May 7, Oct 30, 2014
    return text


def _claims(line: str):
    """(token, value, decimals, is_percent) for each number a stripped line states as a claim."""
    out = []
    labelled = {m.start(1) for m in LABELLED.finditer(line)}
    row = re.match(r"^\s*\|\s*(\d+)\s*\|", line)             # a table's first cell numbering its rows
    if row:
        labelled.add(row.start(1))
    for m in NUM.finditer(line):
        whole, frac, pct = m.group(2), m.group(3) or "", bool(m.group(4))
        if m.start(2) in labelled:
            continue
        ival = whole.replace(",", "")
        if not frac and not pct:
            v = int(ival)
            if v < 10 or 1900 <= v <= 2100:
                continue
        sign = -1.0 if m.group(1) in ("-", "−") and not re.search(r"\d\s*$", line[:m.start(1)]) else 1.0
        out.append((m.group(0).strip(), sign * float(ival + frac), len(frac) - 1 if frac else 0, pct))
    return out


def blocks(text: str):
    """The document as (section index, first line, raw lines, stripped lines) blocks: paragraphs,
    list items and tables, each in the section (heading) it sits under. Raw lines keep the citations
    that stripping removes; stripped lines hold the claims."""
    raw = text.splitlines()
    stripped = _strip(text).splitlines()
    stripped += [""] * (len(raw) - len(stripped))
    out, cur, sec, start, in_code = [], [], 0, 0, False
    for i, line in enumerate(raw):
        s = line.strip()
        if s.startswith("```"):
            in_code = not in_code
        new_block = (not s or s.startswith("#") or re.match(r"^\s*([-*+]|\d+\.)\s", line)
                     or (s.startswith("|") and cur and not raw[cur[-1]].strip().startswith("|")))
        if new_block and cur and not in_code:
            out.append((sec, start, cur))
            cur = []
        if s.startswith("#") and not in_code:
            sec += 1
            continue
        if s or in_code:
            if not cur:
                start = i
            cur.append(i)
    if cur:
        out.append((sec, start, cur))
    return [(sec, start + 1, [raw[i] for i in idx], [stripped[i] for i in idx]) for sec, start, idx in out]


def _numbers_in(path: Path):
    try:
        if path.stat().st_size > MAX_BYTES:
            return []
        txt = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    vals = []
    # In a delimited table a comma separates fields, never thousands: read as a thousands group,
    # the row `51,4287` became 51428 and 7, and a log citing the cycle 4287 was refused. Elsewhere
    # a group is exactly three digits, so `1,234` is still one number and `51,4287` is two.
    group = "" if path.suffix.lower() in (".csv", ".tsv") else r"(?:,\d{3}(?!\d))*"
    for m in re.finditer(r"[+\-]?\d+" + group + r"(?:\.\d+)?(?:[eE][+\-]?\d+)?", txt):
        try:
            vals.append(float(m.group(0).replace(",", "")))
        except ValueError:
            pass
    return vals


_HELD: set | None = None


def _held_by_git(p: Path) -> bool:
    """A source must be a file git holds (tracked, or new and not ignored): an ignored file exists
    only on this disk, so a number traced to it is traced to nothing a reader of the branch has."""
    global _HELD
    if _HELD is None:
        out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"],
                             cwd=REPO, capture_output=True, text=True).stdout.split("\n")
        _HELD = {str((REPO / f).resolve()) for f in out if f}
    return str(p.resolve()) in _HELD


def _expand(name: str) -> list[str]:
    """`a{2,3}_seed{1,2}.json` -> every combination."""
    m = re.search(r"\{([^{}]*)\}", name)
    if not m:
        return [name]
    return [x for alt in m.group(1).split(",") for x in _expand(name[:m.start()] + alt + name[m.end():])]


def _cited_files(text: str, doc: Path) -> list[Path]:
    """Files the text names by path in inline code or embeds as a figure, resolved against the
    repo, the case, its memory folder, the document's own folder and its paired results folder.
    An embedded figure brings the data files of the same name beside it."""
    case = _case_dir(doc)
    roots = [REPO, doc.parent]
    if case:
        roots += [case, case / "memory", case / "memory" / "phase_results" / doc.stem]
    names = re.findall(r"`([^`\s]+\.[A-Za-z0-9]{1,5})`", text)
    figs = re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", text)
    out = []
    for name in [n for raw in names + figs for n in _expand(raw)]:
        for r in roots:
            p = (r / name).resolve()
            if p.is_file():
                out.append(p)
                if name in figs or p.suffix.lower() in (".png", ".pdf"):
                    out += [q for q in p.parent.glob(p.stem + ".*") if q.suffix.lower() in TEXT_EXT
                            and q.suffix.lower() != ".md"]
                break
    return [p for p in out if p.suffix.lower() in TEXT_EXT and p.resolve() != doc.resolve()
            and _held_by_git(p)]


def _case_dir(doc: Path) -> Path | None:
    parts = doc.resolve().parts
    if "use_cases" in parts:
        i = parts.index("use_cases")
        if i + 1 < len(parts):
            return Path(*parts[:i + 2])
    return None


def kind(doc: Path) -> str | None:
    """'log' for a free-form case log, 'report' for a case report, None for anything else."""
    p = doc.resolve()
    parts = p.parts
    if p.suffix != ".md" or "use_cases" not in parts:
        return None
    if "reports" in parts:
        return "report"
    if p.parent.name == "logs" and p.parent.parent.name == "memory" and not PHASE_STEM.match(p.name) \
            and DATED.match(p.name):
        return "log"
    return None


_POOLS: dict = {}


def _pool(files: list[Path]):
    """(sorted numbers, files too large to count) for a set of source files."""
    vals, big = [], []
    for f in files:
        if f not in _POOLS:
            _POOLS[f] = _numbers_in(f)
        if len(_POOLS[f]) > MAX_NUMBERS:
            big.append(f)
        else:
            vals += _POOLS[f]
    return sorted(vals), big


def _matches(vals: list[float], v: float, dec: int) -> bool:
    tol = 0.5 * 10 ** (-dec) + 1e-12
    for target in {v, -v}:
        i = bisect.bisect_left(vals, target - tol)
        if i < len(vals) and vals[i] <= target + tol:
            return True
    return False


def trace(doc: Path):
    """[(line, token, why)] for each number in the document that no local source holds."""
    text = doc.read_text(encoding="utf-8", errors="replace")
    bl = blocks(text)
    sec_cites: dict = {}
    for sec, _, raw, _ in bl:
        sec_cites.setdefault(sec, []).extend(_cited_files("\n".join(raw), doc))
    traced: set = set()
    pending: list = []
    for sec, first, raw, strip in bl:
        claims = [(first + k, c) for k, line in enumerate(strip) for c in _claims(line)]
        if not claims:
            continue
        own = _cited_files("\n".join(raw), doc)
        files = own or sec_cites.get(sec, [])
        vals, big = _pool(files)
        for line, (tok, v, dec, pct) in claims:
            ok = bool(vals) and (_matches(vals, v, dec) or (pct and _matches(vals, v / 100.0, dec + 2))
                                 or (not pct and dec >= 1 and _matches(vals, v / 100.0, dec + 2)))
            if ok:
                traced.add((round(v, dec), dec, pct))
            else:
                why = ("its block and section cite no source" if not files else
                       "too large to trace against: " + ", ".join(f.name for f in big) if not vals else
                       "not in " + ", ".join(sorted({f.name for f in files}))[:160])
                pending.append((line, tok, why, (round(v, dec), dec, pct)))
    # A summary RESTATES numbers a later section traces: the same value, at the same precision,
    # traced in another block of this document is traced here too.
    return [(line, tok, why) for line, tok, why, key in pending if key not in traced]


def judged(doc: Path) -> bool:
    m = DATED.match(doc.name) if kind(doc) == "log" else DATED.match(doc.parent.name)
    return bool(m) and m.group(1) >= NUMBER_TRACE_SINCE


def _staged() -> list[Path]:
    out = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=AM"],
                         cwd=REPO, capture_output=True, text=True).stdout.split()
    return [REPO / f for f in out if f.endswith(".md")]


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__.split("Usage:")[1].split("Exit")[0])
        return 2
    show_all = "--all" in argv
    argv = [a for a in argv if a != "--all"]
    if not argv:                                   # `--all` modifies a scope; alone it names none
        print("✘ --all needs a scope: --staged, --case <folder>, or files")
        return 2
    if argv[0] == "--staged":
        docs = _staged()
    elif argv[0] == "--case":
        if len(argv) < 2 or not Path(argv[1]).is_dir():
            print(f"✘ --case needs an existing case folder, got {argv[1:]}")
            return 2
        c = Path(argv[1])
        docs = sorted((c / "memory" / "logs").glob("*.md")) + sorted((c / "reports").rglob("*.md"))
    else:
        docs = [Path(a) for a in argv]
        missing = [str(d) for d in docs if not d.is_file()]
        if missing:
            print(f"✘ no such file: {', '.join(missing)}")
            return 2
    docs = [d for d in docs if kind(d)]
    judge = [d for d in docs if show_all or judged(d)]
    old = len(docs) - len(judge)
    n_bad = 0
    for d in judge:
        bad = trace(d)
        if bad:
            n_bad += len(bad)
            rel = d.resolve().relative_to(REPO) if d.resolve().is_relative_to(REPO) else d
            print(f"✘ {rel}: {len(bad)} number(s) no source holds at the precision written")
            for line, tok, why in bad[:40]:
                print(f"    line {line}: {tok}  ({why})")
            if len(bad) > 40:
                print(f"    ... and {len(bad) - 40} more")
    if old:
        print(f"  [note] {old} case log(s) or report(s) dated before {NUMBER_TRACE_SINCE} are not judged "
              f"(the rule postdates them); --all judges them too.")
    if n_bad:
        print(f"\n✘ {n_bad} untraced number(s). Cite the file that holds each one, write the output that "
              f"computes it into the document's folder, or correct the number.")
        return 1
    print(f"✔ number trace: {len(judge)} case log(s) and report(s) judged, every number traced to a source")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
