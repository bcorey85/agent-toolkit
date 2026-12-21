---
type: "Change"
change_type: "fixed"
title: "merge_gate refuses a prompt change that strands a rule-meter scenario"
description: "The merge gate runs agent-evals' rule text check on a prompt change and refuses the branch that strands a rule-meter scenario; a direct land_lane run prints it and goes on."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-21T14:36:08-06:00"}
seq: 6
origin: "session-report"
kind: "fix"
components: ["script/merge-gate", "script/land-lane"]
evidence: ["tests/scripts/test_merge_gate_checks.py"]
watches: []
test: "tests/scripts/test_merge_gate_checks.py::MergeGateChecksTest.test_a_lane_is_refused_for_the_scenario_it_strands_and_not_for_one_stranded_at_the_base"
---

## Change

`merge_gate.py` has a `rule-texts` check. When the diff touches an agent, skill, rule or top-level prompt file under `claude/.claude/`, `lib/rule_text_check.py` runs agent-evals' `rule_meter.py check-rule-texts` on the lane. A stranded scenario is run again on the prompt tree of the base: one stranded in both passes with a note, one stranded only in the lane refuses with its line. A crash or unreadable report refuses. A missing agent-evals or subcommand prints a note and passes. `land_lane.py` run directly prints the same report and goes on.

## Evidence

agent-evals issues 900 and 911: a toolkit change removed text a meter scenario quotes, and the agent-evals suite went red after it landed. The pre-commit hook that caught this was removed when the script it called was archived.

## Result

On the test fixture with the real check, a lane that rewords the sentence TC01 quotes is refused naming TC01, and the same lane with an unrelated edit to that file lands. The merge gate and land_lane test files pass, 162 tests.

## Watch

None: tests pin the refusal and the crash.

## Back-out

Revert the commit.
