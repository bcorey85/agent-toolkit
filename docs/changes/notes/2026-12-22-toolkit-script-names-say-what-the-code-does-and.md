---
type: "Change"
change_type: "changed"
title: "Toolkit script names say what the code does and use the glossary's words"
description: "About 75 function, constant and class names in the toolkit scripts now say what the code does and use the glossary's words; no output, key, flag or exit code changes."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T23:14:17-06:00"}
seq: 16
origin: "user"
kind: "user-rule"
components: ["skill/glossary"]
evidence: ["user request"]
watches: []
test: ""
asked: "2026-12-22: the user asked for /glossary unify on every major module, with every finding fixed"
unmeasured: "No behavior changes, so there is nothing to measure. No intake number reads it."
---

## Change

- A name that writes, pushes or stops now says so: `tests_pass` is `require_passing_tests`, `pilot_passes` is `record_inline_pilot_pass`, `agent_report` is `take_agent_report`.
- A name that read wider or narrower than its result is corrected: `runs_in_foreground` is `is_main_foreground_call`, `refused_call_ids` is `errored_call_ids`.
- A hook stopping a call is a "block" in names, never a "deny" or a "refusal". The `permissionDecision` value, stored keys and printed text keep their words.
- "Receipt" names only the full-check receipt: `receipt_covers_tree` is `suite_receipt_covers_tree`, `targeted_receipt_problem` is `targeted_evidence_problem`.

Left out: names in files that lanes 776, 980 and 994 change (queued), and the names that dotfiles scripts import.

## Evidence

user request.

## Result

The string constants of each changed Python file were compared with the version before: only the benchmark tables that name functions differ. The full suite passed on the renames, 4920 tests with 0 failures. Docstring lines were rewrapped after it.

## Watch

None: see `unmeasured`.

## Back-out

Revert the commit.
