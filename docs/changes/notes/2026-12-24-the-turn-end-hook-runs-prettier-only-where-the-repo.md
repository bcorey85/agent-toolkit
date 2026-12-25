---
type: "Change"
change_type: "changed"
title: "The turn-end hook runs Prettier only where the repo runs it"
description: "A .prettierrc alone no longer makes format_changed.py reformat changed files; a package script, lint-staged, a commit hook or a make target must name Prettier."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T15:10:00-06:00"}
seq: 8
origin: "session-report"
kind: "fix"
components: ["script/format-changed"]
evidence: ["user ruling 2026-12-24", "stopped run"]
watches: []
queue: "1072"
---

## Change

- `format_files.py`: at turn end Prettier runs on a file only when a folder from the file up to the repo root names it in a package script, lint-staged, a commit hook config, a Makefile or a justfile. A config file alone is not enough.
- Biome, oxfmt, ruff, rustfmt and the lint fix are unchanged.

## Evidence

One app keeps an old `.prettierrc` but lints with ESLint's own style rules. The hook reformatted files after the phase check had passed, and they then had 12 lint errors plus layout changes nobody asked for.

## Result

A repo that uses Prettier only in an editor or in CI no longer gets formatted at turn end. Not measured yet.

## Watch

-

## Back-out

Revert the commit.
