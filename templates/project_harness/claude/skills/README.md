# __PROJECT__ skills

Project-authored skills live **here**, in `__PROJECT__/.claude/skills/`, not in the repository root's `.claude/skills/`.

## Why here and not there

The root `.claude/skills/` is the A2MC framework's catalog, and it is replaced on every framework sync, so a project skill put there is deleted by the next one. Among the framework's skills it would also be invisible to the eye and read as a framework capability.

Claude Code discovers a subdirectory's `.claude/skills/` as **directory-scoped** skills, listed with a path prefix (`__PROJECT__:<name>`), with no registration. A project skill needs only `name` and `description` frontmatter, and must never be added to the framework's four skill registries.

## Writing one

```
__PROJECT__/.claude/skills/<name>/SKILL.md
```

`<name>` in kebab-case. The `description` decides whether the skill fires, so write it as *when to use this*, naming the phrases someone would actually type.

## What ships here from the template

| skill | when it fires |
|---|---|
| `onboard` | a first session in a clone, "set me up", "/onboard", "what should I work on", and whenever no board appeared at session start |
| `log` | "write a log", "/log", "log this session", "record what we did", or when a task is claimed or closed |
| `housekeeping` | the periodic sweep that brings every durable record back into agreement with reality |

## What earns a skill

A procedure done twice and to be done again, where getting a step wrong is expensive or silent. A one-off does not earn a skill: write it as a log instead.

## What does not belong here

- **An edit to a framework skill.** A change the framework should carry is made upstream, or it does not reach the framework.
- **Project facts rather than procedures.** Those are memories, in `__PROJECT__/.claude_memory/`.
