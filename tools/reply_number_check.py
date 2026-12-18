#!/usr/bin/env python3
"""Find the numbers and clock times in a turn's final reply that nothing the turn read contains.

visibility: public

A status reply can state a pace, an end time or a count that no reading in the turn holds: carried from
an older turn, worked out in the head, or generalised from a partial report. This tool splits a session
transcript into turns and, for each turn's final reply, lists every number and clock time that appears
in none of the turn's sources: the message that opened the turn (the user's words or a task
notification), every tool result and hook output, and every tool call's input. A number the reply
rounds from a source number counts as held (10 from 10.45; 12.5 from 12.47), and so does a clock time
within five minutes of one the turn read (04:00 from 03:58). Each item it cannot place is one of two
kinds: NEW, held by nothing the turn or the ten turns before it read (a projection worked out in the
head, a figure invented), or RESTATED, held only by an earlier turn (a reading carried forward; for a
whole number of 100 or more, any earlier turn in the window read, so a stable fact such as a phase's
length or a target year). The hook shows the new ones; both go to a ledger under the
repository's tmp/ for the self-reviews.

Never flagged, by design: anything inside inline code or a fenced code block; a digit run joined to a
letter, `/`, `_`, `.` or `-` (paths, stems, hashes, versions such as v2.708, job and case names); a full
date (YYYY-MM-DD); an integer below 10 with no decimal part; a number or time the turn's sources hold.
So a pure substring test cannot catch a misread (a source "0:25" read as "25 minutes") or a statement
with no number in it ("the slowest chain"); those stay with the self-reviews.

Reading the transcript is done in ONE function, `iter_turns()`, for Claude Code's session JSONL (each
user record of a turn carries the turn's `promptId`); another agent's session record would be added
there. With no transcript, or a turn whose opening message lies beyond the window read, nothing is
judged.

Used by `.claude/hooks/check-reply-numbers.py` at each turn's end (mode from `A2MC_REPLY_NUMBER_CHECK`:
`remind`, the default, `block` or `off`), and from the command line to measure the check on a recorded
session.

Run by the Stop hook .claude/hooks/check-reply-numbers.py at the end of every turn; the command line
below replays it over a recorded session, which is how a self-review reads a session's replies (the
self-evals skill, check 5).

Usage:
    python3 tools/reply_number_check.py --transcript <session.jsonl>            # the newest turn
    python3 tools/reply_number_check.py --transcript <session.jsonl> --replay   # every turn, with a summary

Python 3.6 compatible: the harness runs hooks with the system python3.

Author: Jing Tao with Claude on Perlmutter
"""
import argparse
import json
import os
import re
import sys

TAIL_BYTES = 16 * 1024 * 1024   # how much of the transcript's end the hook reads
SHOW = 8                        # flagged items named in one message
TIME_SLACK_MIN = 5              # a clock time within this many minutes of a source time is held (a rounded reading)
BACKGROUND_TURNS = 10           # the earlier turns whose reading makes an item RESTATED rather than NEW
STABLE_MIN = 100                # a whole number this large any earlier turn read is RESTATED (a phase length, a year)

_FENCE = re.compile(r"```.*?```", re.S)
_INLINE = re.compile(r"`[^`\n]*`")
_URL = re.compile(r"https?://\S+")
_DATE = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")
_TIME = re.compile(r"(?<![\d:])([01]?\d|2[0-3]):([0-5]\d)(?::[0-5]\d)?(?![\d:])")
_NUMBER = re.compile(r"(?<![\w./\-])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(?![\w/])")
_SRC_TIME = re.compile(r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)")
_SRC_NUMBER = re.compile(r"\d+(?:\.\d+)?")
_DIGITS = re.compile(r"\d+")
_THOUSANDS = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")


def _text_of(content):
    """The text of a message's content, a string or a list of blocks (text, tool_result, tool_use input)."""
    if isinstance(content, str):
        return content
    out = []
    if isinstance(content, list):
        for b in content:
            if not isinstance(b, dict):
                continue
            kind = b.get("type")
            if kind == "text":
                out.append(b.get("text") or "")
            elif kind == "tool_result":
                out.append(_text_of(b.get("content")))
            elif kind == "tool_use":
                out.append(json.dumps(b.get("input"), default=str))
    return "\n".join(out)


def _records(path, tail_bytes):
    """Transcript records of the three kinds a turn is made of, in file order, from the file's end."""
    size = os.path.getsize(path)
    with open(path, "rb") as fh:
        if tail_bytes and size > tail_bytes:
            fh.seek(size - tail_bytes)
            fh.readline()   # drop the partial first line
        for raw in fh:
            line = raw.decode("utf-8", "replace")
            if not ('"type":"user"' in line or '"type":"assistant"' in line or '"type":"attachment"' in line
                    or '"type": "user"' in line or '"type": "assistant"' in line):
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if rec.get("isSidechain"):
                continue
            yield rec


