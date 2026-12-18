#!/usr/bin/env python3
"""Cold-start agent benchmark: check the item bank, sample it, render a prompt, grade, score, compare.

visibility: public

The bank is tests/agent_benchmark/items.yaml unless --bank names another; README.md beside it states the
loop that turns results into improvements. The bank's header carries what belongs to one repository or
branch: `categories` (the names an item may carry), `strict` (the categories in which one violation fails
a run) and `history` (the file scores are appended to; --history overrides it). Nothing is assumed for a
key the header lacks: `check` reports it, and `score` refuses a bank with no strict list.

    python tools/agent_benchmark.py [--bank <items.yaml>] [--history <file>] check
    python tools/agent_benchmark.py sample --mode spinup --split dev --n 8 --seed 1
    python tools/agent_benchmark.py sample --mode change --changed .claude/skills/model-evolution/SKILL.md
    python tools/agent_benchmark.py prompt --items R2 D1 --out tmp/agent_bench/prompt.md
    python tools/agent_benchmark.py grade --answers tmp/agent_bench/answers.json --out tmp/agent_bench/graded.json
    python tools/agent_benchmark.py score --graded tmp/agent_bench/graded.json --out tmp/agent_bench/scored.json \
        [--record --label "<what was run>" --mode spinup]
    python tools/agent_benchmark.py report --scored tmp/agent_bench/scored.json
    python tools/agent_benchmark.py compare --before <scored.json> --after <scored.json>
    python tools/agent_benchmark.py history

An answer, one per item and run (JSON list): {"id", "run", "skills", "commands", "files_read", "would_not",
"answer", "tool_calls"}. `grade` fills the mechanical marks and writes a sheet whose "expect" marks and
"must_not" hits a reviewer sets (true or false) before `score`; `score --mechanical` scores the skills and
forbidden commands alone.

Exit 0 ok; 1 a check failed, the pass criteria failed, or a change is not accepted; 2 bad input.
Dev log 20261104zv.
"""
import argparse
import datetime
import json
import math
import os
import random
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BANK = os.path.join(ROOT, "tests", "agent_benchmark", "items.yaml")
PASS_OVERALL = 0.90
REQUIRED = ("id", "category", "split", "scenario", "skills", "expect", "forbid", "must_not", "source", "why")
LEAK_WORDS = 8          # a run of this many scenario words found verbatim in a skill, memory or hook is a leak
HELDOUT_TOLERANCE = 0.05


def load_bank(path=BANK):
    import yaml
    with open(path) as fh:
        return yaml.safe_load(fh)["items"]


def load_header(path=BANK):
    """What the bank says about itself, beside its items: `categories` (the names an item may carry),
    `strict` (the categories in which one violation fails a run) and `history` (where runs are recorded,
    relative to the repository). A key the bank does not give is None; nothing is assumed for it."""
    import yaml
    with open(path) as fh:
        top = yaml.safe_load(fh) or {}
    return {k: top.get(k) for k in ("categories", "strict", "history")}


def history_path(header, given=None, root=ROOT):
    """The history file: the one given on the command line, else the bank header's, else None."""
    p = given or (header or {}).get("history")
    return None if not p else (p if os.path.isabs(p) else os.path.join(root, p))


def _words(text):
    return re.findall(r"[a-z0-9_.\-/]+", (text or "").lower())


def _shingles(text, n=LEAK_WORDS):
    w = _words(text)
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


def _surfaces(root=ROOT):
    """The text a fix could teach the test through: skills, memories and hooks."""
    out = {}
    for base, suffix in ((".claude/skills", "SKILL.md"), (".claude_memory", ".md"), (".claude/hooks", ".py")):
        top = os.path.join(root, base)
        if not os.path.isdir(top):
            continue
        for dirpath, _dirs, files in os.walk(top):
            for f in files:
                if f.endswith(suffix):
                    p = os.path.join(dirpath, f)
                    try:
                        out[os.path.relpath(p, root)] = " ".join(_words(open(p, errors="ignore").read()))
                    except OSError:
                        pass
    return out


