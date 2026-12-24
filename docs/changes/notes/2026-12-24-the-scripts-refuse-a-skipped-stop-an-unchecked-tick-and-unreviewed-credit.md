---
type: "Change"
change_type: "changed"
title: "The scripts refuse a skipped human stop, a tick with no phase check, and credit or cleanup without review and met criteria"
description: "phase_start.py waits for the user's reply before the next phase, plan_edit.py ticks only on a passing phase check, loop_credit.py needs the reviewed tree, and cleanup refuses while a criterion has a gap."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T08:20:00-06:00"}
seq: 4
origin: "session"
kind: "defect"
components: ["skill/code", "skill/close-branch", "agent/plan-verifier"]
evidence: ["review by three sessions", "dry run"]
watches: []
queue: "6"
---

## Change

- `phase_start.py` refuses to leave a phase until the user has typed something after its last stop. A lane worktree goes through; with no transcript it prints a note and goes on.
- `plan_edit.py tick` needs a passing phase check on the current tree. "No change" and review credit no longer count.
- `loop_credit.py` for a whole branch needs `--reviewed-tree` and a named reviewer, and refuses a loop that ended on its round budget or on skipped fixes.
- `close_state.py prepare-cleanup` and branch credit refuse while the last criteria report has a gap.
- Texts that named a step /code or /close-branch no longer has now name the present one.

## Evidence

The builder now also runs the close, so no second session would notice a skipped stop or unreviewed fixes. Outside reviewers found each path by reading the scripts, and a dry run on a small repo met the stale messages.

## Result

Not measured yet.
