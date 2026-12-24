---
type: "Change"
change_type: "changed"
title: "Eng-spec commits the finished plan before the handoff prompt"
description: "/eng-spec commits the finished plan's folder before it prints the handoff prompt."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-23T22:42:03-06:00"}
seq: 18
origin: "user"
kind: "procedure-rule"
components: ["skill/eng-spec"]
evidence: ["user-rule"]
asked: "2026-12-23T22:47:06-06:00: the user ruled that the plan commit lands once review and tests pass, despite the HOLD of finding 2026-12-23-one-planning-session-matches-the-agents-on-gaps-at on skill/eng-spec, which is unrelated, knowing that it was not tried in a full /eng-spec session (relayed by the orchestrating session)"
watches: []
proof: ["2026-12-23 scratch-repo script run of the step 18 commands: on a branch the commit held only the plan file and an unrelated staged file stayed staged; on master the step's trunk rule applies and nothing was run; an ignored folder and an unchanged folder each gave empty git status output, where the skipped commit would have exited 1; a refusing pre-commit hook exited 1 with its message and left no commit"]
queue: "1047"
---

## Change

Once the final plan check passes, `claude/.claude/skills/eng-spec/phases/7-handoff.md` commits the task folder alone, by pathspec, then prints the handoff prompt. It commits nothing on the trunk or where `git status --porcelain` on the folder prints nothing, says why, and still gives the prompt. A failed add or commit stops with no prompt.

## Evidence

user-rule

## Result

The plan is committed on the ticket's branch before the conversation is cleared.

The proof is a script that runs the step's commands in throwaway repos. No live /eng-spec run was made, so whether an agent follows the step is not shown.

## Watch

-

## Back-out

Revert the commit.
