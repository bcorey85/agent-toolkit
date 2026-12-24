---
type: "Change"
change_type: "fixed"
title: "A run whose every test pytest deselected says how to run them"
description: "When pytest deselects every test in a changed file, the targeted check and the hand-back gate say that no test ran and how to run them; it still never passes."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T08:35:00-06:00"}
seq: 3
origin: "session-report"
kind: "fix"
components: ["script/full-check", "script/coder-gate"]
evidence: ["queue item"]
watches: []
asked: "2026-12-24T09:01:30-06:00: the user approved the hand-back message that says no test ran and how to run the tests, despite the 2026-11-22 hold on script/coder-gate; it covers the wording only, nothing that loosens the check"
queue: "1071"
---

## Change

- `lib/check_output.py` names one fault, `ALL_TESTS_DESELECTED_FAULT`, for a pytest run that exits 5 and prints a `N deselected` count and no other summary.
- `review/full_check.py` puts it under the setup-fault result and its command, in a targeted run only. `lib/coder_gate_outcomes.py` adds it to the hand-back stamp.
- The way on it gives already worked: a phase command with `env PYTEST_ADDOPTS="-m ''"` in front, which clears a `-m` filter, reaches both checks and runs the tests. A `-m` option after `pytest` does not, because the checks build their own command.
- `code/lint_commands.py` reads the program behind an `env` front, so that line does not turn a derived `ruff check` into `python3 -m ruff check` on a bare system Python.
- No exit code or outcome changes for a run with every test deselected: the targeted check still exits 2 and the gate still records a setup fault.

## Evidence

Queue item 1071. In a scratch repo whose `addopts` holds `-m 'not live'`, a new test file with one `live` test made the targeted check exit 2 with `setup fault (exit 5)` and the gate record `setup-fault`, with no way on named.

## Result

The same repo prints the new text in both places. With the `env` line in the plan phase, the check runs the test: exit 0 when it passes, exit 1 when it fails. No test was added: apart from that derived `ruff check`, only the text of a stop changed.

Limits: a test that cannot run on the machine still stops the phase. A changed file whose tests are only partly deselected still passes on the ones that ran.

## Watch

None.

## Back-out

Revert this change's commit.