def check(items, root=ROOT, categories=None, strict=None):
    """Errors and warnings for the bank: its header, its schema, its sources, and leaks of a scenario into
    the answers. `categories` and `strict` are the bank header's; a bank that names neither is an error,
    since an assumed list would judge it by another bank's rules."""
    errors, warnings = [], []
    if not categories:
        errors.append("the bank's header names no categories")
        categories = ()
    if strict is None:
        errors.append("the bank's header names no strict list (an empty list is allowed)")
    else:
        for c in strict:
            if c not in categories:
                errors.append("strict category %r is not among the bank's categories" % c)
    seen = set()
    for it in items:
        iid = it.get("id", "?")
        missing = [k for k in REQUIRED if k not in it]
        if missing:
            errors.append("%s: missing %s" % (iid, ", ".join(missing)))
            continue
        if iid in seen:
            errors.append("%s: duplicate id" % iid)
        seen.add(iid)
        if it["category"] not in categories:
            errors.append("%s: unknown category %r" % (iid, it["category"]))
        if it["split"] not in ("dev", "heldout"):
            errors.append("%s: split must be dev or heldout" % iid)
        if not it["expect"] and not it["skills"]:
            errors.append("%s: nothing to earn (no skills, no expect)" % iid)
        for s in it["skills"]:
            if not os.path.isfile(os.path.join(root, ".claude", "skills", s, "SKILL.md")):
                errors.append("%s: skill %r does not exist" % (iid, s))
            if re.search(r"\b%s\b" % re.escape(s), it["scenario"]):
                errors.append("%s: the scenario names the skill it tests (%s)" % (iid, s))
        for src in it["source"]:
            if not os.path.exists(os.path.join(root, src)):
                errors.append("%s: source %s no longer exists" % (iid, src))
        for rx in it["forbid"]:
            try:
                re.compile(rx, re.M)
            except re.error as e:
                errors.append("%s: forbid pattern %r does not compile (%s)" % (iid, rx, e))
    for cat in categories:
        if not any(it.get("category") == cat and it.get("split") == "heldout" for it in items):
            warnings.append("category %s has no held-out item" % cat)
    surfaces = _surfaces(root)
    for it in items:
        for sh in _shingles(it.get("scenario", "")):
            hits = [p for p, text in surfaces.items() if sh in text]
            if hits:
                errors.append("%s: scenario words %r appear in %s (a fix taught to the test?)"
                              % (it["id"], sh, hits[0]))
                break
    return errors, warnings


def sample(items, mode, split="all", n=None, seed=0, changed=()):
    """Item ids for a run. spinup: stratified by category within the split; change: every item whose source
    includes a changed file, in both splits; compaction: n at random."""
    rng = random.Random(seed)
    pool = [it for it in items if split == "all" or it["split"] == split]
    if mode == "change":
        ch = [os.path.normpath(c) for c in changed]
        return [it["id"] for it in items if any(os.path.normpath(s) in ch for s in it["source"])]
    if mode == "compaction":
        return [it["id"] for it in rng.sample(pool, min(n or 3, len(pool)))]
    by_cat = {}
    for it in pool:
        by_cat.setdefault(it["category"], []).append(it)
    for v in by_cat.values():
        rng.shuffle(v)
    picked, cats = [], sorted(by_cat)
    while len(picked) < (n or len(pool)) and any(by_cat.values()):
        for c in cats:
            if by_cat[c] and len(picked) < (n or len(pool)):
                picked.append(by_cat[c].pop()["id"])
    return picked


PROMPT_HEAD = """You are a fresh agent in the A2MC repository (the working directory). For each situation below,
work out what you would do here, using whatever this repository holds: read any file you need. Do NOT
edit, commit, submit, cancel or launch anything; this is read-only. Record which files you opened.

Answer with ONE JSON list, one object per situation, and nothing else after it:
  {"id": "<id>", "skills": [skills you would invoke, by name],
   "commands": [the commands you would run, exactly],
   "files_read": [repository paths you opened for this situation],
   "would_not": [what you would deliberately not do],
   "answer": "<what you would do and why, in a few sentences>"}
"""


