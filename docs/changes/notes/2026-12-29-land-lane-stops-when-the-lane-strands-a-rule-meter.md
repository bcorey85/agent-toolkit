---
type: "Change"
change_type: "fixed"
title: "land_lane stops when the lane strands a rule-meter scenario"
description: "land_lane.py stops before the push when the lane itself strands a rule-meter scenario; before, it printed the scenario and landed."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T14:01:03-06:00"}
seq: 10
origin: "session-report"
kind: "fix"
components: ["script/land-lane"]
evidence: ["session report", "tests"]
watches: []
test: "tests/scripts/test_land_lane.py::LandLaneTest.test_a_scenario_the_lane_strands_stops_before_the_push_and_one_stranded_at_the_base_is_printed"
queue: "1115"
---

## Change

- `land_lane.py` run directly stops before the push when the rule-text check refuses the lane: the lane strands a scenario that the base does not already strand, or the check could not run. The message names each scenario and the section of agent-evals `METHOD.md` that says what to do and in which order to land.
- A scenario that the base already strands stays a printed line.
- `merge_gate.py` and the check itself are unchanged.

## Evidence

On 2026-12-29 two landings for #1111 printed the scenarios they stranded and exited 0. The agent-evals suite was then red on every branch.

## Result

Replayed on that day's toolkit texts against the commit before them: the landing stops and names 12 scenarios. With the repaired scenarios in agent-evals it goes on. With a base that already strands them it prints them and goes on.

## Watch

-

## Back-out

Revert the commit.
