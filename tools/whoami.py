#!/usr/bin/env python3
"""Who is this session working with? Resolve it, do not guess it.

A2MC stamps an author on every calibration log it writes. An agent that guesses writes the wrong
name into a header, and a wrong name looks exactly like a right one, so nothing downstream ever
catches it.

A2MC has a sharper version of that risk than a shared team repository does. A case folder is
DELIVERED -- emailed, unpacked under `use_cases/` -- and it arrives full of logs and reports
authored by whoever ran the previous round. So an agent inferring the local convention from
neighbouring files has a plausible wrong answer sitting right there in the same directory. That is
why the last resort here is an error rather than a default.

Resolution order, first hit wins:

  1. $A2MC_USER_NAME            - explicit, per shell. Overrides everything.
  2. <repo>/.me                 - one line, the name to stamp. Gitignored, per clone.
  3. `git config user.name`     - only if it is set to something that is not obviously a
                                  placeholder; reported as a GUESS, and writing `.me` is advised.
  4. nothing                    - EXIT 1 with instructions. It does NOT fall back to a default,
                                  because a default here is a wrong attribution nobody notices.

Why `.me` and not the machine config: `a2mc_config.sh` and `a2mc_noncime_config.sh` are TRACKED,
so a name written into one is committed and travels to everyone who takes that clone, which is
exactly how a stale author propagates. `.me` is per-clone and gitignored.

The MACHINE USERNAME (`A2MC_MACH_USER`) is a different thing: the user's login account on this
machine (on an HPC machine, their HPC username), not the person's name. The agent detects it ($USER,
else the login account of the process), confirms it with the user at setup (`a2mc-init` Step 0) and
records it per clone in the gitignored `.mach_user`, like `.me`. Resolution order, first hit wins:
`$A2MC_MACH_USER`, `.mach_user`, `$USER`, the login account. Never a person's name.

    python3 tools/whoami.py              # print the name
    python3 tools/whoami.py --verbose    # name, how it was resolved, and what to do about it
    python3 tools/whoami.py --set "Ada Lovelace"    # write .me (refuses to overwrite silently)
    python3 tools/whoami.py --mach-user [--verbose]  # print the machine username (A2MC_MACH_USER)
    python3 tools/whoami.py --set-mach-user ada123   # write .mach_user (refuses to overwrite silently)

Plain stdlib. No config needs to be sourced -- this must work in a clone that has nothing set up.
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ME = ROOT / ".me"
MACH_USER = ROOT / ".mach_user"

# `git config user.name` is a weak signal: it is often a handle, sometimes a hostname, and on a
# shared machine it can belong to whoever configured git first. These are the values seen often
# enough to be worth refusing outright rather than stamping onto someone's logs.
PLACEHOLDERS = {"", "your name", "unknown", "user", "root", "admin", "git", "none"}

HOWTO = """No author name is set, so A2MC cannot stamp the logs it writes.

Set it once for this clone:

    python3 tools/whoami.py --set "Your Name"

or, per shell:

    export A2MC_USER_NAME="Your Name"

This is deliberately not defaulted. The logs already in a delivered case folder carry the name of
whoever ran the previous round, so a guess here is a wrong attribution that reads as a right one."""


def _git_name():
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "config", "user.name"],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             universal_newlines=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""
    return "" if out.lower() in PLACEHOLDERS else out


def resolve():
    """Return (name, how, is_guess). name is None when nothing resolves."""
    env = os.environ.get("A2MC_USER_NAME", "").strip()
    if env:
        return env, "$A2MC_USER_NAME", False

    if ME.is_file():
        val = ME.read_text().strip().splitlines()
        val = val[0].strip() if val else ""
        if val:
            return val, str(ME.relative_to(ROOT)), False

    git = _git_name()
    if git:
        return git, "git config user.name", True

    return None, None, False


def _first_line(path):
    if not path.is_file():
        return ""
    lines = path.read_text().strip().splitlines()
    return lines[0].strip() if lines else ""


def resolve_mach_user():
    """Return (username, how). username is None when nothing resolves."""
    env = os.environ.get("A2MC_MACH_USER", "").strip()
    if env:
        return env, "$A2MC_MACH_USER"
    rec = _first_line(MACH_USER)
    if rec:
        return rec, str(MACH_USER.relative_to(ROOT))
    env = os.environ.get("USER", "").strip()
    if env:
        return env, "$USER"
    try:
        import pwd
        return pwd.getpwuid(os.getuid()).pw_name, "the login account of this process"
    except (ImportError, KeyError, OSError):
        return None, None


def _write_once(path, value, force, what):
    value = value.strip()
    if not value:
        sys.exit("refusing to write an empty %s to %s" % (what, path.name))
    cur = _first_line(path)
    if cur and cur != value and not force:
        sys.exit("%s already says %r. Re-run with --force to change it." % (path.name, cur))
    path.write_text(value + "\n")
    print("wrote %s: %s" % (path.relative_to(ROOT), value))


def set_me(name, force=False):
    name = name.strip()
    if not name:
        sys.exit("refusing to write an empty name to .me")
    if ME.is_file() and not force:
        cur = ME.read_text().strip()
        if cur and cur != name:
            sys.exit(".me already says %r. Re-run with --force to change it." % cur)
    ME.write_text(name + "\n")
    print("wrote %s: %s" % (ME.relative_to(ROOT), name))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--verbose", "-v", action="store_true")
    ap.add_argument("--set", metavar="NAME", help="write NAME to <repo>/.me")
    ap.add_argument("--mach-user", action="store_true", help="print the machine username (A2MC_MACH_USER)")
    ap.add_argument("--set-mach-user", metavar="USERNAME", help="write USERNAME to <repo>/.mach_user")
    ap.add_argument("--force", action="store_true", help="with --set or --set-mach-user, overwrite a different value")
    args = ap.parse_args()

    if args.set:
        set_me(args.set, args.force)
        return 0
    if args.set_mach_user:
        _write_once(MACH_USER, args.set_mach_user, args.force, "username")
        return 0
    if args.mach_user:
        user, how = resolve_mach_user()
        if user is None:
            print("No machine username resolves. Record it: python3 tools/whoami.py --set-mach-user <username>",
                  file=sys.stderr)
            return 1
        if not args.verbose:
            print(user)
            return 0
        print("machine user: %s" % user)
        print("resolved by:  %s" % how)
        if how not in ("$A2MC_MACH_USER", str(MACH_USER.relative_to(ROOT))):
            print("\nNot recorded at setup. Confirm it with the user, then:"
                  "  python3 tools/whoami.py --set-mach-user \"%s\"" % user)
        return 0

    name, how, guess = resolve()
    if name is None:
        print(HOWTO, file=sys.stderr)
        return 1

    if not args.verbose:
        print(name)
        return 0

    print("name:        %s" % name)
    print("resolved by: %s" % how)
    if guess:
        print("\nThis is a GUESS taken from git, which is often a handle rather than the name you")
        print("want on a log. Confirm it with:  python3 tools/whoami.py --set \"%s\"" % name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
