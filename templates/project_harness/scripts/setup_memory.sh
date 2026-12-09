#!/bin/bash
# visibility: public
#
# Wire this clone's Claude memory bucket to the project's own, committed one.
#
#     bash scripts/setup_memory.sh           # DRY RUN - show what it would do
#     bash scripts/setup_memory.sh --wire    # do it
#     bash scripts/setup_memory.sh --unwire  # put your own bucket back
#
# WHAT IT DOES. Claude Code reads memory from `~/.claude/projects/<cwd-key>/memory/`, a path derived
# from the working directory, so it differs per person and per machine and cannot be committed. This
# symlinks that path to `<Project>/.claude_memory/`, which IS committed, so a memory written by anyone
# reaches everyone else through git.
#
# READ `.claude_memory/CLAUDE.md` BEFORE WIRING. Once wired, everything your agent saves while working
# in this repository lands in a committed, visible folder, including observations about how you work.
# That is the point of the mechanism and also its cost. Whether wiring is required here is this
# project's decision; record it in the project's CLAUDE.md.
#
# ONE OWNER PER CLONE. The harness reads one bucket per clone root, so this refuses while the clone
# root carries a `.claude_memory/` of its own: that one belongs to the framework, and wiring the
# harness away from it would be a contest with no rule for who wins (create-project-agent, A4).
#
# Idempotent. An existing bucket is moved aside to `<bucket>.pre-symlink-bak`, never deleted.
# Adopted from A2MC's `templates/project_harness/`; `create-project-agent` Step 9b.

set -euo pipefail

PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CLONE="$(cd "$PROJ/.." && pwd)"
SHARED="$PROJ/.claude_memory"

# The cwd-key is the clone's ABSOLUTE PHYSICAL path with '/' replaced by '-'. Use `pwd -P`: a home
# directory can have two spellings for one inode, and the harness uses the physical one. A key derived
# from $HOME can look right and point at a bucket the harness never reads.
CWD_KEY="$(cd "$CLONE" && pwd -P | sed 's|/|-|g')"
BUCKET="$HOME/.claude/projects/${CWD_KEY}/memory"

MODE="dry"
case "${1:-}" in
    --wire)   MODE="wire" ;;
    --unwire) MODE="unwire" ;;
    "")       MODE="dry" ;;
    *) echo "usage: $(basename "$0") [--wire|--unwire]" >&2; exit 1 ;;
esac

echo "clone      : $CLONE"
echo "cwd-key    : $CWD_KEY"
echo "harness    : $BUCKET"
echo "project    : $SHARED"
echo ""

if [[ ! -d "$SHARED" ]]; then
    echo "ERROR: $SHARED does not exist. Are you in the right clone?" >&2
    exit 1
fi
if [[ -d "$CLONE/.claude_memory" && "$MODE" != "unwire" ]]; then
    echo "ERROR: $CLONE/.claude_memory exists. The clone root already has a memory bucket, and the" >&2
    echo "  harness reads only one per clone. Decide which one owns this clone before wiring." >&2
    exit 1
fi

if [[ -L "$BUCKET" ]]; then
    CUR="$(readlink "$BUCKET")"
    if [[ "$CUR" == "$SHARED" ]]; then STATE="already wired to the project bucket"
    else STATE="symlinked ELSEWHERE -> $CUR"; fi
elif [[ -d "$BUCKET" ]]; then
    STATE="a real directory (your own bucket, $(ls -1 "$BUCKET" 2>/dev/null | wc -l | tr -d ' ') entries)"
elif [[ -e "$BUCKET" ]]; then
    STATE="exists and is not a directory"
else
    STATE="does not exist yet"
fi
echo "state      : $STATE"
echo ""

if [[ "$MODE" == "dry" ]]; then
    echo "DRY RUN. Nothing changed. Re-run with --wire to link, --unwire to undo."
    echo "Before wiring, read $SHARED/CLAUDE.md: wiring commits everything your agent saves here."
    exit 0
fi

if [[ "$MODE" == "unwire" ]]; then
    if [[ ! -L "$BUCKET" ]]; then
        echo "not a symlink; nothing to unwire."
        exit 0
    fi
    rm "$BUCKET"
    if [[ -d "${BUCKET}.pre-symlink-bak" ]]; then
        mv "${BUCKET}.pre-symlink-bak" "$BUCKET"
        echo "restored your original bucket from ${BUCKET}.pre-symlink-bak"
    else
        mkdir -p "$BUCKET"
        echo "no backup found; created an empty bucket at $BUCKET"
    fi
    exit 0
fi

# --wire
if [[ -L "$BUCKET" && "$(readlink "$BUCKET")" == "$SHARED" ]]; then
    echo "already wired. Nothing to do."
    exit 0
fi
mkdir -p "$(dirname "$BUCKET")"
if [[ -e "$BUCKET" && ! -L "$BUCKET" ]]; then
    # NEVER delete it: it is the only copy of whatever this person's agent has learned.
    BAK="${BUCKET}.pre-symlink-bak"
    [[ -e "$BAK" ]] && BAK="${BUCKET}.pre-symlink-bak.$(date +%Y%m%d%H%M%S)"
    mv "$BUCKET" "$BAK"
    echo "moved your existing bucket aside -> $BAK"
    echo "  (nothing was deleted; copy anything worth sharing into the project bucket by hand)"
elif [[ -L "$BUCKET" ]]; then
    rm "$BUCKET"
fi
ln -s "$SHARED" "$BUCKET"
echo "wired: $BUCKET -> $SHARED"
echo ""
echo "Next:"
echo "  1. python3 $PROJ/scripts/check_memory.py     # validate the bucket"
echo "  2. read $SHARED/CLAUDE.md                     # what belongs here, and what does not"
echo "  3. git pull before a session, git push after: memory is in git now."
