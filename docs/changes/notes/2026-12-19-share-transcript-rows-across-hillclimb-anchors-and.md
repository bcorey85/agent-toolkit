---
type: "Change"
change_type: "changed"
title: "Share transcript rows across hillclimb anchors and waste"
description: "Hillclimb finds anchors and waste in the same snapshot and checks items in their saved order."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-19T17:32:51-06:00"}
seq: 4
origin: "user"
kind: "fix"
components: ["skill/hillclimb", "script/hillclimb-reads", "script/hillclimb-waste"]
evidence: ["user"]
watches: []
test: "tests/scripts/test_run_rendering.py::OneRenderingAtATimeTests.test_no_two_transcript_renderings_are_alive_during_list_and_check"
queue: "816"
---

## Change

On an anchor cache miss, waste detection takes every parsed record from the
same numbered, timed row stream as anchor selection. Rendering still follows
selection. Standalone waste detection streams the file. Only `list` adds newly
discovered stored results; `check` reports them without changing the item list.

## Evidence

A cold `list` reopened the transcript for the first timestamp and a separate waste scan. It also rendered transcripts before stored results, so `check` had to reconstruct the saved order.

## Result

In a CLI walk, opens of the watched transcript fell from five to three, including discovery. A row past the timestamp prefix parsed twice instead of three times. Labels, groups and shown ranges matched on resume. Calls and results across the window still paired, and a transcript after the window still named its stored file.

## Watch

-

## Back-out

Revert the shared row reader and item pass together.
