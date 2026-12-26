---
type: "Change"
change_type: "changed"
title: "Temporary review notes at phase stops"
description: "A phase walk puts short numbered comments beside the change. The reader or builder removes them before staging. The final branch walk stays in hunk."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-26T13:29:40-06:00"}
seq: 4
origin: "user"
kind: "user-rule"
components: ["skill/code", "skill/close-branch", "skill/refactor"]
evidence: ["user rule", "home evidence"]
watches: []
asked: "2026-12-26: the user wants to try temporary numbered review comments during a phase while retaining hunk notes for the final walk, with safe removal for either person or agent commits"
unmeasured: "Local file and gate exercises only. No live session or rule meter ran; review comfort and formatter interaction are unmeasured."
---

## Change

After the checks the builder writes at most three comment lines per stop, recording the exact blocks in the worktree's run folder. Unsupported positions still use hunk notes. The stop uses corrected line numbers. The short terminal command `clear-review-notes` and the returning builder use the same removal. A changed block holds the operation instead of deleting by line number. Close keeps its own walk in hunk.

## Evidence

User rule. The command test checks that removing a wrapped note preserves both an adjacent comment and a reader edit. A separate local exercise covered repeated file positions, unsupported targets, a changed note and an index that still held a staged copy.

## Result

The existing command gate refused a commit with an active walk and a staged leftover in the local exercise. The branch sweep recognizes the numbered prefix only, not ordinary project notes. No repository hook or project configuration changes. A person can commit from a different terminal; on return the builder removes recorded comments in the working tree, not from history.

## Watch

Compare finding the right code at the phase stop with following hunk notes at close. Check missed anchors and changes made by editors while reading.

## Back-out

Clear outstanding walks before reverting the walk instructions, command, wrapper, gate and sweep changes. Keep the planning and deferred-case changes independent.
