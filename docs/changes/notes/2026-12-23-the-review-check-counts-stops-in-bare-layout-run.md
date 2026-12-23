---
type: "Change"
change_type: "fixed"
title: "The review check counts stops in bare-layout run folders and write_stop.py stops"
description: "The hand-back review check accepts an incomplete stop in a bare-layout run folder and one written through write_stop.py."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T14:46:45-06:00"}
seq: 7
origin: "session-report"
kind: "fix"
components: ["script/fork-review"]
evidence: ["census"]
watches: []
test: "tests/scripts/test_fork_review_gate.py::ForkReviewGateTests.test_a_stop_in_the_run_folder_of_a_bare_layout_worktree_passes"
---

## Change

The review check takes the run folder from git for the phase's repo and accepts only that exact `stop.md`, so a bare-layout folder under `.bare/worktrees/<name>/` counts. It also reads a `write_stop.py` call for `stop.md`: the result must print that path, and the file on disk must be written during the call and say the phase did not end. A later write of `stop.md` replaces an earlier stop. A raw shell redirect still does not count.

## Evidence

census

Real runs, 2026-12-19 to 2026-12-23:

- acfc027d56 wrote a valid incomplete stop in a bare-layout run folder and would have been refused.
- a48acae0ae8d20cdc wrote its stop through `write_stop.py`, whose result printed the exact path. The check did not read the call.
- Six runs wrote `stop.md` with a raw shell redirect. That form is not accepted.

## Result

A run that stopped properly in either way is no longer sent back.

## Watch

-

## Back-out

Revert this change. The check then refuses both kinds of stop again, and no saved state needs a repair.
