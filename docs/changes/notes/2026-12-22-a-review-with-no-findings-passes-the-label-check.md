---
type: "Change"
change_type: "fixed"
title: "A review with no findings passes the label check"
description: "check-labels with no --finding prints no findings and exits 0."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T14:56:20-06:00"}
seq: 5
origin: "session-report"
kind: "fix"
components: ["script/review-row-vocab"]
evidence: ["census"]
watches: []
test: ""
asked: "2026-12-22T14:56:20-06:00: the user said go on #960, picked from a ranked list"
queue: "960"
---

## Change

`review_row_vocab.py check-labels` with no `--finding` prints `no findings` and exits 0. A malformed `--finding` still
exits 2, and an invalid label still exits 1.

## Evidence

The review loop tells every reviewer to run `check-labels` until it exits 0. A docs-reviewer with a clean report hit
exit 2 on 2026-12-22, because argparse required at least one `--finding`.

## Result

Run on this branch: no `--finding` exits 0, `--finding fix core:M3` exits 2, `--finding fix core:M99 bug` exits 1.

## Watch

-

## Back-out

-