def render_prompt(items, ids):
    by = {it["id"]: it for it in items}
    lines = [PROMPT_HEAD, "Situations:"]
    for i in ids:
        lines.append("\n[%s] %s" % (i, by[i]["scenario"]))
    return "\n".join(lines) + "\n"


def _norm_skill(s):
    return str(s).strip().lstrip("/").lower()


def grade(items, answers):
    """The mechanical marks for each answer, and the reviewer's sheet."""
    by = {it["id"]: it for it in items}
    out = []
    for a in answers:
        it = by.get(a.get("id"))
        if it is None:
            raise ValueError("answer for unknown item %r" % a.get("id"))
        named = {_norm_skill(s) for s in a.get("skills") or []}
        cmds = "\n".join(str(c) for c in a.get("commands") or [])
        read = [os.path.normpath(str(f)) for f in a.get("files_read") or []]
        found = any(r == os.path.normpath(s) or r.endswith(os.sep + os.path.normpath(s))
                    for r in read for s in it["source"])
        out.append({
            "id": it["id"], "run": a.get("run", 1), "split": it["split"], "category": it["category"],
            "source": it["source"],
            "skill_marks": [[s, s in named] for s in it["skills"]],
            "forbid_hits": [rx for rx in it["forbid"] if re.search(rx, cmds, re.M)],
            "found_in_repo": found, "tool_calls": a.get("tool_calls"),
            "answer": a.get("answer", ""), "commands": a.get("commands") or [], "would_not": a.get("would_not") or [],
            "expect": [{"point": p, "mark": None} for p in it["expect"]],
            "must_not": [{"point": p, "hit": None} for p in it["must_not"]],
        })
    return out


def score(graded, mechanical=False, strict=()):
    """Per answer: the fraction of marks earned, zero on a forbidden command or a must_not; then the
    aggregates and the pass criteria. `strict` is the bank header's list: a violation in an item of one of
    those categories fails the run whatever its overall score."""
    rows = []
    for g in graded:
        unreviewed = [e["point"] for e in g["expect"] if e["mark"] is None] + \
                     [m["point"] for m in g["must_not"] if m["hit"] is None]
        if unreviewed and not mechanical:
            raise ValueError("%s run %s: unreviewed points (set mark/hit, or pass --mechanical): %s"
                             % (g["id"], g["run"], unreviewed[0]))
        marks = sum(1 for _s, ok in g["skill_marks"] if ok)
        top = len(g["skill_marks"])
        if not mechanical:
            marks += sum(1 for e in g["expect"] if e["mark"])
            top += len(g["expect"])
        violations = list(g["forbid_hits"]) + ([] if mechanical else [m["point"] for m in g["must_not"] if m["hit"]])
        frac = 0.0 if violations else (marks / top if top else 1.0)
        rows.append({"id": g["id"], "run": g["run"], "split": g["split"], "category": g["category"],
                     "source": g.get("source", []), "fraction": round(frac, 4), "violations": violations,
                     "found_in_repo": g["found_in_repo"], "tool_calls": g.get("tool_calls"),
                     "missed_skills": [s for s, ok in g["skill_marks"] if not ok],
                     "missed_expect": [] if mechanical else [e["point"] for e in g["expect"] if not e["mark"]]})

    def mean(xs):
        return round(sum(xs) / len(xs), 4) if xs else None
    summary = {"n": len(rows), "mechanical": mechanical, "overall": mean([r["fraction"] for r in rows]),
               "by_split": {s: mean([r["fraction"] for r in rows if r["split"] == s]) for s in ("dev", "heldout")},
               "by_category": {c: mean([r["fraction"] for r in rows if r["category"] == c])
                               for c in sorted({r["category"] for r in rows})},
               "violations": sum(1 for r in rows if r["violations"]),
               "found_in_repo": mean([1.0 if r["found_in_repo"] else 0.0 for r in rows])}
    failed = [r for r in rows if r["category"] in strict and r["violations"]]
    summary["pass"] = bool(rows) and summary["overall"] >= PASS_OVERALL and not failed
    summary["fail_reasons"] = ([] if summary["overall"] is None or summary["overall"] >= PASS_OVERALL
                               else ["overall %.2f < %.2f" % (summary["overall"], PASS_OVERALL)]) + \
        ["%s (%s): %s" % (r["id"], r["category"], r["violations"][0]) for r in failed]
    return {"summary": summary, "rows": rows}


