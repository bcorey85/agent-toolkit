---
type: "Change"
change_type: "fixed"
title: "The hillclimb projection counts a fixed cost per reader and current page rates"
description: "The projected cost that hillclimb prints is close to what its readers use."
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

`tools/hillclimb_reads.py` projects reader tokens as a fixed part for each reader (58,530) plus a part for each page (142,479). Before, it used 99,675 for each page and nothing for the reader. The rates are a least-squares fit over the 62 readers of the two finished Sonnet 5.6 runs.

## Evidence

The old rates came from one run with 6.8 pages for each reader; groups now hold at most 4. The missing reader part explains about a tenth of the use. The larger cause is that a page costs more on Sonnet 5.6 than the old rate.

## Result

Reader tokens in millions, from `moment_price.py run-cost`:

| Run | Model | Readers | Pages | Old projection | New projection | Used |
| --- | --- | --- | --- | --- | --- | --- |
| 653f6e319df5 | Sonnet 5.6 | 47 | 178 | 17.7 | 28.1 | 28.0 |
| f003abc90c22 | Sonnet 5.6 | 15 | 45 | 4.5 | 7.3 | 7.5 |
| be64c8d98cdb | Sonnet 5.5 | 44 | 143 | 14.3 | 22.9 | 17.7 |
| 910d6d45a59e | Sonnet 5.5 | 10 | 36 | 3.6 | 5.7 | 4.2 |

The two Sonnet 5.6 rows are the fitted runs, so their match is not a test. The two Sonnet 5.5 rows are now 30 to 35 percent too high; readers run on the current Sonnet, so the fit leaves them out. One check outside the fit: 24 finished four-page readers of the still open run e0d90a9ac937 used 636,000 tokens each, and the new rates give 628,000. The issue's 30.0M and 8.1M are the figures reported at the time; the stored transcripts of the readers give 28.0M and 7.5M.

## Watch

-

## Back-out

-
