---
type: "Change"
change_type: "changed"
title: "/code builds in the main session, one phase at a time, and reads its own diff for quality before each stop"
description: "The session that runs /code is the builder for every phase. No code-fork, no coder per phase, no hand-back gate; one phase check, a quality read and the human stop remain."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T08:20:00-06:00"}
seq: 2
origin: "user"
kind: "user-rule"
breaking: true
components: ["skill/code", "skill/coder-core", "rule/orchestration"]
evidence: ["user rule", "bench run"]
watches: []
asked: "2026-12-24: the user asked for a lighter flow that scores substantially better on ENGINEERING.md, and left the design to the session"
queue: "6"
---

## Change

- `skills/code/SKILL.md`: runs inline in the calling session, which builds every phase itself. The coder dispatch and its brief, the hand-back gate, the per-phase review loop and the `+fast` modifier are gone. Kept: one phase then a stop, `phase_start.py`, scope and change-file checks, the phase check and tick, run notes, word rulings, tradeoff holds, plan impacts, dependency approval and recorded rulings.
- `skills/coder-core/quality-read.md`: new. Eleven checks the builder makes, three before the edits and eight over the diff, with a short record per phase in the run folder. The builder reads the printed diff in full, and again after a later edit; the record names what the read found, and each open risk goes into the stop. The close's structure review uses the same list.
- `skills/code/phase-end-block.md`: adds what is still uncertain and the files no phase names. The next phase goes on in the same session, or after a /clear.
- `orchestration.md`, `skills/_shared/lane-brief.md`: "never code directly" becomes "build through `/code`".
- A phase runs only the tests of what it changes: its own, and those of the callers and screens it can affect. `skills/_shared/plan-format.md` gives a wider regression run one home, the Close pass section. A plan already written with such runs in a phase needs no edit: `/code` leaves them for the close, unless the plan says the phase must not go on without one, and the stop names each.
- `scripts/lib/close_proof.py`: the close now asks for every command in the Close pass section. It used to skip them, so a regression run moved there could go unrun unseen. An item there whose command cannot be read, such as one with a missing runner, stays open until the closer names the command it ran instead, or says why none applies (`close_commands.py verdict --no-command --reason`). The script records which, and judges neither. No plan needs an edit for it.
- The tick is the last step: after the quality-read record and the result of every test the phase started. An edit after it opens the phase again. The phase check stays, one passing run on the final tree of the phase. A failure that looks older leaves a phase open unless its test covers no code the branch changed; then the stop and the quality-read record name it, and the close proves it.
- `skills/close-branch/SKILL.md`: the first criteria read is recorded before any fix, so what waits for proof stays owed after a lost session. A failed group of tests is judged before any narrower run. Only an autonomous close ticks its phase, once, before cleanup.

## Evidence

One unregistered #6 run: nine coders took 133 of 148 building minutes, about 79 of them in calls that ran checks, and the build had 11 violations of its own on /reflect against 5 for one plain session with the same plan. One run each.

Tests in a phase: the user's standing rule to run tests only for changed code. No general time saving is claimed.

## Result

Not measured yet.
