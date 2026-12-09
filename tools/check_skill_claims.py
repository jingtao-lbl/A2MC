#!/usr/bin/env python3
"""Verify a log's "Skills and memory invoked" claim against what was ACTUALLY invoked.

visibility: public

THE FAILURE THIS EXISTS FOR. On 2026-08-22 the R3 Phase 1/2/3/4 calibration logs each listed
their `phaseN` skill under "**Skills:**" without the skill having been invoked. The phases were
worked from recollection of the conventions and the claim was written as though the skill had
been consulted. The PI caught it; nothing mechanical did. Invoking `phase3-diagnosis` afterwards
immediately surfaced a requirement it would have enforced -- a sim-vs-obs time series per scored
target, absent from two phases -- so the false claim had a real cost, not just a cosmetic one.

That section exists precisely to expose analysis done without checking the source of truth. An
untrue entry there is worse than an empty one: it converts a missing check into a passed one.

WHY THIS CAN BE CHECKED AT ALL. The coding-agent transcript records each Skill invocation as a
`tool_use` block, so "which skills were actually invoked" is ground truth on disk rather than a
matter of recollection. This reads the project's transcripts and compares.

    python3 tools/check_skill_claims.py <log.md> [more.md ...]
    python3 tools/check_skill_claims.py --staged

EXIT 0 clean · 1 WARN (cannot verify) · 2 ERROR (a claimed skill was never invoked, OR was last
invoked before this session's most recent COMPACTION -- see below)

COMPACTION IS A SCOPE BOUNDARY (PI, 2026-09-06). Session scope alone was too loose in one specific
way: a compaction discards a skill's TEXT from the agent's context while leaving its invocation in
the transcript, so a claim stayed verifiable after the instructions it names were gone. The
justification this file used to give -- "a skill invoked on its first day is still loaded and
governing on its third" -- is exactly what compaction falsifies. Measured on the session that
prompted this: SEVEN compaction boundaries, and only 6 of 23 distinct skills invoked after the last
one; the agent then wrote a log into a retired stream because the governing skill had not been
re-read since a boundary. So a claim whose last invocation precedes the newest `compact_boundary`
is an ERROR: re-invoke the skill, or drop the claim.

SCOPED TO LOGS BEING ADDED, for the same reason `staged_new_reports` is. A log's capability section
describes the session that WROTE it; a later EDIT (a supersede banner, a corrected number) happens
after further compactions and would fail every correct log, which would train people to strip true
claims to get a commit through -- the exact inversion this check exists to prevent.

DEGRADES LOUDLY, NEVER SILENTLY. With no transcripts available -- a different harness, a pruned
directory -- this reports "cannot verify" and exits 1. It must never print a clean result it did
not earn; that would be the same defect it is built to catch, one level up.

Author: Jing Tao with Claude
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO / ".claude" / "skills"

#: EFFECTIVE DATE. Verification is against the CURRENT session's transcript, which can say nothing
#: about a log written in an earlier session -- so every historical log would be flagged as unverified
#: and the check would be permanently red, which is how a check stops being read (same reasoning as
#: the embed rule, v2.273). Measured: without this, 15 logs from 2026-08-10/11 were flagged.
#: Logs stamped before this date are exempt, and the exempt COUNT is printed so the backlog is a
#: visible decision rather than a disappeared one.
CLAIMS_RULE_EFFECTIVE = "20260822"

#: Transcript roots, most specific first. The dir name is the project path with separators
#: replaced by '-', which is how the harness names it.
def transcript_dirs() -> list[Path]:
    base = Path.home() / ".claude" / "projects"
    if not base.is_dir():
        return []
    slug = str(REPO).replace("/", "-")
    cands = [base / slug]
    # A clone reached by another path (symlink, $HOME vs /global/u1) gets a different slug, so
    # fall back to any project dir whose name ends with the repo's basename.
    cands += [d for d in base.iterdir()
              if d.is_dir() and d.name.endswith("-" + REPO.name) and d not in cands]
    return [d for d in cands if d.is_dir()]


def known_skills() -> set[str]:
    if not SKILLS_DIR.is_dir():
        return set()
    return {d.name for d in SKILLS_DIR.iterdir() if (d / "SKILL.md").is_file()}


def _transcripts() -> list[Path]:
    """Every transcript of this project, newest first."""
    return sorted((f for d in transcript_dirs() for f in d.glob("*.jsonl")),
                  key=lambda p: p.stat().st_mtime, reverse=True)


def _session_transcript(files):
    """The transcript of the session running this check, named by the harness's session id.

    Claude Code exports `CLAUDE_CODE_SESSION_ID` into its shell, a `git commit` run there hands it
    to the pre-commit hook, and the session's transcript is `<id>.jsonl`. None when the variable is
    unset (a human terminal, another harness) or names no transcript here. Taken from `main`'s
    c24a2d080 (memory/dev_logs_adapterkit/20261103e_*).
    """
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "").strip()
    return next((f for f in files if f.stem == sid), None) if sid else None


#: The tool calls that write a file. A log's author is the session that last made one on its path.
WRITE_TOOLS = ("Write", "Edit", "MultiEdit")


def _last_write(blob: str, name: str) -> str:
    """Timestamp of this transcript's LAST Write or Edit whose `file_path` is the log `name`, or "".

    The path finds candidate lines cheaply; the record is then PARSED, because a Bash command or a
    tool result can end in the same path, and only a structured write block is authorship. Same
    reason the compaction boundary in `_scan` is matched by its subtype rather than by a phrase.
    """
    needle = "/" + name + '"'
    last = ""
    i = blob.find(needle)
    while i != -1:
        a = blob.rfind("\n", 0, i) + 1
        b = blob.find("\n", i)
        b = len(blob) if b == -1 else b
        line = blob[a:b]
        if any(f'"{t}"' in line for t in WRITE_TOOLS):
            try:
                rec = json.loads(line)
            except Exception:
                rec = None
            msg = rec.get("message") if isinstance(rec, dict) else None
            content = msg.get("content") if isinstance(msg, dict) else None
            for blk in content if isinstance(content, list) else []:
                if (isinstance(blk, dict) and blk.get("type") == "tool_use"
                        and blk.get("name") in WRITE_TOOLS
                        and str((blk.get("input") or {}).get("file_path", "")).endswith("/" + name)):
                    last = max(last, str(rec.get("timestamp") or "0"))
        i = blob.find(needle, b)
    return last


def authoring_transcripts(log_names, files=None) -> dict:
    """-> {log name: (transcript of the session that WROTE it, how chosen)}; (None, "none") if unnamed.

    PER LOG, not one transcript for the whole commit. A commit can carry logs written in this
    session beside a log another session has been READING, and scoring the summed mentions of every
    staged name let the reader win: it named one log hundreds of times, the author named all of
    them fewer times in total, and the author's correct claims were judged against the reader's
    compactions and refused as STALE (memory/dev_logs_adapterkit/20261103d_*).

    AUTHORSHIP IS A WRITE OF THE LOG'S PATH, and it outranks any number of mentions: a session told
    to implement a plan reads the plan log far more often than the session that wrote it. When more
    than one session wrote to the path, the LATEST write wins, because that session produced the
    staged text -- for an edit to an existing log, that is the editor, whose added lines are the
    only claims judged. For a log no recorded write touched (a heredoc, a harness whose tools have
    other names), the CURRENT session wins if it names the log at all, since it is the one
    committing; then the most mentions, which is the earlier behaviour for that case.

    Each value is `(transcript or None, how it was chosen)`.
    """
    files = _transcripts() if files is None else files
    session = _session_transcript(files)
    best = {}
    for f in files:
        try:
            blob = f.read_text(errors="ignore")
        except OSError:
            continue
        for n in log_names:
            # SCORE, do not merely match: one `ls` of a log directory echoes another session's
            # filenames into this transcript, so "mentions it at all" is satisfied by both.
            c = blob.count(n)
            if c:
                key = (_last_write(blob, n), f == session, c)
                if n not in best or key > best[n][0]:
                    best[n] = (key, f)
    out = {}
    for n in log_names:
        if n not in best:
            out[n] = (None, "none")
            continue
        (wrote, is_session, _), f = best[n]
        out[n] = (f, "last write" if wrote else "session id" if is_session else "most mentions")
    return out


def _scan(f: Path) -> tuple[dict, dict, int]:
    """-> ({skill: latest YYYYMMDD invoked}, {skill: line of last invocation}, newest compaction line)."""
    found, pos, boundary = {}, {}, -1
    try:
        with open(f, errors="ignore") as fh:
            for lineno, line in enumerate(fh):
                # A COMPACTION is a structured event, not a phrase: the transcript writes
                # {"subtype": "compact_boundary", "compactMetadata": {...}}. Matching prose
                # instead picks up the agent's own text about compaction, which is why an
                # earlier attempt at this located the boundary at the wrong line.
                if '"compact_boundary"' in line:
                    try:
                        if json.loads(line).get("subtype") == "compact_boundary":
                            boundary = lineno
                    except Exception:
                        pass
                    continue
                # Cheap prefilter: parsing 50 MB of JSON per file is not free.
                if '"Skill"' not in line:
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                content = (rec.get("message") or {}).get("content") or []
                if not isinstance(content, list):
                    continue
                for blk in content:
                    if (isinstance(blk, dict) and blk.get("type") == "tool_use"
                            and blk.get("name") == "Skill"):
                        s = (blk.get("input") or {}).get("skill")
                        if not s:
                            continue
                        s = s.strip().lstrip("/")
                        day = (rec.get("timestamp") or "")[:10].replace("-", "")
                        if day and (s not in found or day > found[s]):
                            found[s] = day
                        pos[s] = lineno       # LAST invocation position wins
    except OSError:
        pass
    return found, pos, boundary


def invoked_skills(log_names=()) -> tuple[dict, dict, int, int]:
    """-> ({skill: latest YYYYMMDD invoked}, {skill: line of last invocation},
           line of the newest compaction or -1, n transcripts read).

    SCOPE IS THE SESSION, not the calendar day, and both alternatives were tried and rejected:

      * ALL transcripts -- too loose. A skill invoked weeks ago in an unrelated context validates
        today's log. Measured: this passed `phase1-exploration` while catching its two siblings.
      * the log's DATE -- too strict. A session runs for days across compaction, and a skill
        invoked on its first day is still loaded and governing on its third. Measured: this
        flagged `calibration-log`, `plotting` and `calibration-discipline` as stale when they had
        genuinely been invoked in the same continuous session.

    So: the CURRENT session. That is the session staging the commit, and a skill invoked anywhere
    in it was actually read.

    IDENTIFYING "THE CURRENT SESSION" IS NOT newest-by-mtime, and that bug produced a FALSE STALE.
    This clone is worked by concurrent sessions (see feedback_commit_only_your_own_changes), and
    their transcripts are written continuously -- measured 2026-09-23, two were one second apart.
    Taking files[:1] by mtime therefore reads whichever session flushed last, which is a coin flip.
    It landed on the wrong one and validated a log against a transcript that never wrote it: the
    OTHER session had `log` before its own compaction boundary, so a correct claim was reported
    STALE, repeatedly and unfixably by the author. The docstring below already names that direction
    as the dangerous one -- a check that fails correct logs "would train people to strip true
    claims".

    So the transcript is selected by AUTHORSHIP: the session that wrote a log necessarily mentions
    its filename, and holds the write that created it. Measured on the same incident -- of 18
    transcripts in the project dir, exactly one contained the staged log's basename (13 times) and
    every other contained it zero times. Authorship is decided PER LOG (`authoring_transcripts`);
    given several names, this returns the session that wrote the most of them, and `main` judges
    each log against its own author through `invoked_skills_by_log`. With no log name, or none
    that any transcript names, it reads the CURRENT session's transcript by the harness's session
    id (`_session_transcript`), and only without one the newest by mtime -- which is what a caller
    asking "has this skill been invoked this session" needs.
    """
    files = _transcripts()
    if not files:
        return {}, {}, -1, 0
    chosen = None
    if log_names:
        authors = [a for a, _ in authoring_transcripts(log_names, files).values() if a]
        if authors:
            chosen = max(dict.fromkeys(authors), key=authors.count)
    chosen = chosen or _session_transcript(files) or files[0]
    return (*_scan(chosen), 1)


def invoked_skills_by_log(log_names) -> tuple[dict, int]:
    """-> ({log name: (found, pos, boundary, transcript, how chosen)}, n distinct transcripts read).

    What `main` judges with: each log against the session that wrote it (`authoring_transcripts`),
    each transcript scanned once however many logs it wrote. A log no transcript names falls back
    to the current session's transcript, else the newest, as `invoked_skills` does.
    """
    files = _transcripts()
    if not files:
        return {}, 0
    authors = authoring_transcripts(log_names, files)
    session = _session_transcript(files)
    scans, out = {}, {}
    for n in log_names:
        t, how = authors.get(n, (None, "none"))
        if t is None:
            t, how = (session, "session id") if session else (files[0], "newest")
        if t not in scans:
            scans[t] = _scan(t)
        out[n] = (*scans[t], t, how)
    return out, len(scans)


#: The MEMORY claim bullet. Memories are surfaced by the harness rather than invoked as a tool,
#: so "did you read it" is NOT verifiable the way a Skill call is. What IS verifiable is whether
#: the memory EXISTS -- an invented or misremembered name is a real and common error, and it makes
#: the citation unresolvable for the next reader.
MEMCLAIM = re.compile(r"^[ \t]*[-*][ \t]*\*\*Memory:?\*\*(.*?)(?=\n[ \t]*[-*][ \t]*\*\*|\n[ \t]*\n|\Z)",
                      re.M | re.S)
MEMNAME = re.compile(r"(?:`|\[\[)((?:feedback|reference|project)_[a-z0-9_]+)(?:`|\]\])")


def claimed_memories(text: str) -> set[str]:
    out = set()
    for m in MEMCLAIM.finditer(text):
        out.update(MEMNAME.findall(m.group(1)))
    return out


def known_memories() -> set[str]:
    d = REPO / ".claude_memory"
    return {f.stem for f in d.glob("*.md")} if d.is_dir() else set()


#: The claim BULLET, including its wrapped continuation lines. Capturing only the first line is
#: silent UNDER-detection -- the worst failure mode for a check, because it reports clean. Measured:
#: the R3 Phase 1 log claims `phase1-exploration` on the SECOND line of the bullet, and a
#: first-line-only pattern passed it while catching its two siblings. The bullet runs until a blank
#: line or the next top-level bullet.
CLAIM = re.compile(r"^[ \t]*[-*][ \t]*\*\*Skills?:?\*\*(.*?)(?=\n[ \t]*[-*][ \t]*\*\*|\n[ \t]*\n|\Z)",
                   re.M | re.S)
BACKTICKED = re.compile(r"`([A-Za-z0-9][A-Za-z0-9._-]*)`")


def claimed_skills(text: str, universe: set[str]) -> set[str]:
    """Backticked tokens on the Skills line that are REAL skill names.

    Restricting to the known-skill universe is what keeps prose out: a line reading
    "`log` (the skill amended)" yields `log`, while "`PhaseLogger`" yields nothing.
    """
    out = set()
    for m in CLAIM.finditer(text):
        for tok in BACKTICKED.findall(m.group(1)):
            if tok in universe:
                out.add(tok)
    return out


# NOTE: git yields paths WITHOUT a leading slash ('memory/dev_logs_adapterkit/x.md'), so a
# test for '/memory/dev_logs' silently matches nothing. That made this check skip every dev
# log while reporting clean -- caught 2026-08-22 by a test that staged a real modified log.
def staged_logs() -> list[Path]:
    out = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
                         cwd=REPO, capture_output=True, text=True).stdout.split()
    keep = []
    for rel in out:
        if not rel.endswith(".md"):
            continue
        # `memory/ana_logs/` and `memory/model_logs/` are RETIRED frozen streams and are NOT
        # watched: no new log is written to either, and the only write either still sees is a
        # supersede banner, which adds no claim to verify. The live model-dev stream
        # `use_cases/<Model>_<Case>/memory/model_evolution/` is deliberately not added either -- none of
        # its records carries a "Skills and memory invoked" section, so it would be a no-op.
        # See memory/dev_logs_adapterkit/20260924d_Check_Skill_Claims_Stops_Watching_Two_Retired_Streams.md
        if "/memory/logs/" in rel or "memory/dev_logs" in rel:
            keep.append(REPO / rel)
    return keep + staged_new_reports()


def staged_added_text(rel: str) -> str:
    """The lines this commit ADDS to `rel`, as one blob.

    An EDIT to an existing log is made in a LATER session than the one that wrote it -- a supersede
    banner, a corrected number, a dated inline correction. Its "Skills and memory invoked" section
    records what the ORIGINAL session did, and this checker can only see the CURRENT session's
    transcript, so validating the whole section against it reports every pre-existing claim as
    never invoked. Measured 2026-09-22: a commit adding correction banners to five logs was
    refused because one of them, written days earlier, had legitimately claimed `plotting`.

    So an edit is judged on what it ADDS, which is the only part its author is answerable for.
    """
    out = subprocess.run(["git", "diff", "--cached", "-U0", "--", rel],
                         cwd=REPO, capture_output=True, text=True).stdout
    return "\n".join(ln[1:] for ln in out.splitlines()
                      if ln.startswith("+") and not ln.startswith("+++"))


def staged_added_paths() -> set:
    """Relpaths being ADDED in this commit. The compaction-staleness tier applies only to these:
    an EDIT to an existing log happens in a later session, after further compactions, and holding
    it to the same bar would make a supersede banner or a corrected number impossible to commit."""
    out = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=A"],
                         cwd=REPO, capture_output=True, text=True).stdout.split()
    return set(out)


def staged_new_reports() -> list[Path]:
    """Reports being ADDED, never reports being MODIFIED.

    A report's 'Skills and memory invoked' line describes the session that WROTE it. Verifying it
    against the CURRENT session's transcript is only meaningful on the commit that creates the
    file: a later edit -- a corrected number, a new figure, a renumbered section -- happens in a
    different session that legitimately invoked different skills, and checking those edits would
    fail every correct report and train people to strip true claims to get a commit through, which
    is the exact inversion this check exists to prevent. So: --diff-filter=A only.
    """
    out = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=A"],
                         cwd=REPO, capture_output=True, text=True).stdout.split()
    return [REPO / rel for rel in out if rel.endswith(".md") and "/reports/" in rel]


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__.strip().split("\n\n")[0])
        return 0
    files = staged_logs() if argv[0] == "--staged" else [Path(a) for a in argv]
    files = [f for f in files if f.is_file()]
    if not files:
        print("check_skill_claims: no log files to check")
        return 0

    universe = known_skills()
    # Each log is judged against the transcript of the session that WROTE it, not one transcript
    # for the whole commit -- concurrent sessions in this clone make those different, and a
    # commit can carry logs from one session that another session has been reading.
    # A basename with no date stem (`final_configuration.md`, `R2_round_report.md`) is shared
    # by every case that writes one, so it is qualified with its folder, whose name is dated.
    lname = {f: f.name if re.match(r"\d{8}", f.name) else f"{f.parent.name}/{f.name}"
             for f in files}
    by_log, ntr = invoked_skills_by_log(list(dict.fromkeys(lname.values())))
    # explicit-path mode: the caller asked, so apply the staleness tier to everything.
    added = staged_added_paths() if argv[0] == "--staged" else None

    STEM_DATE = re.compile(r"(\d{8})")

    if ntr == 0:
        print("  [warn] check_skill_claims: NO transcript found — cannot verify skill claims.")
        print("         This is not a pass. Skill claims in these logs are unverified:")
        for f in files:
            c = claimed_skills(f.read_text(errors="replace"), universe)
            if c:
                print(f"           {f.name}: claims {sorted(c)}")
        return 1

    errors, checked, exempt, used = [], 0, 0, {}
    for f in files:
        m = STEM_DATE.match(f.name)
        if m and m.group(1) < CLAIMS_RULE_EFFECTIVE:
            exempt += 1
            continue
        text = f.read_text(errors="replace")
        c = claimed_skills(text, universe)
        if not c:
            continue
        checked += 1
        invoked, inv_pos, boundary, transcript, how = by_log[lname[f]]
        used[transcript.name] = how
        missing, stale, ok, staleskill = [], [], [], []
        try:
            rel = str(f.relative_to(REPO))
        except ValueError:
            rel = f.name
        # staleness applies to a log being ADDED (or to an explicit-path check), never to an edit
        apply_stale = (added is None) or (rel in added)
        # ... and so does the claim check itself: an edit is answerable only for the claims IT
        # adds, because the rest were written by a session this checker cannot see.
        if added is not None and rel not in added:
            c = claimed_skills(staged_added_text(rel), universe)
            if not c:
                checked -= 1
                continue
        for s in sorted(c):
            if s not in invoked:
                missing.append(s)
            elif apply_stale and boundary >= 0 and inv_pos.get(s, -1) < boundary:
                staleskill.append(s)
            else:
                ok.append(s)
        # Memory names: existence only. Unresolvable citations are a separate, checkable error.
        mem_universe = known_memories()
        if mem_universe:
            ghosts = sorted(m for m in claimed_memories(text) if m not in mem_universe)
            if ghosts:
                stale.extend(f"MEMORY does not exist: {g}" for g in ghosts)
        if missing or stale or staleskill:
            errors.append((f.name, missing, stale, ok, staleskill, transcript, how, invoked))

    if errors:
        print(f"\n✘ check_skill_claims: {len(errors)} log(s) claim a skill not invoked for that log")
        for name, missing, stale, ok, staleskill, transcript, how, invoked in errors:
            print(f"  - {name}")
            print(f"      judged against transcript {transcript.name}, chosen by {how} "
                  f"({len(invoked)} distinct skill(s) invoked there)")
            if missing:
                print(f"      claimed but NEVER invoked : {', '.join(missing)}")
            if staleskill:
                print(f"      STALE, last invoked BEFORE that session's newest compaction:")
                print(f"        {', '.join(staleskill)}")
                print(f"        A compaction discards a skill's TEXT while leaving its invocation")
                print(f"        in the transcript, so the claim outlived the instructions it names.")
                print(f"        Re-invoke the skill (it may also have CHANGED), or drop the claim.")
            if stale:
                for s in stale:
                    print(f"      {s}")
            if ok:
                print(f"      genuinely invoked         : {', '.join(ok)}")
        print("\n  Either invoke the skill and redo the step it governs, or remove it from the")
        print("  claim. 'Skills and memory invoked' exists to expose work done without checking")
        print("  the source of truth — a false entry turns a missing check into a passed one.")
        return 2

    if exempt:
        print(f"  [note] {exempt} log(s) predate the rule ({CLAIMS_RULE_EFFECTIVE}) and are exempt: "
              f"they were written in earlier sessions, which the current transcript cannot speak to.")
    print(f"✔ check_skill_claims: {checked} log(s) with skill claims, all verified against "
          f"{ntr} transcript(s)")
    for name, how in used.items():
        print(f"  [note] transcript {name} (chosen by {how})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