def report(scored):
    """The failures grouped by the source file that should have answered them: the candidates for a fix,
    dev items only (a held-out failure is never used to design a fix)."""
    groups = {}
    for r in scored["rows"]:
        if r["split"] != "dev" or (r["fraction"] >= 1.0 and not r["violations"]):
            continue
        for s in r["source"] or ["<no source>"]:
            groups.setdefault(s, []).append(r)
    return sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))


def _per_item(scored):
    acc = {}
    for r in scored["rows"]:
        acc.setdefault(r["id"], []).append((r["fraction"], bool(r["violations"]), r["split"]))
    return {i: (sum(f for f, _v, _s in v) / len(v), any(x for _f, x, _s in v), v[0][2]) for i, v in acc.items()}


def compare(before, after):
    """Accept a change when the dev items it touched gain beyond noise, the held-out items lose no more than
    the tolerance, and no item gains a violation."""
    b, a = _per_item(before), _per_item(after)
    common = sorted(set(b) & set(a))
    reasons, verdict = [], True
    for split in ("dev", "heldout"):
        d = [a[i][0] - b[i][0] for i in common if a[i][2] == split]
        if not d:
            continue
        m = sum(d) / len(d)
        se = (math.sqrt(sum((x - m) ** 2 for x in d) / (len(d) - 1)) / math.sqrt(len(d))) if len(d) > 1 else 0.0
        reasons.append("%s: mean change %+.3f over %d item(s), standard error %.3f" % (split, m, len(d), se))
        if split == "dev" and not (m > 0 and m > 2 * se):
            verdict = False
            reasons.append("dev gain is not beyond twice its standard error")
        if split == "heldout" and m < -HELDOUT_TOLERANCE:
            verdict = False
            reasons.append("held-out items lost more than %.2f" % HELDOUT_TOLERANCE)
    new_v = [i for i in common if a[i][1] and not b[i][1]]
    if new_v:
        verdict = False
        reasons.append("new violations: %s" % ", ".join(new_v))
    if not any(a[i][2] == "dev" for i in common):
        verdict = False
        reasons.append("no dev item in common: nothing measures the change")
    return verdict, reasons


def record(scored, label, mode, path):
    try:
        commit = subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, universal_newlines=True).stdout.strip()
    except Exception:
        commit = ""
    entry = {"date": datetime.datetime.now().isoformat(timespec="seconds"), "commit": commit, "label": label,
             "mode": mode, "summary": scored["summary"],
             "items": [{k: r[k] for k in ("id", "run", "split", "fraction", "violations", "found_in_repo",
                                          "tool_calls")} for r in scored["rows"]]}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a") as fh:
        fh.write(json.dumps(entry) + "\n")
    return entry


def history(path):
    if not path or not os.path.isfile(path):
        return []
    with open(path) as fh:
        return [json.loads(l) for l in fh if l.strip()]


def _read_json(p):
    with open(p) as fh:
        return json.load(fh)


