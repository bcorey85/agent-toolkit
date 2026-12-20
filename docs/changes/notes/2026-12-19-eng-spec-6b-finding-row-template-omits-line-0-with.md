---
type: "Change"
change_type: "fixed"
title: "eng-spec 6b finding-row template omits line=0 with file=unlocated"
description: "Remove line=0 from the eng-spec 6b-review finding-row command template when file=unlocated is passed."
generated: {"by": "antigravity/gemini-neon", "at": "2026-12-19T17:14:13-06:00"}
seq: 5
origin: "work-count"
kind: "procedure-rule"
components: ["skill/eng-spec"]
evidence: ["work 2026-12-17: one 'line=0 dropped' warning per finding row every eng-spec review round"]
watches: []
proof: ["bash claude/.claude/skills/review/log-review-finding --check kind=finding lane=eng-spec scope=standalone iter=1 gate=plan-reviewer disposition=fix class=correctness 'file=unlocated' actioned=fixed level=must-fix"]
queue: "815"
---

## Change

Drop `line=0` from the `log-review-finding` finding-row template in `claude/.claude/skills/eng-spec/phases/6b-review.md` step 20b where `'file=unlocated'` is passed.

## Evidence

`log-review-finding` rejects `line=` alongside `file=unlocated` and prints `log-review-finding: file=unlocated takes no line=; line=0 dropped.` on stderr for every finding row logged from the 6b-review template.

## Result

Running the updated template command through `log-review-finding --check` exits 0 with no stderr warning.

## Watch

-

## Back-out

Restore `line=0` in `claude/.claude/skills/eng-spec/phases/6b-review.md` step 20b.
