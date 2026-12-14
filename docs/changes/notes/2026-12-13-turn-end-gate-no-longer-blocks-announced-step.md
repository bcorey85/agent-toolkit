---
type: "Change"
change_type: "removed"
title: "Turn-end gate no longer blocks announced-step messages or staged claims"
description: "The turn-end gate no longer blocks announced-step messages (rule 2) or staged claims."
generated: {"by": "claude-code/claude-sonnet-5-5", "at": "2026-12-13T23:41:58-06:00"}
seq: 20
origin: "user"
kind: "fix"
components: ["script/turn-end-gate"]
evidence: ["Stop-block transcripts since 2026-12-07"]
watches: []
test: ""
queue: "632"
---

## Change

Delete turn-end rule 2 (`announced_step.py`) and the staged-claim check from `turn_end_gate.py`. Rule 1, `overload_retry`, `fork_review` and `fork_close_pass` are unchanged, and rule 1 keeps its ID. The helpers only the deleted checks used go too: `message_text.without_draft_blocks` and `script_text.closed_fence_indexes`.

## Evidence

Transcripts on this machine since 2026-12-07: rule 2 blocked 28 turns, 3 real (11%), 25 false at a cost of 25 extra turns and 21.6k output tokens. The staged-claim check blocked 2 turns, 0 real. The user ruled both cuts on 2026-12-13 and knowingly overrode the work-log evidence rule for them, because the work logs do not record Stop blocks.

## Result

Messages that announce a step, and claims about staged files, end the turn without a block.

## Watch

None: the work logs do not record Stop blocks.

## Back-out

Revert the deletion commit to restore both checks.
