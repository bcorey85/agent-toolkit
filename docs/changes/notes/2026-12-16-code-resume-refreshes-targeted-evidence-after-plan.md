---
type: "Change"
change_type: "changed"
title: "Code resume refreshes targeted evidence after plan edits and hands mechanical sweeps to main session"
description: "/code resume refreshes phase evidence via full_check.py --targeted after plan edits, detects repo-wide mechanical sweeps up front for the main session, and uses plain mv in coder briefs."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-16T22:54:01-06:00"}
seq: 4
origin: "work-count"
kind: "procedure-rule"
components: ["skill/code"]
evidence: ["procedure run"]
watches: []
proof: ["work 2026-12-16: plan edit after targeted check invalidated phase evidence and record-phase refused until full_check.py --targeted ran; repo-wide mechanical renames stopped on coder write/git-mv gates."]
queue: "777"
---

## Change

Updated `claude/.claude/skills/code/SKILL.md`:
- Under **Resume**: when a plan edit after the targeted check (including a recorded Plan Deviation) invalidates phase evidence, refresh it by running `python3 ~/.claude/scripts/review/full_check.py '<repo>' --log '<run folder>/check.log' --targeted --base <base> --plan '<plan>' --phase <N>` (never rerun tests directly) before calling `loop_credit.py record-phase` or `plan_edit.py tick`.
- Under step 3 (**Dispatch the coder**): if the phase requires a repo-wide mechanical sweep (bulk rename/replace across many files where a script or `sed` is needed — coder gates block scripted writes and `git mv`), STOP up front and hand the mechanical sweep half back to the main session, keeping only read-by-hand edits for `/code` once the sweep lands. Never tell a coder to run `git mv`; use plain `mv` in dispatch briefs.

## Evidence

Procedure rule naming the exact `full_check.py --targeted` command required to write fresh targeted evidence after a plan edit and the exact up-front handback / plain `mv` dispatch rule for mechanical sweeps.

## Result

`/code resume` refreshes targeted evidence cleanly after plan edits (catching lint failures too), and repo-wide mechanical sweeps are handed back to the main session up front instead of stalling on coder gates.

## Watch

-

## Back-out

Revert the **Resume** and step 3 edits in `claude/.claude/skills/code/SKILL.md`.
