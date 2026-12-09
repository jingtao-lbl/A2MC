#!/usr/bin/env python3
"""Generate a model's build lineage, MODEL_BUILDS.md in its template: which archived build each case's finished rounds ran, what each build changes, and which records and knowledge-base patches describe it.

visibility: public

WHY. Which build a new case or a new round should start from, and which fixes each archived build
carries, is recorded in four places, each holding one piece: the model's binary archive manifest,
each case's round ledger, each case's model-evolution records, and the knowledge-base milestone
registry. This derives one page per model from them, at the model's template:

    use_cases/<Prefix>_template/memory/model_evolution/MODEL_BUILDS.md   (and MODEL_BUILDS.json)

WHEN IT MOVES (the PI's design, dev log
`memory/dev_logs_adapterkit/20261128m_The_Build_Page_Publishes_Finished_Rounds_At_Their_Housekeeping.md`).
The latest model version is checked at two moments only: when a case
is created (`onboard-case` Step 1A) and when a new calibration round starts (`phase0-design`). During
a round a case keeps its own model-evolution records; nothing outside the case reacts to them. At the
end of the round, `round-housekeeping` regenerates this page, and the next round of any case on the
model starts from the latest build it lists. So the page PUBLISHES ONLY FINISHED ROUNDS: a round whose
offline state (`memory/workflow_state_offline_r<NN>.json`) records its housekeeping, or one a later
round of the same case has followed. A round still under way, its records and the changes it made are
left out, so regenerating the page in any case's housekeeping never publishes another case's
unfinished work.

  * a case's row shows its newest published round and the build that round ended on (its last
    adoption, else its base);
  * a ledger change is published once the first round that ran it (its `rounds_after`, else its
    adoption's round) is published;
  * a model-evolution record is published with the round its file name carries (`_r<NN>_`);
  * an archived build no published round ran or named is listed by name and date only.

IT RECORDS, IT DOES NOT DECIDE. A case's choice of build is the case's, recorded in its round ledger
and its own model-evolution record. "Newest" means the newest archive date; whether one build
contains another's fix is a git-ancestry question in the model checkout
(`git merge-base --is-ancestor <older> <newer>`), which this repository-only tool cannot answer.

NOT SHIPPED. The generated files list this repository's cases, so both sync legs leave them out; a
downstream clone runs this tool and gets a page of its own cases.

SOURCES, read from the git INDEX (what the next commit holds; no filesystem walk, and never another
session's uncommitted edits in a shared clone):
  1. the binary archive manifest: `tools/binary_archive_manifest.py::ARCHIVES[<model>]`, the first
     copy that exists, and whether the copies agree;
  2. each case's `config/calibration_rounds.yaml` `model_change_ledger` (round binaries, adoptions,
     verified changes) and its round states, `memory/workflow_state_offline_r<NN>.json`;
  3. each case's `memory/model_evolution/*.md`;
  4. `rag/milestones.json`: the model's knowledge-base profiles and their patches.

Usage:
    python3 tools/model_build_lineage.py --model ecosim        # write that model's two files
    python3 tools/model_build_lineage.py --all                 # every model with a manifest and a template
    python3 tools/model_build_lineage.py --all --check         # exit 1 when a file on disk is stale
    python3 tools/model_build_lineage.py --staged              # pre-commit: exit 1 and name the pages a
                                                               # staged source has made stale; writes nothing
    python3 tools/model_build_lineage.py --model ecosim --stdout

FAILS (`--check`, or `--staged` without `--write`, exit 1) when a model's MODEL_BUILDS.md or .json on
disk differs from what its sources generate: a hand edit, or a published round's sources changed
without regenerating. Exit 2 on a usage error.

Author: Jing Tao with Claude on Perlmutter
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = "memory/model_evolution"
MD_NAME, JSON_NAME = "MODEL_BUILDS.md", "MODEL_BUILDS.json"

_COMMIT_IN_SOURCE = re.compile(r"(?:\bcommit\s+|@\s*)([0-9a-f]{7,40})\b")
_BRANCH_IN_SOURCE = re.compile(r"\bbranch\s+([^\s,()@]+)")
_HEX_TOKEN = re.compile(r"^[0-9a-f]{7,40}$")
_ISO_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})")
_BUILD_DIR = re.compile(r"build_archive/([^/\s\"']+)/")
_STATE_FILE = re.compile(r"/workflow_state_offline_r(\d+)\.json$")
_RECORD_ROUND = re.compile(r"_model_evolution_r(\d{2})_")


def git_files(root, *specs):
    """Files in the git INDEX matching the pathspecs: what the next commit holds, never a disk walk."""
    out = subprocess.run(["git", "-C", str(root), "ls-files", "--cached", "--", *specs],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, universal_newlines=True)
    return sorted({line for line in out.stdout.splitlines() if line})


def read_index(root, rel):
    """A file's content as the INDEX holds it (staged or committed), or None when it is not there.

    Read from the index rather than the disk so the page derives from what is committed, never from
    another session's uncommitted edits in a shared clone, and so a check at commit judges exactly
    what the commit carries."""
    out = subprocess.run(["git", "-C", str(root), "show", ":" + rel], stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, universal_newlines=True)
    return out.stdout if out.returncode == 0 else None


def staged_paths(root):
    out = subprocess.run(["git", "-C", str(root), "diff", "--cached", "--name-only"], stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, universal_newlines=True)
    return [line for line in out.stdout.splitlines() if line]


def cell(text, limit=None):
    """One markdown table cell: no pipes, no line breaks, optionally cut at the first sentence."""
    s = " ".join(str(text or "").split()).replace("|", "\\|")
    if limit and len(s) > limit:
        cut = s.find(". ")
        s = s[:cut + 1] if 0 < cut < limit else s[:limit].rstrip() + "..."
    return s


def short(commit):
    return (commit or "")[:8]


# ----------------------------------------------------------------------------------------------
# 1. the archive manifest

def parse_archive(a):
    """The fields the page needs from one manifest entry; nothing is inferred beyond what it says."""
    label, source = a.get("label", ""), a.get("source") or ""
    m = _COMMIT_IN_SOURCE.search(source)
    commit = m.group(1) if m else ""
    if not commit:                                    # the label carries it: <name>_<commit>[_...]
        for tok in reversed(label.split("_")):
            if _HEX_TOKEN.match(tok):
                commit = tok
                break
    b = _BRANCH_IN_SOURCE.search(source)
    archived = (a.get("archived") or "").strip()
    d = _ISO_DATE.search(archived)
    return {
        "label": label,
        "commit": short(commit),
        "branch": b.group(1) if b else "",
        "pushed": "no" if "not pushed" in source else "",
        "archived": d.group(1) if d else "",
        "archived_raw": "" if d else archived,
        "change": a.get("change") or "",
        "runtime_switches": a.get("runtime_switches") or "",
        "sha256_prefix": (a.get("sha256") or "")[:8],
    }


def read_manifests(root, paths):
    """(archives, the copies read, whether they agree)."""
    copies = []
    for p in paths:
        p = Path(p)
        rel = str(p.relative_to(root)) if p.is_absolute() and str(p).startswith(str(root)) else str(p)
        text = read_index(root, rel)
        if text is None:
            continue
        try:
            copies.append((rel, json.loads(text).get("archives") or []))
        except ValueError:
            continue
    if not copies:
        return [], [], True
    first = copies[0][1]
    agree = all(c[1] == first for c in copies[1:])
    return [parse_archive(a) for a in first], [c[0] for c in copies], agree


# ----------------------------------------------------------------------------------------------
# 2-3. the cases, published round by round

def case_names(root, prefix):
    names = set()
    for f in git_files(root, "use_cases/%s_*/config/*" % prefix, "use_cases/%s_*/memory/model_evolution/*" % prefix,
                       "use_cases/%s_*/memory/workflow_state_offline_r*.json" % prefix):
        name = f.split("/")[1]
        if name.split("_", 1)[0] == prefix and not name.endswith("_template"):
            names.add(name)
    return sorted(names)


def round_states(root, case):
    """(the case's published rounds, its newest round with a state file or None, whether that newest
    round's state records its close).

    A round is published when its state records its housekeeping, or when a later round of the case
    has a state file (a superseded round is finished by definition, including one that closed before
    the housekeeping step existed)."""
    rounds = {}
    for f in git_files(root, "use_cases/%s/memory/workflow_state_offline_r*.json" % case):
        m = _STATE_FILE.search(f)
        text = read_index(root, f) if m else None
        if text is None:
            continue
        try:
            d = json.loads(text)
        except ValueError:
            continue
        rounds[int(m.group(1))] = (bool(d.get("housekeeping")), bool(d.get("round_close")))
    if not rounds:
        return set(), None, False
    newest = max(rounds)
    return {r for r, (hk, _rc) in rounds.items() if hk or r < newest}, newest, rounds[newest][1]


def read_ledger(root, case):
    text = read_index(root, "use_cases/%s/config/calibration_rounds.yaml" % case)
    if text is None:
        return None
    try:
        import yaml
        d = yaml.safe_load(text) or {}
    except Exception:
        return None
    led = d.get("model_change_ledger") if isinstance(d, dict) else None
    return led if isinstance(led, dict) else None


def build_of(entry):
    """The archive label a ledger entry binds, read from its archived_build path."""
    m = _BUILD_DIR.search(str(entry.get("archived_build") or ""))
    return m.group(1) if m else ""


def round_builds(led, published):
    """{round: [entries in order: its base, then its adoptions]} for the published rounds."""
    out = {}
    for k, v in ((led or {}).get("round_binaries") or {}).items():
        if not (str(k).isdigit() and isinstance(v, dict) and int(k) in published):
            continue
        out[int(k)] = [v] + [a for a in (v.get("adoptions") or []) if isinstance(a, dict)]
    return out


def first_round(change):
    """The first round that ran a ledger change: its `rounds_after`, else its adoption's round."""
    after = [r for r in (change.get("rounds_after") or []) if isinstance(r, int)]
    if after:
        return min(after)
    ad = change.get("adoption") if isinstance(change.get("adoption"), dict) else {}
    return ad.get("round") if isinstance(ad.get("round"), int) else None


def names_build(text, a):
    """Does a text name this archive, by its label or (when it has one) its commit?"""
    if re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(a["label"]), text):
        return True
    return bool(a["commit"]) and re.search(r"(?<![0-9a-f])%s" % re.escape(a["commit"]), text) is not None


