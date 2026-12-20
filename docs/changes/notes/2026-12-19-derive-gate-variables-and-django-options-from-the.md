---
type: "Change"
change_type: "fixed"
title: "Derive gate variables and Django options from the selected command"
description: "Plan-derived gate variables come only from selected Automated Verification commands. Changed-test Django runs keep options from the test step, not from later commands."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-19T17:34:06-06:00"}
seq: 4
origin: "user"
kind: "fix"
components: ["script/gate-commands", "script/check-scope", "script/plan-format", "script/plan-verification", "script/django-manage"]
evidence: ["gate_commands.py plan.md 1", "full_check.py --targeted --base HEAD --plan plan.md --phase 1"]
watches: []
test: ""
asked: "2026-12-19: The user selected both verification command selection fixes from the audit."
queue: "819"
---

## Change

Plan validation, the phase gate and the gate environment use the same command selector. It tries recognized prefixes first and uses the plan’s repository for fallback executable lookup. Django scope, runner reuse and wrapper resolution read the same invocation. Only a leading test step can supply a runner at the repository root.

Changed-test Django runs can reuse a leading, path-qualified executable shell script that resolves inside the repository and runs `exec "$@"` directly, optionally after simple literal exports. Other script bodies are not reused as Django runners.

## Evidence

In a scratch repo with a changed `tests/test_api.py`, `full_check.py --targeted` passed `MODE=old` to pytest from a descriptive `MODE=old value` before the command. For `python manage.py test --settings app.test && echo --verbose`, both `gate_commands.py` and the targeted check copied `--verbose` into the derived test.

## Result

Pytest received no MODE from the description. The chained and standalone Django commands both produced `python manage.py test tests.test_api --settings app.test --noinput`. A CI-only item supplied no variables or flags. The gate kept a `cd backend &&` command verbatim and did not reuse its settings at the root. Literal and quoted assignments and the prefix of an executable repo script still reached the runner.

## Watch

-

## Back-out

Revert the command selection and Django invocation changes with their owner entries.
