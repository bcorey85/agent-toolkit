---
type: "Change"
change_type: "changed"
title: "The close names every excused failure by test name"
description: "A command covered by another command's run now names the tests that run excused, and the whole check prints the names under its pre-existing failure line."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-22T18:29:20-06:00"}
seq: 10
origin: "user"
kind: "fix"
components: ["skill/close-branch", "shared/review-loop"]
evidence: ["reproduction"]
proof: ["2026-12-22: the call the recap line names, close_commands.py problem, ran on a real vitest repo and a real pytest repo right after a close run that excused one failure in each. It printed `failed as on the base:` with the command and the test name both times (src/cart.test.js::cart > sums the items; tests.test_cart::test_sums_the_items), exit 0. No agent wrote a recap in this run."]
watches: []
test: "tests/scripts/test_close_commands.py::CloseCommandsTest.test_a_covered_command_is_not_run_and_counts_only_while_its_cover_is_green"
asked: "2026-12-22T18:30:00-06:00: the user said to work through every open non-bench queue item"
unmeasured: "How often an excused failure went unnoticed at a close is not counted."
---

## Change

`lib/close_proof.command_status` adds the shared run's verdict and reason to a covered command's line when that run was excused. `review/full_check.py` keeps the failed tests of an excused run in their own detail, and `review/full_check_base.print_result` prints them under the `pre-existing failure:` line. The recap in `claude/.claude/skills/close-branch/SKILL.md` asks for each excused failure by test name. What either check accepts is unchanged.

## Evidence

reproduction: a shared run excused by the base left its covered commands reading only `green in` with that run, and the whole check printed only the base commit.

## Result

Each excused failure is named where the close reports it.

## Watch

-

## Back-out

-
