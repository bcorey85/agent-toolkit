---
type: "Change"
change_type: "changed"
title: "Hillclimb checks page credit once and tracks compaction by row"
description: "Hillclimb checks each page from one set of prints and quotes. The waste reader uses distinct requests and the last accepted compaction row instead of parallel counters."
generated: {"by": "pi/gpt-6.3-astra", "at": "2026-12-20T10:07:37-06:00"}
seq: 7
origin: "user"
kind: "fix"
components: ["script/hillclimb-reads", "script/read-run-store", "script/transcript-waste"]
evidence: ["existing tests"]
watches: []
test: "tests/scripts/test_read_run_store.py::StoreTests::test_a_lost_print_does_not_count_and_a_quote_before_a_live_print_does_not_either, tests/scripts/test_hillclimb_reads.py::HillclimbReadsCase::test_counting_verdict_is_held_when_any_counted_print_was_held, tests/scripts/test_transcript_waste.py::OversizedRereadTests::test_the_re_read_bound_is_twenty_requests"
queue: "859"
---

## Change

In one pass, `check` tallies unread pages and read pages whose reader verdict is `NOT_LOOKED_UP`. A valid quote counts only the live prints before it. The waste reader records the request distance from compaction at call time. It groups each file reference by the latest accepted compaction when the attachment arrives; references that arrive before any compaction form their own group.

## Evidence

179 existing tests passed across the read store, hillclimb reads and waste, reader compaction, run rendering, transcript anchors and transcript waste.

## Result

The same pages require a print and quote. A result that arrives across a later compaction still cannot earn a re-read.

## Watch

-

## Back-out

Revert the page evidence and waste reader changes together.
