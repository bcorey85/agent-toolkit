---
type: "Change"
change_type: "changed"
title: "Each open point of a phase stop is settled at the close"
description: "A stop carries the points still open, the close's first reviewers check them, and each ends as fixed, shown harmless or a question to the user."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T20:10:00-06:00"}
seq: 26
origin: "work-count"
kind: "user-rule"
asked: "2026-12-24: the user accepted that 2.0.0 ships this change without proof, and that work on the flow goes on after it"
components: ["skill/code", "skill/close-branch"]
evidence: ["user rule", "work log"]
watches: []
unmeasured: "No run has used the new text yet."
---

## Change

- `skills/code/SKILL.md`: every `stop.md`, a hold too, repeats each unsettled point of the one it replaces, under `Still uncertain:`.
- `skills/close-branch/SKILL.md`: the first reviewers get that list. Each point ends as a fix, as rejected with proof, or as an ask that says what goes wrong for a user.
- Credit waits until the user says that a part only a person can check has passed; the row is then written on the same tree.
- Lines that said a rule a second time are gone.

## Evidence

In one full run on mealie, four phase stops named the same risk: a DNS lookup without a limit, so that a live attempt can be replaced and sent twice. The close listed it as a known limit, and nobody decided on it.

## Result

Words stay level. No new record and no script.

## Watch

-

## Back-out

Revert the commit.
