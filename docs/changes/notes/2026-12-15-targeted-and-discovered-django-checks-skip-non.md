---
type: "Change"
change_type: "fixed"
title: "Targeted and discovered Django checks skip non-Python root manage.py wrappers"
description: "Django check discovery and targeted gate commands distinguish real Python manage.py scripts from shell wrappers, preferring a real subfolder manage.py or invoking the wrapper through its declared shell."
generated: {"by": "agy/gemini", "at": "2026-12-15T23:36:35-06:00"}
seq: 8
origin: "work-count"
kind: "fix"
components: ["script/gate-commands", "script/full-check"]
evidence: ["work incident", "reproduction"]
watches: []
test: "tests/scripts/test_targeted_review_check.py::TargetedReviewCheckTest.test_targeted_check_skips_non_python_root_manage_py_wrapper"
queue: "758"
---

## Change

Added `code/django_manage.py` and wired it into `code/gate_commands.py` and `code/check_discovery.py` so a root shell wrapper named `manage.py` is never handed to `python` as Python source:

- `is_python_manage_script` verifies a `manage.py` has no non-Python `#!` shell interpreter and parses with `ast.parse`; `wrapper_shell` resolves the declared `#!` interpreter basename (handling `env` flags and assignments) before checking for Python.
- `nearest_manage_script` searches runnable test paths first and prefers a real Python `manage.py` above them before falling back to a non-Python wrapper; `subfolder_python_manage_scripts` locates real Python `manage.py` files in subfolders.
- `resolved_listed_manage_command` rewrites listed `<python> <non-python manage.py> test ...` commands in place via `bash_ast` word spans (preserving leading `NAME="val"` assignments, operators, and redirects with no trailing newline) to use the real subfolder `manage.py` or the wrapper's shell.
- `check_discovery._discovered_manage_words` prefers a unique subfolder real Python `manage.py` over a root shell wrapper, falling back to running the root wrapper through its shell when no unique subfolder Python `manage.py` exists.
- `gate_commands._join_shell_words` preserves `NAME='value'` formatting for leading environment assignments containing spaces.

## Evidence

Work incident where targeted `full_check.py` ran a root shell-wrapper `manage.py` through `python3` (`SyntaxError`) while the real Django `manage.py` lived in a subfolder; reproduced with failing-first targeted check cases.

## Result

Targeted and discovered Django checks run the real subfolder `manage.py` through Python when present, or invoke a root shell wrapper through its declared shell instead of failing with `SyntaxError`.

## Watch

-

## Back-out

Revert the commit; `code/django_manage.py` is only imported by `code/gate_commands.py`.
