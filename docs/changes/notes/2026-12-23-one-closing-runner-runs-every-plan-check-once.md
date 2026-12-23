---
type: "Change"
change_type: "changed"
title: "One closing runner runs every plan check once"
description: "Every runnable local plan item goes to one closing runner, each command runs once, and the long tests wait for a statement that no known problem is open."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T16:06:13-06:00"}
seq: 8
origin: "user"
kind: "fix"
components: ["shared/review-loop", "agent/plan-verifier", "script/close-commands", "script/full-check", "script/criteria-dry-run"]
evidence: ["procedure-run", "user-rule", "unproven"]
watches: []
unmeasured: "No rule-meter run and no full close: that the loop goes through every report and records the statement has no measured lift. The lane may not run a paid meter."
queue: "1015"
---

## Change

`close_commands.py run` now runs every runnable local Automated Verification item of a plan, whatever kind of command it is, and each distinct command once per tree and environment. A command that is not a known test command stores its exit code and output, and each item that lists it is judged by its own line. The plan-verifier runs none of these commands; `criteria_dry_run.py --scoped-only` prints the stored results.

A plan item fails, with a line that says how to rewrite it, when its command can hide a failure: a pipe into `tee`, `|| true`, a no-match search joined to a second step. An item tagged as a test also needs a passed test in its output, whatever wrapper runs it. A run with only skipped tests is no pass.

`run --quick` runs the lint and search items before the plan-verifier, so a failure still gets its repair round. An unknown command counts as long. A quick result counts only on the exact tree, HEAD and plan. A long result also survives a plan tick. A red quick item stops the long ones.

A newer red result of a command wins over an older pass of the whole check. A saved log is judged again only for the same environment and base.

After the review loop has read every report, it records one `triage` statement: the problems still open, or none. `full_check.py --close` and the long `close_commands.py run` do not start while the statement is missing, was made on another tree or lists a problem, while a plan item is refused, while a quick item is not green, or while the criteria have no passing verdict on this tree. A long item that has no result yet does not block. `full_check.py` without `--close` behaves as before.

## Evidence

The user asked for one closing runner on issue #1015 and approved the parts before this one on 2026-12-23. On one bench task a fix coder reported an admin leak in its prose, listed no open question, and the loop recorded done.

In a scratch repo with Playwright 1.63: one `rg` listed in two items ran once, passed one item and failed the other. A second run started nothing. Another terminal size started nothing; one new variable ran all four commands again. Playwright with no test, `--pass-with-no-tests` included, and with only skipped tests failed, also behind a Python wrapper. A plan with one shared Django run, eight linters called by path and a Playwright wrapper went from no result to all green with two long runs, and a second run started nothing.

## Result

The statement proves that someone went through the reports and put the result on record. It does not prove that the list is complete. A test command typed by hand is not stopped.

## Watch

A plan item that passed before and is now refused as able to hide a failure, although it cannot.

## Back-out

Revert the commit.
