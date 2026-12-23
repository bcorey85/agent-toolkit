---
type: "Change"
change_type: "fixed"
title: "A base failure excuses nothing when the base run would use the branch's code or packages"
description: "The phase check and the close run refuse to excuse a failure when the base run would import the checkout, when the branch changed the dependencies, or when the command names the checkout. The base run now works in a temp folder under a lock and prints a start line."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-22T17:51:07-06:00"}
seq: 8
origin: "session-report"
kind: "fix"
components: ["script/full-check", "script/close-commands"]
evidence: ["reproduction"]
watches: []
test: "tests/scripts/test_base_comparison.py::GuardedBaseRunTest.test_a_phase_failure_is_refused_when_the_base_would_import_the_checkout"
queue: "776"
asked: "2026-12-22T17:51:07-06:00: the user said to work through every open non-bench queue item"
---

## Change

`review/comparison_guards.py` holds the guards, and both checks ask it before a base failure excuses anything. A unittest or Django step with `-f` or `--failfast` is refused too, since later tests may not have run. So is a repo with a submodule, in the work tree or on the base, since a comparison worktree does not get it. The base worktree moved from `.git/full-check/base-run` to a `base-run-<digest>` folder under the system temp dir, named for this checkout's git dir, with one lock per checkout. The close's rerun of only the failed tests also copies the checkout's ignored files into both of its worktrees, so a failure that shows only with such a file is no longer settled because both sides lacked it. Environment folders are linked and caches are left out, and over 1 GB of the rest nothing is copied. A failure that repeats in that rerun is settled by it only when there were no such files to copy. Otherwise the whole command is compared with the base.

The guards also refuse a Python program started through the shim of a version manager (pyenv, asdf, mise) when one of the manager's interpreters imports the checkout, or when none can be found. They refuse an editable install too when the command starts a script inside the checkout, such as `./manage.py`.

## Evidence

The phase check had no guard against an editable install, and neither check looked at changed dependencies. jest finds no test in a worktree under `.git`.

## Result

Both refusals are tested through the phase check and the close run.

## Watch

-

## Back-out

-
