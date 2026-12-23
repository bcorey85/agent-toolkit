---
type: "Change"
change_type: "fixed"
title: "A hillclimb quote waits for the reader transcript to hold the page"
description: "hillclimb_reads.py next --quote and quote wait up to 5 seconds for the reader's transcript to hold the page just printed, then answer with a retry that needs no reprint."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T01:23:11-06:00"}
seq: 2
origin: "hillclimb"
kind: "fix"
components: ["script/hillclimb-reads"]
evidence: ["many readers of one hillclimb run got no printed page waits for a quote for a page just printed", "the new test failed before the fix"]
watches: []
test: "tests/scripts/test_hillclimb_reads_check.py::HillclimbReadsCheckTests.test_next_waits_for_a_reader_transcript_that_does_not_hold_the_print_yet"
queue: "1011"
---

## Change

When no transcript holds a recorded print yet, both quote commands look again every half second for up to 5 seconds. If it is still missing they record nothing and tell the reader to run the same command again without reprinting. A second refusal sends the reader to a new print.

## Evidence

The script confirms a print from the reader's transcript on disk, and that file can lag. Readers reprinted pages of about 24k characters or stopped, and replacement readers were dispatched.

## Result

A quote sent while the transcript lags is accepted once the print arrives. A page that was never printed is refused at once, as before.

## Watch

-

## Back-out

Revert the commit.
