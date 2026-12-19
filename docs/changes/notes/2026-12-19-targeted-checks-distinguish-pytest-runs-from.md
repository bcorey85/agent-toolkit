---
type: "Change"
change_type: "fixed"
title: "Targeted checks distinguish pytest runs from mentions and run hooks last"
description: "The phase gate derives Django tests when a verification command only mentions pytest. Targeted review runs pre-commit last without counting hooks as tests."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-19T10:07:21-06:00"}
seq: 2
origin: "user"
kind: "fix"
components: ["script/gate-commands", "script/check-scope", "script/launched-command", "script/full-check"]
evidence: ["gate_commands.py phase.txt 1", "full_check.py --targeted"]
watches: []
test: ""
asked: "2026-12-19: The user selected both the pytest invocation fix and the shared targeted execution path from the audit. Review policy and CI deferral settings stay unchanged."
queue: "805"
---

## Change

Use the invoked program or Python module in each shell step to decide whether a phase runs pytest. Reuse a prefix only from the first program step; earlier shell declarations are not replayed. Recognize `systemd-run`, `uv --project . run` and `pdm run`. Eligible wrapped checks now follow the same local-run rules as unwrapped checks. Recognize `coverage run -m pytest` without using coverage to launch Ruff.

Run the final pre-commit command in the same loop as the changed-path checks, with the same deadline, combined log and result reporting. Restore hook edits even on error. Only ordinary checks can earn test credit or compare failures with the base commit.

## Evidence

In a scratch Django repo, `gate_commands.py phase.txt 1` turned `git grep pytest` into `git grep pytest app/tests/test_models.py`. Changing the search term to `something` selected Django. The old prefix scan also mistook the value of `uv run --with pytest` for the program.

## Result

Both searches now derive `python3 manage.py test app.tests.test_models --noinput`. Direct, wrapped and directory-prefixed pytest commands still target the named file. A hook-only targeted run that printed a passing test summary recorded `tested: false`. A hook that rewrote a file and exited zero failed the check and left the original contents intact.

## Watch

-

## Back-out

Revert the runner-selection and targeted execution changes together with their owner entries.