def iter_turns(transcript_path, tail_bytes=None):
    """Each turn of a Claude Code session transcript, oldest first, as a dict: prompt_id, reply, sources, opened_at.

    A turn opens with a user record carrying a new `promptId` (the user's message or a task notification);
    its tool results and meta records carry the same id. The reply is the turn's trailing assistant text,
    after its last tool result. The sources are the opening message, every tool result, attachment (hook
    output, a peer's message) and tool call input in the turn. A turn whose opening record lies before the
    window read is skipped. Returns nothing for a missing transcript."""
    if not transcript_path or not os.path.isfile(transcript_path):
        return
    turn = None
    for rec in _records(transcript_path, tail_bytes):
        kind = rec.get("type")
        msg = rec.get("message") or {}
        if kind == "user":
            pid = rec.get("promptId")
            if pid and (turn is None or pid != turn["prompt_id"]):
                if turn is not None and turn["opened"]:
                    yield _finish(turn)
                content = msg.get("content")
                opener = isinstance(content, str) or (isinstance(content, list) and not any(
                    isinstance(b, dict) and b.get("type") == "tool_result" for b in content))
                turn = {"prompt_id": pid, "sources": [], "reply": [], "opened": opener,
                        "opened_at": rec.get("timestamp", "")}
            if turn is None:
                continue
            turn["sources"].append(_text_of(msg.get("content")))
            turn["reply"] = []   # a tool result ends any assistant text before it
        elif kind == "attachment":
            if turn is not None:
                turn["sources"].append(json.dumps(rec.get("attachment"), default=str))
        elif kind == "assistant" and turn is not None:
            for b in msg.get("content") or []:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "text":
                    turn["reply"].append(b.get("text") or "")
                elif b.get("type") == "tool_use":
                    turn["sources"].append(json.dumps(b.get("input"), default=str))
                    turn["reply"] = []
    if turn is not None and turn["opened"]:
        yield _finish(turn)


def _finish(turn):
    return {"prompt_id": turn["prompt_id"], "reply": "\n".join(turn["reply"]),
            "sources": "\n".join(turn["sources"]), "opened_at": turn["opened_at"]}


def with_background(turns, k=BACKGROUND_TURNS):
    """Each turn with `background`, the sources of the k turns before it, and `seen_ints`, every whole
    number any earlier turn in the window read (a design constant a reply may restate, such as a phase's
    length). The set is shared: read it before taking the next turn."""
    prev, seen = [], set()
    for t in turns:
        t["background"] = "\n".join(prev[-k:])
        t["seen_ints"] = seen
        yield t
        prev.append(t["sources"])
        if len(prev) > k:
            prev.pop(0)
        seen.update(v for v in (int(x) for x in _DIGITS.findall(_THOUSANDS.sub("", t["sources"]))) if v >= STABLE_MIN)


def last_turn(transcript_path, tail_bytes=TAIL_BYTES):
    """The newest complete turn read from the transcript's end, with its background, or None."""
    got = None
    for t in with_background(iter_turns(transcript_path, tail_bytes)):
        got = t
    return got


def _strip(reply):
    for pat in (_FENCE, _INLINE, _URL, _DATE):
        reply = pat.sub(" ", reply)
    return reply


def _source_index(sources):
    flat = _THOUSANDS.sub("", sources)
    nums = set()
    for tok in _SRC_NUMBER.findall(flat) + _DIGITS.findall(flat):   # every digit run too: h0.0285 holds 285
        try:
            nums.add(float(tok))
        except ValueError:
            pass
    times = set(int(h) * 60 + int(m) for h, m in _SRC_TIME.findall(sources))
    return nums, times


def _time_held(minute, times):
    return any(abs(minute - t) <= TIME_SLACK_MIN or abs(minute - t) >= 1440 - TIME_SLACK_MIN for t in times)


def _number_held(value, places, nums):
    return any(round(s, places) == round(value, places) for s in nums)


