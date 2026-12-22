---
type: "Change"
change_type: "changed"
title: "The review loop waits on the targeted check across calls"
description: "The review loop and /code resume run the targeted check through code_wait.py check, and treat exit 3 and exit 4 as no verdict."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-21T22:33:09-06:00"}
seq: 13
origin: "user"
kind: "procedure-rule"
components: ["skill/review-loop", "skill/code"]
evidence: ["live run"]
watches: []
proof: ["2026-12-21: a code-fork in a scratch repo ran `code_wait.py check` on a 270 s suite; the flagged call and one bare call exited 4, the next bare call exited 0 with `targeted check: passed`, `plan_edit.py tick` ticked the phase, and the suite had started once.", "2026-12-21: `code_wait.py check` with `--timeout 2` on a 4 s suite printed `targeted check: not run (timeout)` and exited 3; the same flagged call again exited 0, and a call with `--restart` after an edit ran the suite again and exited 0."]
queue: "915"
---

## Change

`claude/.claude/skills/_shared/review-loop.md` Step 5.4 and the resume step of `claude/.claude/skills/code/SKILL.md` run the targeted check with `code_wait.py check`. Exit 4 means repeat the bare call. Exit 3 means make the flagged call once more, then end the loop with `check_no_result`. After a repair the flagged call takes `--restart`.

## Evidence

live run

## Result

Both proof runs ended with the exit codes the text names.

## Watch

-

## Back-out

Revert both skill files.
