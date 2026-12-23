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

`run --quick` runs the lint-only and search items before the plan-verifier, so a failure still gets its repair round. An unknown command counts as long.

After the review loop has read every report, it records one `triage` statement: the problems still open, or none. In a close, the whole `full_check.py` and the long `close_commands.py run` do not start while the statement is missing, was made on another tree or lists a problem, while a quick item is not green, or while the criteria have no passing verdict on this tree. A long item that has no result yet does not block.

## Evidence

The user asked for one closing runner on issue #1015 and approved the parts before this one on 2026-12-23. On one bench task a fix coder reported an admin leak in its prose, listed no open question, and the loop recorded done.

In a scratch repo with Playwright 1.63: one `rg` listed in two items ran once, passed one item and failed the other. A second run started nothing. Another terminal size started nothing; one new variable ran all four commands again. Playwright with no test, `--pass-with-no-tests` included, and with only skipped tests failed.

## Result

The statement proves that someone went through the reports and put the result on record. It does not prove that the list is complete. A test command typed by hand is not stopped.

## Watch

A close that is given up leaves its statement. A whole `full_check.py` on that branch is then refused after the next edit, until a new statement is recorded.

## Back-out

Revert the commit.
