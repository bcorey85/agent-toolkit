---
type: "Change"
change_type: "fixed"
title: "Stop distinguishes short action alternatives from leaving state unchanged"
description: "Short bare-object action alternatives pass Stop as choices while keep/leave unchanged-state alternatives still block."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-15T00:27:52-06:00"}
seq: 1
origin: "session-report"
kind: "fix"
components: ["script/turn-end-gate", "script/permission-question"]
evidence: ["reproduction"]
watches: []
test: ""
queue: "706"
---

## Change

Collapsed the narrow `BARE_CHANGE_ACTION` check into a general bare-object action check (`is_second_action`) covering action verbs with an unintroduced object (such as `change formats` and `change input formats`), while preserving the embedded-clause guard. Collapsed `NO_ACTION` into one unchanged-state pattern covering `leave`/`keep` with a bare pronoun or state clause (such as `keep it as it currently is`), with leading `just`/`simply` stripped once before matching. `just`/`simply` is now stripped before every `or` alternative, so `or just fix the parser` counts as a second action. `NO_ACTION` also matches `skip that|this|them` and a bare trailing `skip`, so `Should I fix it or skip that?` now blocks (intended: skipping is a no-action offer). `ACTION_WITH_COMPLEMENT` gains the determiners `my|your|our|its|their`, so `or fix my tests` counts as a second action. A bare-object alternative after a paired-verb noun modifier (`update the enable or disable flag`) is not read as a second action.

## Evidence

Replayed 19 allow cases and 34 block cases through `turn_end_gate.py`, including both #706 examples (`Should I fix the parser or change formats?` now allows; `Should I fix the parser or keep it as it currently is?` now blocks) and all #666 permission, reserved, quoted, and either/or controls. All 40 tests in `test_permission_question.py` and `test_turn_end_gate.py` passed; `tests/lint.sh` passed clean.

## Result

Stop no longer blocks short bare-object choices or lets unchanged-state `keep`/`leave` permission asks through.

## Watch

Watch for bare-object choices missed by the verb list or compound-noun objects misread as second actions, and for `or skip that` offers now blocking.

## Back-out

Revert the `permission_question.py` change.
