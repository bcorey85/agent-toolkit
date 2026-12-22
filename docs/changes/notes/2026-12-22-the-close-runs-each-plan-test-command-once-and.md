---
type: "Change"
change_type: "added"
title: "The close runs each plan test command once and keeps its result"
description: "The close runs each plan test command once on the final tree, compares a failure with the base, keeps finished results across a kill, and refuses credit and done until each has a result."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T08:12:04-06:00"}
seq: 1
origin: "user"
kind: "procedure-rule"
components: ["skill/close-branch", "shared/review-loop", "agent/plan-verifier", "script/criteria-dry-run", "script/plan-format"]
evidence: ["procedure run"]
watches: []
proof: ["2026-12-22: close_commands.py run on a clone of the r1-T12 Phase 3 tree, base f60cf03, logs /tmp/claude-1000/s/475371864971/scratchpad/c1.out and c2.out: the first run finished a 53-test command with 8 failures, put back the tracked dummy_ci_plugin.py that a test deleted, and was killed during the base run. The second run did not repeat that command, reran only the 8 failed tests on both sides, three image tests among them, settled them by name, ran the second command and exited 0."]
asked: "2026-12-22T07:47:51-06:00: the user asked for the whole of #939 to be fixed that morning, the lost test results at the close included"
unmeasured: "No run shows a model following the reworded close steps; the script they call was run."
queue: "939"
---

## Change

`review/close_commands.py run` runs every plan test command once after the full check. A failure is compared with the base; if it still differs, only the failed tests run again, on the branch and on the base, with the same gitignored folders. Files a command changes are put back, after a copy is kept. `loop_credit.py` in branch-exit scope and `close_state.py prepare-cleanup` refuse while a command has no accepted result. A command that cannot run or cannot be compared takes a person's recorded answer, which never reads as passed. plan-verifier cites these results. `plan_check.py check --final` refuses a whole-app test command in a feature phase.

Rule files: `claude/.claude/agents/plan-verifier.md`, `claude/.claude/skills/_shared/closing-phases.md`, `claude/.claude/skills/_shared/plan-format.md`, `claude/.claude/skills/_shared/review-loop.md`, `claude/.claude/skills/close-branch/SKILL.md`.

## Evidence

r1-T12 Phase 3 repeated a finished test run three times: a kill during the base run, image tests that failed only because a gitignored folder was missing, and a test that deleted a tracked file.

## Result

All three are handled on a copy of that tree.

## Watch

-

## Back-out

-
