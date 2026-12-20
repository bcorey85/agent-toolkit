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

`claude/.claude/scripts/tools/merge_gate.py` recognizes one byte-identical regular Markdown file (Git mode `100644`) renamed within `claude/.claude/rules/`, with no other changes under `claude/.claude/`. Only flat lowercase names with optional digits and hyphen-separated words qualify. The frontmatter must contain only `paths:` and a two-space-indented list of double-quoted globs. The body must be nonempty and the file must contain no `@`. Neither basename may be referenced in committed runtime files or symlink targets. Moves between skills and the original `display.md` extraction do not qualify.

For this route, one `user-rule` note names both full repo paths in backticks in Change. Substitute the actual date and repo paths in `asked: "YYYY-MM-DD: User approved moving <old repo path> to <new repo path>"`. Use `unmeasured: "The rule meter cannot distinguish identical rule text loaded in the same scope."` A duplicate frontmatter key makes the approval ineligible even if its earlier value could not be parsed. The gate checks the move independently. The absence of a field metric is not a reason to skip meter evidence.

## Evidence

The user limited this exception to verified moves on 2026-12-19. The existing paths for meter counts, procedure runs and wiring fixes remain separate.

## Result

The committed branch check accepted the documented same-scope rename and refused ten variants: missing, unrelated or invalidly dated approval, a missing metric, another kind without proof, a missing path, changed text, changed paths, a named dependency and mixed rule prose. The two existing merge gate test files passed all 88 tests.

## Watch

-

## Back-out

Remove the verified rename route from the shared rule-meter check.
