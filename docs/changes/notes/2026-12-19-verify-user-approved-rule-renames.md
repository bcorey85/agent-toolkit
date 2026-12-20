---
type: "Change"
change_type: "fixed"
title: "Verify user-approved rule renames"
description: "The rule-meter check recognizes an explicitly approved rename of an unchanged path-scoped rule, without treating missing metrics as proof."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-19T19:50:53-06:00"}
seq: 1
origin: "session-report"
kind: "fix"
components: ["script/merge-gate"]
evidence: ["user ruling", "manual verification"]
watches: []
test: ""
queue: "802"
---

## Change

`claude/.claude/scripts/tools/merge_gate.py` recognizes one regular Markdown file renamed within `claude/.claude/rules/`. Only flat lowercase names with optional digits and hyphen-separated words qualify. The committed blob, including the paths list, must match. The check rejects possible imports, runtime references to either filename and other changed rule prose. It does not verify moves between skills or the original `display.md` extraction via an import.

For this route, one `user-rule` note names both full repo paths in backticks in Change. Substitute the actual date and repo paths in `asked: "YYYY-MM-DD: User approved moving <old repo path> to <new repo path>"`. Use `unmeasured: "The rule meter cannot distinguish identical rule text loaded in the same scope."` The gate checks the move independently. The absence of a field metric is not a reason to skip meter evidence.

## Evidence

The user limited this exception to verified moves on 2026-12-19. The existing paths for meter counts, procedure runs and wiring fixes remain separate.

## Result

The committed branch check accepted the documented same-scope rename and refused ten variants: missing, unrelated or invalidly dated approval, a missing metric, another kind without proof, a missing path, changed text, changed paths, a named dependency and mixed rule prose. The two existing merge gate test files passed all 88 tests.

## Watch

-

## Back-out

Remove the verified rename route from the shared rule-meter check.
