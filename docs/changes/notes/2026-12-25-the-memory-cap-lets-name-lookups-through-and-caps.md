---
type: "Change"
change_type: "changed"
title: "The memory cap lets name lookups through and caps uv run pytest on a file"
description: "command -v pytest, which vitest and pgrep pytest run no test and pass now; uv run pytest <file> gets the memory cap added instead of a refusal."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T09:00:00-06:00"}
seq: 8
origin: "session-report"
kind: "fix"
components: ["script/memory-cap-scope"]
evidence: ["before and after run", "user rule"]
watches: []
---

## Change

- `memory_cap_scope.py`: a command that only looks a name up (`command -v`, `which`, `type`, `whereis`, `pgrep`) is no test run, so it passes.
- `uv run pytest <file>` and `uv run python -m pytest <file>` get the cap added, as `pytest <file>` does.
- `settings.json`: the two allowances for `phase_start.py`, which 2.0.0 deleted, are gone. The one for `loop_credit.py` stays.

## Evidence

Sixteen commands through the hook, before and after: three lookups went from refused to passed, five test runs from refused to capped, and eight gave the same answer. The user approved both changes on 2026-12-25.

## Result

Still refused: a whole suite, `uv run` with options before the runner, a runner given as a path, and a lookup that feeds a test run.

## Watch

Nothing.

## Back-out

Revert this change.
