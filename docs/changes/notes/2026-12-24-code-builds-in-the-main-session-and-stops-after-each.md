---
type: "Change"
change_type: "changed"
title: "/code builds in the main session, one phase at a time, and reads its own diff before each stop"
description: "The session that runs /code is the builder for every phase. No code-fork, no coder per phase, no hand-back gate; the repo's own checks, a read of the diff and the human stop remain."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T08:20:00-06:00"}
seq: 2
origin: "user"
kind: "user-rule"
breaking: true
components: ["skill/code", "skill/coder-core", "rule/orchestration"]
evidence: ["user rule", "bench run"]
watches: []
unmeasured: "One full run per app on three apps and one on a real ticket: too few for a proof."
asked: "2026-12-24: the user asked for a lighter flow that scores substantially better on ENGINEERING.md, and left the design to the session. The same day they accepted that 2.0.0 ships it unproven, the edit to the always-loaded orchestration.md included"
queue: "6"
---

## Change

- `skills/code/SKILL.md`: runs inline in the calling session, which builds every phase itself. The coder dispatch and its brief, the hand-back gate, the per-phase review loop and the `+fast` modifier are gone. Kept: one phase then a stop, the change-file check, run notes, word rulings, tradeoff holds, plan impacts, dependency approval and recorded rulings.
- The builder reads its own diff in full before each stop, and again after a later edit. Each open risk goes into the stop.
- The next phase goes on in the same session, or after a /clear.
- `orchestration.md`, `skills/_shared/lane-brief.md`: "never code directly" becomes "build through `/code`".
- A phase runs only the tests of what it changes: its own, and those of the callers and screens it can affect. A wider run that a plan lists in a phase is left to CI or the close, unless the plan says the phase must not go on without it, and the stop names each. No plan needs an edit.
- The tick is the last step, after the result of every test the phase started. An edit after it opens the phase again. A failure that looks older leaves a phase open unless its test covers no code the branch changed; then the stop names it and the close proves it on the base.
- Only an autonomous close ticks its own phase, once, before cleanup.

**On the day a machine moves to 2.0:**

- First end every running `/code`, `/review` and `/close-branch`. Finish a close already begun on the old version, and record any credit that waits for CI: its saved command fails after the update.
- Then update, and start fresh sessions. An open session keeps the old text and calls scripts that are gone.
- A run stopped in the middle of a resume may have its stop in `stop.prev.md`, which `/code` does not read. Rename it to `stop.md`.
- Rulings recorded before the update are not listed. Confirm again each one that still matters.
- In a bare-layout checkout the first stop may be refused with a mention of `phase_start.py`. Write it again: the second write passes.

## Evidence

One unregistered #6 run: nine coders took 133 of 148 building minutes, about 79 of them in calls that ran checks, and the build had 11 violations of its own on /reflect against 5 for one plain session with the same plan. One run each.

Tests in a phase: the user's standing rule to run tests only for changed code. No general time saving is claimed.

## Result

One full run on each of three outside apps, against plain Claude with the same plan: 10 issues worth a fix against 21, reported serious ones 1 against 6, at about 4.6 times the cost. Beyond those, three serious faults in its builds and two in plain Claude's were reported by no check. On one real ticket, run once: 9 against 12 worth a fix, no verdict. Against the flow before it, on two of the apps: 32% cheaper and 32% less working time.

## Watch

-

## Back-out

Revert the commit.
