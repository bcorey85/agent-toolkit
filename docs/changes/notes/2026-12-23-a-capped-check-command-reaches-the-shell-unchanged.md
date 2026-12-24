---
type: "Change"
change_type: "fixed"
title: "A capped check command reaches the shell unchanged"
description: "A capped check command reaches the shell with its ${name} and $$ as written."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-23T21:29:20-06:00"}
seq: 13
origin: "session-report"
kind: "fix"
components: ["script/memory-cap-scope"]
evidence: ["census"]
watches: []
test: "tests/scripts/test_criteria_dry_run.py::CappedRunTest.test_a_capped_command_gives_the_same_result_as_in_a_plain_shell"
---

## Change

`lib/memory_cap_scope.capped_shell_argv` passes `--expand-environment=no` to `systemd-run` when the command holds a `$` and `systemd-run --help` names the switch. Before systemd 254 the switch is not named, and the command still runs capped without it. The fix covers the commands run by `full_check.py`, the coder gate, `land_lane.py` and `criteria_dry_run.py`. The memory cap hook's rewrite of a plain test run and hand-typed `CAPPED_PREFIX` commands are not covered.

## Evidence

census

Reproduced on 2026-12-23 on systemd 262: capped, `x=1; echo "[${x}]"` printed `[]` and `$$` became `$`, because `systemd-run` expanded the command text before the shell saw it.

## Result

A capped check command gives the same output as in a plain shell. A check that reads `${name}` can no longer pass on an empty value.

## Watch

-

## Back-out

Revert this change. Capped commands that hold `${name}` or `$$` are then expanded by `systemd-run` again, and no saved state needs a repair.
