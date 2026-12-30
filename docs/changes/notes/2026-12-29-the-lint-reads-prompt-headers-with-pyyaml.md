---
type: "Change"
change_type: "changed"
title: "The lint reads prompt headers with PyYAML"
description: "The lint reads skill, agent, rule and reviewer-pack headers with PyYAML in place of its own patterns. Every valid header form passes now; a header that is no valid YAML or repeats a key still fails. PyYAML 6.0.5 (MIT) is needed where the lint runs."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T15:32:22-06:00"}
seq: 12
origin: "user"
kind: "fix"
components: ["script/toolkit-lint"]
evidence: ["user rule"]
watches: []
test: ""
queue: "1117"
---

## Change

`tests/toolkit_lint.py` used about ten patterns of its own that knew only the header forms in use. It now asks PyYAML. `tests/lint.sh` stops with one line when PyYAML is missing, as it does for ruff.

## Evidence

The patterns refused valid forms that nobody had used yet and were hard to read. The user approved the package for the tests and CI on 2026-12-29.

## Result

All headers pass. Tried by hand: an unescaped apostrophe, a second `name:` and `name: a: b` are refused; a block text and a list pass.

## Watch

-

## Back-out

Revert the commit.
