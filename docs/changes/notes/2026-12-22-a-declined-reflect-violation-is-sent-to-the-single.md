---
type: "Change"
change_type: "added"
title: "A declined reflect violation is sent to the single-sightings ledger"
description: "A newly declined violation sends its one-line pattern and component to gh_queue.py sighting."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T08:19:55-06:00"}
seq: 2
origin: "session-report"
kind: "user-rule"
components: ["script/reflect-rows"]
evidence: ["user rule"]
watches: []
test: "tests/scripts/test_reflect_rows.py::ReflectRowsTest.test_a_violation_declined_twice_sends_its_pattern_as_one_sighting"
asked: "2026-12-22: asked by the user (record a declined violation as a single sighting)"
unmeasured: "no work-log metric reads the sightings ledger"
queue: "952"
---

## Change

When `reflect_rows.py` appends a declined row, from `outcome` or at the end of a fix loop, it runs `gh_queue.py sighting` in agent-evals with the first line of the stored finding text and the component, underscores written as hyphens. It sends nothing with the text switch off, with no stored text or with no agent-evals. A failed send is reported and does not fail the decline. `log` and `catch` refuse a component name the ledger would not take.

## Evidence

user rule

## Result

A second sighting of a declined pattern can be recognized. No repo name or branch is sent. The pattern is sent as the reflect run wrote it, so a file path that the pattern names is sent too.

## Watch

-

## Back-out

Revert this change. Ledger entries already written stay.
