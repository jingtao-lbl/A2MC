# `templates/project_harness/`: a project's own harness, ready to adopt

A project agent (`create-project-agent`) gets its own harness inside its `<Project>/` folder, with the same parts the framework's has: **procedure** (its skills), **provenance** (its logs and log checker), **validators** (its checkers in `scripts/`), **refusal** (its chained pre-commit hook and its agent hooks), **progress** (its board) and **memory** (its own bucket). `--init` generates the board, the log checker, the setup checker, the session-start hook and the git hooks. These templates are the rest of the core: the parts every project needs, including a one-person project, which `--init` does not generate.

Adopt them with one command, from the project repository's root:

```bash
python3 tools/adopt_project_harness.py --dry-run     # show what it would do
python3 tools/adopt_project_harness.py               # do it
```

It copies each template that is not already there, never overwrites one that is, inserts the pre-commit blocks above the line that chains the framework's hook, registers the reminder hook in the root `.claude/settings.json`, and adds the ignore rules. Run it again at any time: a second run changes nothing. Then commit what it wrote, by explicit path; the commit-debt rule starts at that commit.

## What lands, and the proof that it works

| template | lands at | what it does | wiring it needs | the proof |
|---|---|---|---|---|
| `scripts/log_debt.py` | `scripts/log_debt.py` | counts your commits since your last log | the pre-commit block "log debt" | the 3rd commit without a log warns, the 5th is refused, staging a log clears it |
| `claude/hooks/remind-session-log.py` | `.claude/hooks/` | tells the agent, right after a commit, that the log is behind | PostToolUse, matcher Bash, in the root settings file | a `git commit` payload with debt at 3 prints the reminder; any other command prints nothing |
| `scripts/whoami.py` | `scripts/whoami.py` | resolves who is working: `$<PROJECT>_USER`, then `.me`, then git config against the roster, else exit 1 | `.me` gitignored | with no identity and no matching roster entry it exits 1 rather than guessing |
| `scripts/check_memory.py` | `scripts/check_memory.py` | validates the project's memory bucket | the pre-commit block "memory bucket" | a memory missing from the index, or with a personal host path, is refused |
| `scripts/setup_memory.sh` | `scripts/setup_memory.sh` | symlinks the harness memory path to the project's bucket | none; each person runs it once | `--wire` links, `--unwire` restores, and it refuses while the clone root has a bucket of its own |
| `claude_memory/CLAUDE.md.tmpl`, `MEMORY.md.tmpl` | `.claude_memory/` | the bucket's rules and its index | none | `check_memory.py` passes on the empty bucket |
| `claude/skills/{onboard,log,housekeeping}/SKILL.md.tmpl` | `.claude/skills/` | first contact, the project's log contract, the periodic sweep | none: directory-scoped, discovered as `<Project>:<name>` | a session lists them |
| `claude/skills/README.md` | `.claude/skills/` | what belongs in the project's skills folder | none | — |
| `REGISTRATIONS.md.tmpl` | `REGISTRATIONS.md` | the committed inventory of what the project registers outside its folder | none | `check_setup.py` fails when a hook is not named in it |
| `githooks/pre-commit.blocks` | inside `.githooks/pre-commit` | the two blocks above, plus "work without a log": a script, figure or artifact staged under an area folder needs a log in the same commit | inserted by the adopt tool | each block refuses its own deliberate violation |

`__PROJECT__` in a template is replaced by the project folder's name on adoption. A `.tmpl` suffix is removed, and the folders `claude/` and `claude_memory/` become `.claude/` and `.claude_memory/`. Templates stay undotted and suffixed here so this repository's own harness does not mistake them for its own skills, memory or instructions.

## What is NOT here, on purpose

The **coordination pack** is for a project with several people writing one board: a roster view, onboarding status per person, a milestone breakdown, and per-person next actions. A one-person project that inherits them gets ceremony with no conflict to prevent. Build them when the project needs them (`create-project-agent` Step 9b).

## The rules every project checker follows

- **Standard library only, Python 3.6 compatible**: a git hook runs it under whatever `python3` the machine has.
- **A hook never raises and exits 0 on every path it does not mean to block.** A hook that errors at session start is worse than one that is absent.
- **Derive, never hardcode**: the project folder's name comes from the script's own location, the commit-debt rule's start from the commit that added it, the allowed memory scopes from the board.
- **One implementation, two triggers**: the agent-side reminder imports the git hook's counter rather than counting again.
