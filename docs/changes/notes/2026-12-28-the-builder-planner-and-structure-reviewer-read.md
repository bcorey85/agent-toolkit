---
type: "Change"
change_type: "changed"
title: "The builder, planner and structure reviewer read the stack rules themselves"
description: "The builder reads each stack rule file that fits its files before the first edit, and the planner and structure reviewer read the frontend one: Claude Code does not load them for many shell reads and writes."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-28T10:26:37-06:00"}
seq: 23
origin: "user"
kind: "procedure-rule"
components: ["agent/coder", "agent/architect", "agent/smell-reviewer"]
evidence: ["transcript read", "procedure run"]
watches: []
proof: ["Live build of 2026-12-28 on a part of the mealie frontend, ~/dev/evals/1091-smoke: its transcript shows the reads of the rules folder before the first edit"]
queue: "1091"
---

## Change

- `agents/coder.md` has a new line, **Stack rules**: before the first edit, Read each file in `~/.claude/rules/` whose `paths` fit a file you will change or create. `/code` reads `agents/coder.md` too, so the line binds the main session.
- `agents/architect.md` has the planner Read `rules/frontend-style.md` before it names the frontend files.
- `skills/_shared/reviewer/packs/smell.md` has the structure reviewer Read the same file when the scope holds UI files.

## Evidence

Claude Code loads a rule file by its `paths` when a matching file goes through Read, Write or Edit, or through some plain `cat` calls. It loaded nothing for `cd frontend; cat …` or for a file written with `cat > file`.

In the mealie development build of v2.17.0, planner, builder and close did all their frontend work through such Bash calls. `frontend-style.md`, `vue.md` and `typescript.md` never loaded in any of its sessions. The builder then put loading, stale-answer and resend logic inside one component. In the Actual build the frontend rules loaded in the first two sessions, but in the third only after its first frontend edit.

## Result

One live build of the same kind of list on the mealie frontend, with the new text: the builder read the stack rules before its first edit and put loading, newest-answer and resend logic in a composable, with the component left to show it. It kept the flat component folder that mealie already uses. One run, no comparison run.

## Watch

Nothing.

## Back-out

Remove the line from `agents/coder.md` and the two Read steps.