def title_of(text, fallback):
    m = re.search(r"^#\s+(.+)$", text, re.M)
    return m.group(1).strip() if m else fallback


def read_cases(root, prefix, archives):
    cases = []
    for case in case_names(root, prefix):
        published, newest, closed = round_states(root, case)
        led = read_ledger(root, case)
        builds = round_builds(led, published)
        last = max(builds) if builds else None
        cur = builds[last][-1] if last is not None else {}
        records, held = [], 0
        for f in git_files(root, "use_cases/%s/memory/model_evolution/*.md" % case):
            if f.endswith("/README.md"):
                continue
            m = _RECORD_ROUND.search(f)
            if not m or int(m.group(1)) not in published:
                held += 1
                continue
            text = read_index(root, f)
            if text is None:
                continue
            records.append({"stem": f.split("/")[-1][:-3], "round": int(m.group(1)),
                            "title": title_of(text, f.split("/")[-1]),
                            "builds": [a["label"] for a in archives if names_build(text, a)]})
        changes, held_changes = [], 0
        for c in ((led or {}).get("changes") or []):
            if not isinstance(c, dict):
                continue
            r = first_round(c)
            if r is None or r not in published:
                held_changes += 1
                continue
            adop = c.get("adoption") if isinstance(c.get("adoption"), dict) else {}
            changes.append({"id": str(c.get("id") or ""), "commit": short(str(c.get("commit") or "")),
                            "first_round": r, "title": str(c.get("title") or ""),
                            "affects_science": str(c.get("affects_science", "")),
                            "v0_at_equality": str(c.get("v0_at_equality", "")),
                            "adoption": str(adop.get("status") or "")})
        cases.append({
            "case": case,
            "published_rounds": sorted(published),
            "newest_round": newest,
            "newest_closed": closed,
            "round": last,
            "build": build_of(cur) if cur else "",
            "commit": short(str(cur.get("commit") or "")),
            "branch": str(cur.get("branch") or ""),
            "runtime_switches": str(cur.get("runtime_switches") or ""),
            "record": str(cur.get("record") or ""),
            "has_ledger": led is not None,
            "ran": sorted({build_of(e) for es in builds.values() for e in es} - {""}),
            "records": records,
            "changes": changes,
            "held": {"records": held, "changes": held_changes},
        })
    return cases