def unsupported(reply, sources, background="", seen_ints=None):
    """The reply's numbers and clock times that the turn's sources do not hold, as (token, context, kind).

    `sources` is what the turn read, `background` what the turns before it read; kind is "new" when the
    background does not hold the item either, "restated" when it does. A whole number in `seen_ints`,
    of 100 or more that any earlier turn read is restated too: across a long window nearly every two-digit
    number appears somewhere, so a small one must come from the turn or the ten before it."""
    if not reply.strip():
        return []
    text = _strip(reply)
    nums, times = _source_index(sources)
    old_nums, old_times = _source_index(background) if background else (set(), set())
    found, seen = [], set()
    for m in _TIME.finditer(text):
        minute = int(m.group(1)) * 60 + int(m.group(2))
        if _time_held(minute, times):
            continue
        tok = m.group(0)
        if tok not in seen:
            seen.add(tok)
            found.append((tok, _context(text, m.start(), m.end()),
                          "restated" if _time_held(minute, old_times) else "new"))
    text = _TIME.sub(" ", text)
    for m in _NUMBER.finditer(text):
        whole, frac = m.group(1).replace(",", ""), m.group(2) or ""
        value = float(whole + frac)
        if not frac and value < 10:
            continue
        places = len(frac) - 1 if frac else 0
        if _number_held(value, places, nums):
            continue
        tok = m.group(0)
        if tok not in seen:
            seen.add(tok)
            old = _number_held(value, places, old_nums) or (
                not frac and value >= STABLE_MIN and seen_ints is not None and int(value) in seen_ints)
            found.append((tok, _context(text, m.start(), m.end()), "restated" if old else "new"))
    return found


def new_items(found):
    return [f for f in found if f[2] == "new"]


def _context(text, a, b, width=40):
    s = " ".join(text[max(0, a - width):min(len(text), b + width)].split())
    return s


def message(found):
    names = "; ".join("'%s' (...%s...)" % (f[0], f[1]) for f in found[:SHOW])
    more = "" if len(found) <= SHOW else " and %d more" % (len(found) - SHOW)
    return ("Reply-number check: %d number(s) or time(s) in this turn's final reply appear in nothing this turn "
            "or the %d before it read (opening messages, tool outputs, hook outputs, tool inputs): %s%s. Each "
            "should come from a reading: verify it, correct it, or say where it comes from."
            % (len(found), BACKGROUND_TURNS, names, more))


def _ledger(root, session, found, prompt_id):
    d = os.path.join(root, "tmp", ".harness_governs")
    try:
        if not os.path.isdir(d):
            os.makedirs(d)
        with open(os.path.join(d, "reply_numbers_%s.jsonl" % (session or "unknown")), "a") as fh:
            fh.write(json.dumps({"prompt_id": prompt_id,
                                 "new": [f[0] for f in found if f[2] == "new"],
                                 "restated": [f[0] for f in found if f[2] == "restated"]}) + "\n")
    except OSError:
        pass


def hook_main():
    """What the Stop hook runs: judge the turn's final reply and print the harness's JSON. Never raises."""
    try:
        mode = (os.environ.get("A2MC_REPLY_NUMBER_CHECK") or "remind").strip().lower()
        if mode == "off":
            return
        payload = json.load(sys.stdin)
        if payload.get("stop_hook_active"):
            return
        turn = last_turn(payload.get("transcript_path"))
        if not turn:
            return
        reply = payload.get("last_assistant_message") or turn["reply"]
        found = unsupported(reply, turn["sources"], turn["background"], turn["seen_ints"])
        if not found:
            return
        root = os.environ.get("CLAUDE_PROJECT_DIR") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        _ledger(root, payload.get("session_id"), found, turn["prompt_id"])
        shown = new_items(found)
        if not shown:
            return
        if mode == "block":
            print(json.dumps({"decision": "block", "reason": message(shown)}))
        else:
            print(json.dumps({"systemMessage": message(shown)}))
    except Exception:
        pass


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--transcript", required=True, help="a Claude Code session transcript (.jsonl)")
    ap.add_argument("--replay", action="store_true", help="judge every turn, not only the newest")
    a = ap.parse_args(argv)
    if not a.replay:
        turn = last_turn(a.transcript)
        if not turn:
            print("no complete turn read")
            return 0
        found = unsupported(turn["reply"], turn["sources"], turn["background"], turn["seen_ints"])
        shown = new_items(found)
        print(message(shown) if shown else "nothing new unsupported in the newest reply")
        rest = [f[0] for f in found if f[2] == "restated"]
        if rest:
            print("restated from earlier turns: %s" % ", ".join(rest))
        return 0
    turns = shown = restated = 0
    for t in with_background(iter_turns(a.transcript)):
        if not t["reply"].strip():
            continue
        turns += 1
        found = unsupported(t["reply"], t["sources"], t["background"], t["seen_ints"])
        new = new_items(found)
        if new:
            shown += 1
            print("%s  %s" % (t["opened_at"][:19], "; ".join("'%s' (...%s...)" % f[:2] for f in new[:SHOW])))
        elif found:
            restated += 1
    print("%d turn(s) with a final reply: %d with a new item (shown), %d with restated items only (ledger)"
          % (turns, shown, restated))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
