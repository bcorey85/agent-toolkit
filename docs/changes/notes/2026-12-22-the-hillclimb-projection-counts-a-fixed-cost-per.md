---
type: "Change"
change_type: "fixed"
title: "The hillclimb projection counts a fixed cost per reader and current page rates"
description: "Hillclimb prints a range of projected tokens that holds what its Sonnet 5.6 runs used."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T23:17:40-06:00"}
seq: 17
origin: "session-report"
kind: "fix"
components: ["script/hillclimb-reads"]
evidence: ["session report"]
watches: []
test: ""
queue: "999"
---

## Change

`tools/hillclimb_reads.py` projects reader tokens as a fixed part for each reader (58,530) plus a part for each page (142,479). Before, it used 99,675 for each page and nothing for the reader. The rates are a least-squares fit over the 62 readers of runs 653f6e319df5 and f003abc90c22. `list` prints a range, from 0.95 to 1.75 times the fit, for the total and for fresh, cache read and output.

## Evidence

The old rates came from one run with 6.8 pages for each reader; groups now hold at most 4. The missing reader part explains about a tenth of the use. The larger cause is that a page costs more on Sonnet 5.6 than the old rate.

## Result

Reader tokens in millions, from `moment_price.py run-cost`:

| Run | Model | Groups | Pages | Old projection | New range | Used |
| --- | --- | --- | --- | --- | --- | --- |
| 653f6e319df5 | Sonnet 5.6 | 47 | 178 | 17.7 | 26.7 to 49.2 | 28.0 |
| f003abc90c22 | Sonnet 5.6 | 15 | 45 | 4.5 | 6.9 to 12.8 | 7.5 |
| e0d90a9ac937 | Sonnet 5.6 | 207 | 731 | 72.9 | 110.5 to 203.5 | 192.3 |
| be64c8d98cdb | Sonnet 5.5 | 44 | 143 | 14.3 | 21.8 to 40.2 | 17.7 |
| 910d6d45a59e | Sonnet 5.5 | 10 | 36 | 3.6 | 5.4 to 10.0 | 4.2 |

The fit alone gives 28.1M and 7.3M for its own two runs, and 116.3M for e0d90a9ac937, which used 1.65 times that. Its readers made 4.0 calls for each page, against 2.5 and 2.8 in the fitted runs. The median four-page group there used 617,000 tokens, close to the fitted 628,000; a long tail of costlier groups makes the difference. One rate cannot be close to all three runs, so the line gives a range. The upper end rests on that one run, and a run with a longer tail would pass it. The two Sonnet 5.5 runs used less than the low end; readers run on the current Sonnet, so neither the fit nor the range covers them. The issue's 30.0M and 8.1M are the figures reported at the time; the stored transcripts of the readers give 28.0M and 7.5M.

## Watch

-

## Back-out

-