# ----------------------------------------------------------------------------------------------
# 4. the knowledge-base profiles

def read_profiles(root, model):
    try:
        reg = json.loads(read_index(root, "rag/milestones.json") or "")["milestones"]
    except (ValueError, KeyError, TypeError):
        return []
    out = []
    for name in sorted(reg):
        ms = reg[name]
        if (ms.get("adapter") or "fates") != model:
            continue
        out.append({"profile": name, "commit": short(ms.get("model_commit_built") or ""),
                    "branch": ms.get("model_branch") or "",
                    "patches": [{"commit": short(p.get("commit") or ""), "date": p.get("date") or "",
                                 "summary": p.get("summary") or ""} for p in (ms.get("patches") or [])]})
    return out


# ----------------------------------------------------------------------------------------------

def lineage(root, model, prefix, manifests):
    archives, copies, agree = read_manifests(root, manifests)
    archives.sort(key=lambda a: (a["archived"] == "", "" if not a["archived"] else
                                 "".join(chr(255 - ord(ch)) for ch in a["archived"]), a["label"]))
    cases = read_cases(root, prefix, archives)
    for a in archives:
        a["ran_by"] = sorted(c["case"] for c in cases if a["label"] in c["ran"])
        a["named_by"] = sorted("%s/%s" % (c["case"], r["stem"]) for c in cases for r in c["records"]
                               if a["label"] in r["builds"])
    newest = next((a for a in archives if a["ran_by"] and a["archived"]), None)
    return {"model": model, "prefix": prefix, "archives": archives, "cases": cases,
            "newest_published_build": ({"label": newest["label"], "commit": newest["commit"],
                                        "archived": newest["archived"], "ran_by": newest["ran_by"]}
                                       if newest else None),
            "profiles": read_profiles(root, model),
            "sources": {"manifests": copies, "manifest_copies_agree": agree,
                        "ledgers": ["use_cases/%s/config/calibration_rounds.yaml" % c["case"]
                                    for c in cases if c["has_ledger"]],
                        "records": sum(len(c["records"]) for c in cases),
                        "milestones": "rag/milestones.json"}}


