---
type: "Change"
change_type: "removed"
title: "Five checks for separate coder agents are gone"
description: "The hook check on a coder agent's hand-back and four hook checks on a code-fork that runs /code are gone, about 5,800 lines of script code. Since 2.0.0 /code builds in the main session, so these checks had nothing left to check."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T08:28:49-06:00"}
seq: 9
origin: "session-report"
kind: "fix"
components: ["script/coder-gate", "script/turn-end-gate", "script/fork-write-scope", "script/write-stop", "script/code-launch-gate", "script/open-child-gate"]
evidence: ["caller count", "before and after run", "user rule"]
watches: []
test: ""
---

## Change

- Hand-back check: `coder_gate.py` keeps only `bash-hook`. Gone are `set`, `finish`, `clear`, `summary`, the `SubagentHandback` entry in `settings.json`, and the scripts that ran the check commands and sorted their failures.
- End check of a code-fork that runs /code: `turn_end_gate.py` no longer runs on `SubagentStop`. `fork_review.py`, its two reader modules and `fork_close_pass.py` are gone.
- Resume check: `resume_review_gate.py` and its calls in `fork_write_scope.py` and `write_stop.py` are gone.
- Wait after a server error: `overload_retry.py` and its call in `turn_end_gate.py` are gone.
- Running code-fork check: `code_launch_gate.py` no longer looks for a code-fork of this session on the same plan.
- In all 17 whole scripts, the parts of 45 others that only these checks used, and the tests whose only subject they were.
- `open_child_gate.py` no longer tells the reader to run `coder_gate.py finish`, `coder-core` and `code` no longer name a check at hand-back, and the refusal of a code-fork's shell write no longer speaks of a phase.

A session that started before the update still calls `coder_gate.py hook`, and `turn_end_gate.py` on `SubagentStop`. Both exit 0 with no output. They can go in the next release.

## Evidence

- Caller count: since 2.0.0 no script, skill or agent sets a hand-back check, records a resume or starts /code as a code-fork.
- Before and after run: 209 made-up hook events went to the old and the new scripts, with the log rows off and on. The 184 events outside the five checks give the same exit code, output and files. The other 25 differ, each because one of the five checks is gone. 31,550 calls of the shared functions that changed give the same answers.
- The user ruled the removal on 2026-12-25.

## Result

No hook refuses these any more:

| What passes now | What guards it |
|---|---|
| A coder agent hands back with a failed or missing check | Text only: `coder-core` § Verify before you report, and the one check run after the last fix in `review-loop.md` Step 5 |
| A code-fork ends /code without a review, or ticks a close phase it did not finish | /code runs in the main session: the stop for the user after each phase, then the review, criteria and checks of `/close-branch` |
| A resumed /code run writes its stop after unreviewed changes, or repeats the last stop | The same stop for the user, in `code` § Phase end |
| The main session ends its turn after a server error stopped a code-fork that ran /code | Nothing: the main session is the builder |
| /code starts on a plan that a code-fork of the same session still builds | Nothing: the main session is the builder |

Still refused as before: a coder's or a code-fork's shell write into a work tree, a coder's whole suite or whole-package check, a code-fork's Write outside its run folder, a hand-back while a helper still runs, /code in a checkout that another live session holds, and a main-session stop on a permission question.

## Watch

Nothing.

## Back-out

Revert this change.
