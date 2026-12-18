#!/usr/bin/env python3
"""Split an agent-benchmark item bank into the bank that can ship and a private record of where each item came from.

visibility: public

WHY. An item's `why` often ends with the log or finding the item was written from, and `added_from`
names the log that added it. Those are development records; the item itself (the situation and what
a correct answer contains) is a capability. This tool moves the records out of the bank into a
provenance file keyed by item id, so the bank can be released and nothing about an item's origin is
lost.

WHAT IT CHANGES in the bank, and nothing else (comments, order and every other field are kept, and
the result is re-read and compared before anything is written):

    added_from   removed from every item
    why          a trailing parenthesis is removed when it is an ORIGIN: it holds a dated log stem
                 (8 digits and 1 to 3 letters) or one of the origin words. A trailing parenthesis that
                 is part of the trap stays.

An item whose `why` still names a record after that (a dated stem, or one of the --residue words) is
LISTED for a hand edit. The tool does not reword it: only a trailing origin, if it had one, is gone.

WHAT IT WRITES to --provenance (YAML; an existing file is kept and only added to, so a second run
never replaces an item's original line with an already shortened one):

    bank: <the bank's path as given>
    items:
      <id>: {why_as_written: <the original line>, origin: <the removed parenthesis>, added_from: <stem>}

`origin` and `added_from` appear only when the item had them. Other keys a person adds to an entry
(who caught the lapse, say) are kept.

WHERE THE BANK GOES. --out <path> writes a new file and leaves the bank alone. --in-place rewrites
the bank, and is refused when git tracks the bank and its working copy differs from the commit, so a
failed or unwanted split is undone with `git checkout`. One of the two is required.

Run:
    python tools/split_benchmark_provenance.py --bank <items.yaml> --provenance <provenance.yaml> --out <new bank>
    python tools/split_benchmark_provenance.py --bank <items.yaml> --provenance <provenance.yaml> --in-place
    ... [--origin-word WORD ...] [--residue-word WORD ...] [--dry-run]

Exit 0 done (items needing a hand edit are listed and do not fail the run); 2 bad input or a refusal.
Needs PyYAML. Author: Jing Tao with Claude.
"""
import argparse
import os
import re
import subprocess
import sys

STEM = re.compile(r"\b\d{8}[a-z]{1,3}\b")
ORIGIN_WORDS = ("self-review", "reflection", "dev log", "PI")
RESIDUE_WORDS = ("the PI",)
TRAILING = re.compile(r"\s*\(([^()]*)\)\s*$")
KEY = re.compile(r"^  ([A-Za-z_][\w-]*):")
ITEM = re.compile(r"^- id:\s*(.+?)\s*$")


def _has_word(text, words):
    return any(re.search(r"(?<![\w-])" + re.escape(w) + r"(?![\w-])", text) for w in words)


def split_why(why, origin_words=ORIGIN_WORDS):
    """(trap, origin): the line without a trailing origin parenthesis, and that parenthesis's text or None."""
    m = TRAILING.search(why or "")
    if not m:
        return why, None
    inner = m.group(1).strip()
    if STEM.search(inner) or _has_word(inner, origin_words):
        return why[:m.start()].rstrip(), inner
    return why, None


def needs_hand_edit(why, residue_words=RESIDUE_WORDS):
    return bool(STEM.search(why or "")) or _has_word(why or "", residue_words)


def _scalar(text):
    """One line of YAML for a string, quoted only when YAML needs it."""
    import yaml
    return yaml.safe_dump(text, width=10 ** 9, allow_unicode=True, default_flow_style=True).split("\n...")[0].rstrip("\n")


def _blocks(lines):
    """[(id, first line index, one past the last)] for each item of the bank's text."""
    starts = [(ITEM.match(l).group(1).strip("'\""), i) for i, l in enumerate(lines) if ITEM.match(l)]
    return [(iid, i, starts[n + 1][1] if n + 1 < len(starts) else len(lines)) for n, (iid, i) in enumerate(starts)]


def _field_span(lines, lo, hi, key):
    """(first, one past last) line of an item's field, with its continuation lines, or None."""
    for i in range(lo, hi):
        m = KEY.match(lines[i])
        if m and m.group(1) == key:
            j = i + 1
            while j < hi and not KEY.match(lines[j]) and not lines[j].startswith("- ") \
                    and (lines[j].startswith("   ") or lines[j].startswith("  -")):
                j += 1
            return i, j
    return None