def render_md(d):
    m, p = d["model"], d["prefix"]
    L = ["# %s builds: what each case's finished rounds ran, and what each archived build carries" % p, "",
         "> **Generated** by `python3 tools/model_build_lineage.py --model %s`, at the end of a calibration round "
         "by `round-housekeeping`. Do not edit it by hand. It publishes only FINISHED rounds: a round whose "
         "housekeeping is recorded, or one a later round of the same case has followed. A round under way "
         "keeps its model changes in its own case until then. It lists this repository's cases, so the sync "
         "legs do not ship it; a downstream clone generates its own." % m, "",
         "**Read it** when a new case chooses its build (`onboard-case` Step 1A) and when a new round of a case "
         "starts (`phase0-design`): start from the newest build a finished round ran, unless the case records "
         "why not. It records and does not decide. \"Newest\" means the newest archive date; whether one build "
         "contains another's fix is a git-ancestry question in the model checkout "
         "(`git merge-base --is-ancestor <older> <newer>`).", ""]
    nb = d["newest_published_build"]
    L += ["**The newest build a finished round ran:** " +
          ("`%s` (commit %s, archived %s), run by %s." % (nb["label"], nb["commit"], nb["archived"],
                                                         ", ".join(nb["ran_by"])) if nb else "none yet."), ""]
    L += ["## What each case's newest finished round ran", "",
          "From each case's round ledger (`config/calibration_rounds.yaml`): its newest published round, and the "
          "build that round ended on (its last adoption, else its base).", "",
          "| case | finished rounds | newest | build it ended on | commit | branch | runtime switches | recorded in | not yet published |",
          "|---|---|---|---|---|---|---|---|---|"]
    for c in d["cases"]:
        rounds = ", ".join(str(r) for r in c["published_rounds"]) or "none"
        pending = []
        if c["newest_round"] is not None and c["newest_round"] not in c["published_rounds"]:
            pending.append(("round %d closed, its housekeeping not recorded" if c["newest_closed"]
                            else "round %d under way") % c["newest_round"])
        if c["newest_round"] is None:
            pending.append("no round state")
        if c["held"]["records"]:
            pending.append("%d record(s)" % c["held"]["records"])
        if c["held"]["changes"]:
            pending.append("%d ledger change(s)" % c["held"]["changes"])
        newest = c["round"] if c["round"] is not None else ("no model_change_ledger" if not c["has_ledger"] else "")
        L.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            c["case"], rounds, newest, "`%s`" % c["build"] if c["build"] else "", c["commit"], cell(c["branch"]),
            cell(c["runtime_switches"], 160), cell(c["record"]), "; ".join(pending)))
    changes = [(c["case"], x) for c in d["cases"] for x in c["changes"]]
    if changes:
        L += ["", "## Model changes verified in a case's finished rounds", "",
              "From each case's round ledger: a change to the model's source, the first round that ran it, whether "
              "it affects the science, whether its switch-off build reproduces its parent (V0 at equality), and the "
              "case's decision.", "",
              "| case | change | commit | first round | what it does | affects science | V0 at equality | adoption |",
              "|---|---|---|---|---|---|---|---|"]
        for case, x in changes:
            L.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
                case, cell(x["id"]), x["commit"], x["first_round"], cell(x["title"], 200),
                cell(x["affects_science"]), cell(x["v0_at_equality"]), cell(x["adoption"])))
    shown = [a for a in d["archives"] if a["ran_by"] or a["named_by"]]
    L += ["", "## Builds a finished round ran or named, newest archive date first", "",
          "From the binary archive manifest. A blank archive date means the manifest records none in a dated "
          "form; the raw text it does record is kept in the `.json`.", "",
          "| build | commit | branch | pushed | archived | what it changes | runtime switches | ran by | records that name it |",
          "|---|---|---|---|---|---|---|---|---|"]
    for a in shown:
        L.append("| `%s` | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            a["label"], a["commit"], cell(a["branch"]), a["pushed"], a["archived"], cell(a["change"], 220),
            cell(a["runtime_switches"], 160), ", ".join(a["ran_by"]), cell(", ".join(a["named_by"]))))
    rest = [a for a in d["archives"] if not (a["ran_by"] or a["named_by"])]
    if rest:
        L += ["", "**Archived, but run or named by no finished round:** " +
              "; ".join("`%s`%s" % (a["label"], " (%s)" % a["archived"] if a["archived"] else "") for a in rest) + "."]
    L += ["", "## Model-evolution records of finished rounds, by case", "",
          "Each case's `memory/model_evolution/` records whose round is published, and the archived builds each "
          "names by label or commit.", "", "| case | round | record | title | builds it names |",
          "|---|---|---|---|---|"]
    for c in d["cases"]:
        for r in c["records"]:
            L.append("| %s | %d | `%s` | %s | %s |" % (c["case"], r["round"], r["stem"], cell(r["title"]),
                                                      ", ".join("`%s`" % b for b in r["builds"])))
    L += ["", "## Knowledge-base profiles", "",
          "From `rag/milestones.json`: the commit each profile was built at, and the commits it was patched "
          "to since.", "", "| profile | built at | branch | patches |", "|---|---|---|---|"]
    for pr in d["profiles"]:
        pat = "; ".join("%s (%s)%s" % (x["commit"], x["date"][:10], ": " + cell(x["summary"], 120) if x["summary"] else "")
                        for x in pr["patches"]) or "none"
        L.append("| `%s` | %s | %s | %s |" % (pr["profile"], pr["commit"], cell(pr["branch"]), pat))
    s = d["sources"]
    L += ["", "## Sources", "",
          "- binary archive manifest: %s (%s)" % (", ".join("`%s`" % x for x in s["manifests"]) or "none",
                                                  "the copies agree" if s["manifest_copies_agree"]
                                                  else "the copies DIFFER; the first is used"),
          "- round ledgers: %s" % (", ".join("`%s`" % x for x in s["ledgers"]) or "none"),
          "- round states: each case's `memory/workflow_state_offline_r<NN>.json`",
          "- model-evolution records of finished rounds: %d" % s["records"],
          "- knowledge-base profiles: `%s`" % s["milestones"], ""]
    return "\n".join(L)