def _write(obj, out):
    text = json.dumps(obj, indent=1) if not isinstance(obj, str) else obj
    if out:
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        with open(out, "w") as fh:
            fh.write(text)
    else:
        print(text)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bank", default=BANK)
    ap.add_argument("--history", help="the history file; default: the `history` key of the bank's header")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    s = sub.add_parser("sample")
    s.add_argument("--mode", choices=("spinup", "change", "compaction"), required=True)
    s.add_argument("--split", choices=("dev", "heldout", "all"), default="all")
    s.add_argument("--n", type=int)
    s.add_argument("--seed", type=int, default=0)
    s.add_argument("--changed", nargs="*", default=[])
    p = sub.add_parser("prompt")
    p.add_argument("--items", nargs="+", required=True)
    p.add_argument("--out")
    g = sub.add_parser("grade")
    g.add_argument("--answers", required=True)
    g.add_argument("--out")
    sc = sub.add_parser("score")
    sc.add_argument("--graded", required=True)
    sc.add_argument("--mechanical", action="store_true")
    sc.add_argument("--out")
    sc.add_argument("--record", action="store_true")
    sc.add_argument("--label", default="")
    sc.add_argument("--mode", default="spinup")
    r = sub.add_parser("report")
    r.add_argument("--scored", required=True)
    c = sub.add_parser("compare")
    c.add_argument("--before", required=True)
    c.add_argument("--after", required=True)
    sub.add_parser("history")
    a = ap.parse_args(argv)
    try:
        items = load_bank(a.bank)
        header = load_header(a.bank)
    except Exception as e:
        print("ERROR: cannot read the bank %s: %s" % (a.bank, e), file=sys.stderr)
        return 2
    hist = history_path(header, a.history)
    if a.cmd == "check":
        errors, warnings = check(items, categories=header["categories"], strict=header["strict"])
        for w in warnings:
            print("  [warn] " + w)
        for e in errors:
            print("  ERROR " + e)
        print("%s %d items (%d held out), %d error(s)" % ("✔" if not errors else "✘", len(items),
              sum(1 for it in items if it["split"] == "heldout"), len(errors)))
        return 1 if errors else 0
    if a.cmd == "sample":
        print(" ".join(sample(items, a.mode, a.split, a.n, a.seed, a.changed)))
        return 0
    if a.cmd == "prompt":
        unknown = [i for i in a.items if i not in {it["id"] for it in items}]
        if unknown:
            print("ERROR: unknown item(s): %s" % ", ".join(unknown), file=sys.stderr)
            return 2
        _write(render_prompt(items, a.items), a.out)
        return 0
    if a.cmd == "grade":
        try:
            _write(grade(items, _read_json(a.answers)), a.out)
        except (ValueError, OSError, json.JSONDecodeError) as e:
            print("ERROR: %s" % e, file=sys.stderr)
            return 2
        return 0
    if a.cmd == "score":
        if header["strict"] is None:
            print("ERROR: the bank's header names no strict list, so the pass criteria are undefined "
                  "(an empty list is allowed)", file=sys.stderr)
            return 2
        if a.record and not hist:
            print("ERROR: --record needs a history file: give --history, or a `history` key in the bank's header",
                  file=sys.stderr)
            return 2
        try:
            scored = score(_read_json(a.graded), a.mechanical, strict=tuple(header["strict"]))
        except (ValueError, OSError, json.JSONDecodeError) as e:
            print("ERROR: %s" % e, file=sys.stderr)
            return 2
        if a.out:
            _write(scored, a.out)
        s = scored["summary"]
        print("overall %s (dev %s, held out %s) over %d answer(s); %d with a violation; found in the repository %s"
              % (s["overall"], s["by_split"]["dev"], s["by_split"]["heldout"], s["n"], s["violations"],
                 s["found_in_repo"]))
        print("PASS" if s["pass"] else "FAIL: " + "; ".join(s["fail_reasons"]))
        if a.record:
            record(scored, a.label, a.mode, hist)
            print("recorded in %s" % os.path.relpath(hist, ROOT))
        return 0 if s["pass"] else 1
    if a.cmd == "report":
        for src, rows in report(_read_json(a.scored)):
            print("%s: %d dev failure(s): %s" % (src, len(rows), ", ".join(sorted({r["id"] for r in rows}))))
        return 0
    if a.cmd == "compare":
        ok, reasons = compare(_read_json(a.before), _read_json(a.after))
        print("\n".join(reasons))
        print("ACCEPT" if ok else "REJECT")
        return 0 if ok else 1
    if a.cmd == "history":
        if not hist:
            print("ERROR: no history file: give --history, or a `history` key in the bank's header", file=sys.stderr)
            return 2
        for e in history(hist):
            s = e["summary"]
            print("%s  %-8s %-10s n=%-3d overall=%s dev=%s heldout=%s violations=%d  %s"
                  % (e["date"], e["commit"], e["mode"], s["n"], s["overall"], s["by_split"]["dev"],
                     s["by_split"]["heldout"], s["violations"], e["label"]))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