def transform(text, origin_words=ORIGIN_WORDS, residue_words=RESIDUE_WORDS):
    """(new text, {id: provenance entry}, [ids needing a hand edit]). Raises ValueError when the rewritten
    bank differs from the original in anything but `why` and `added_from`."""
    import yaml
    before = yaml.safe_load(text)
    items = {str(it["id"]): it for it in before["items"]}
    lines = text.split("\n")
    prov, hand = {}, []
    for iid, lo, hi in reversed(_blocks(lines)):          # bottom up, so earlier indexes stay valid
        it = items[iid]
        why = it.get("why")
        entry = {"why_as_written": why}
        trap, origin = split_why(why, origin_words)
        if needs_hand_edit(trap, residue_words):
            hand.append(iid)                                # listed; rewording it is a person's edit
        if origin is not None:
            entry["origin"] = origin
        if it.get("added_from") is not None:
            entry["added_from"] = it["added_from"]
        prov[iid] = entry
        span = _field_span(lines, lo, hi, "added_from")
        if span:
            del lines[span[0]:span[1]]
            hi -= span[1] - span[0]
        if trap != why:
            span = _field_span(lines, lo, hi, "why")
            if not span:
                raise ValueError("item %s: no `why` line found in the bank's text" % iid)
            lines[span[0]:span[1]] = ["  why: " + _scalar(trap)]
    new_text = "\n".join(lines)
    after = yaml.safe_load(new_text)
    drop = lambda d: {k: v for k, v in d.items() if k not in ("why", "added_from")}
    if {k: v for k, v in before.items() if k != "items"} != {k: v for k, v in after.items() if k != "items"}:
        raise ValueError("the bank's header changed")
    if [drop(i) for i in before["items"]] != [drop(i) for i in after["items"]]:
        raise ValueError("a field other than `why` and `added_from` changed")
    for a in after["items"]:
        if "added_from" in a:
            raise ValueError("item %s still has added_from" % a["id"])
        want = split_why(items[str(a["id"])]["why"], origin_words)[0]
        if a.get("why") != want:
            raise ValueError("item %s: `why` was not rewritten as intended" % a["id"])
    return new_text, {k: prov[k] for k in items}, sorted(hand, key=list(items).index)


def merge_provenance(existing, new, bank):
    """The provenance to write: existing entries are kept, and only keys an entry lacks are filled."""
    out = dict(existing or {})
    out.setdefault("bank", bank)
    merged = dict(out.get("items") or {})
    for iid, entry in new.items():
        cur = dict(merged.get(iid) or {})
        for k, v in entry.items():
            cur.setdefault(k, v)
        merged[iid] = cur
    out["items"] = merged
    return out


def _git_dirty(path):
    """True when git tracks the file and its working copy differs from HEAD; False when clean or untracked."""
    d = os.path.dirname(os.path.abspath(path)) or "."
    name = os.path.basename(path)
    try:
        tracked = subprocess.run(["git", "-C", d, "ls-files", "--error-unmatch", name],
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE).returncode == 0
        if not tracked:
            return False
        return subprocess.run(["git", "-C", d, "diff", "--quiet", "HEAD", "--", name],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE).returncode != 0
    except OSError:
        return False


def _write(path, text):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".writing"
    with open(tmp, "w") as fh:
        fh.write(text)
    os.replace(tmp, path)


def main(argv=None):
    import yaml
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bank", required=True)
    ap.add_argument("--provenance", required=True)
    ap.add_argument("--out")
    ap.add_argument("--in-place", action="store_true")
    ap.add_argument("--origin-word", action="append", default=[], help="a further word that marks a trailing parenthesis as an origin")
    ap.add_argument("--residue-word", action="append", default=[], help="a further word that lists a `why` for a hand edit")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if bool(a.out) == bool(a.in_place):
        print("give exactly one of --out <path> and --in-place", file=sys.stderr)
        return 2
    if not os.path.isfile(a.bank):
        print("no bank at %s" % a.bank, file=sys.stderr)
        return 2
    if a.in_place and _git_dirty(a.bank):
        print("refused: %s differs from its commit; commit or restore it first, or use --out" % a.bank, file=sys.stderr)
        return 2
    text = open(a.bank).read()
    try:
        new_text, prov, hand = transform(text, ORIGIN_WORDS + tuple(a.origin_word), RESIDUE_WORDS + tuple(a.residue_word))
    except (ValueError, KeyError, yaml.YAMLError) as e:
        print("refused, nothing written: %s" % e, file=sys.stderr)
        return 2
    existing = yaml.safe_load(open(a.provenance)) if os.path.isfile(a.provenance) else {}
    merged = merge_provenance(existing, prov, a.bank)
    moved = sum(1 for e in prov.values() if "origin" in e)
    had = sum(1 for e in prov.values() if "added_from" in e)
    print("%d items: %d origins moved out of `why`, %d `added_from` removed, %d left for a hand edit"
          % (len(prov), moved, had, len(hand)))
    for iid in hand:
        print("  hand edit: %s :: %s" % (iid, split_why(prov[iid]["why_as_written"], ORIGIN_WORDS + tuple(a.origin_word))[0]))
    if a.dry_run:
        print("dry run: nothing written")
        return 0
    _write(a.provenance, yaml.safe_dump(merged, sort_keys=False, width=10 ** 9, allow_unicode=True))
    _write(a.bank if a.in_place else a.out, new_text)
    print("wrote %s and %s" % (a.bank if a.in_place else a.out, a.provenance))
    return 0


if __name__ == "__main__":
    sys.exit(main())