def models_with_templates(root):
    """[(model, prefix, manifests)] for every model with an archive manifest and a template folder."""
    sys.path.insert(0, str(root / "tools"))
    import binary_archive_manifest as bam
    import create_use_case as cuc
    out = []
    for model in sorted(bam.ARCHIVES):
        prefix = cuc._read_prefix(model)
        if prefix and (root / "use_cases" / ("%s_template" % prefix)).is_dir():
            out.append((model, prefix, [str(x) for x in bam.ARCHIVES[model].get("manifests") or []]))
    return out


def outputs(root, prefix):
    d = root / "use_cases" / ("%s_template" % prefix) / OUT_DIR
    return d / MD_NAME, d / JSON_NAME


def generate(root, model, prefix, manifests):
    d = lineage(root, model, prefix, manifests)
    return render_md(d), json.dumps(d, indent=1, sort_keys=True) + "\n"


def sync_model(root, model, prefix, manifests, write):
    """The model's output files that differ from what its sources generate; rewritten when `write`."""
    md, js = generate(root, model, prefix, manifests)
    changed = []
    for path, text in zip(outputs(root, prefix), (md + "\n", js)):
        if (path.read_text() if path.is_file() else None) == text:
            continue
        changed.append(str(path.relative_to(root)))
        if write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
    return changed


def touches(path, prefix, manifests, root):
    """Is a repository path one of this model's sources (or its outputs)?"""
    rels = {str(Path(x).relative_to(root)) if str(x).startswith(str(root)) else str(x) for x in manifests}
    if path in rels or path in ("rag/milestones.json", "tools/model_build_lineage.py",
                                "tools/binary_archive_manifest.py"):
        return True
    parts = path.split("/")
    if len(parts) >= 4 and parts[0] == "use_cases" and parts[1].split("_", 1)[0] == prefix:
        return (path.endswith("/config/calibration_rounds.yaml") or "/".join(parts[2:4]) == OUT_DIR
                or (parts[2] == "memory" and parts[3].startswith("workflow_state_offline_r")))
    return False


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--model", help="one model key, e.g. ecosim")
    g.add_argument("--all", action="store_true", help="every model with an archive manifest and a template")
    g.add_argument("--staged", action="store_true", help="the models whose sources are staged (pre-commit)")
    ap.add_argument("--check", action="store_true", help="exit 1 when a file on disk is stale; write nothing")
    ap.add_argument("--write", action="store_true", help="with --staged: write the stale files and print their paths")
    ap.add_argument("--stdout", action="store_true", help="print the page instead of writing it")
    a = ap.parse_args(argv)
    root = ROOT
    todo = models_with_templates(root)
    if a.model:
        todo = [t for t in todo if t[0] == a.model]
        if not todo:
            print("model_build_lineage: %s has no archive manifest entry or no template folder" % a.model,
                  file=sys.stderr)
            return 2
    elif a.staged:
        st = staged_paths(root)
        todo = [t for t in todo if any(touches(p, t[1], t[2], root) for p in st)]
    stale = []
    for model, prefix, manifests in todo:
        if a.stdout:
            sys.stdout.write(generate(root, model, prefix, manifests)[0] + "\n")
            continue
        write = not (a.check or (a.staged and not a.write))
        changed = sync_model(root, model, prefix, manifests, write)
        if write:
            for rel in changed:
                print(rel)
        else:
            stale += changed
    if stale:
        print("model_build_lineage: behind its sources, regenerated at the round's housekeeping with "
              "`python3 tools/model_build_lineage.py --model <model>`: " + ", ".join(stale), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
