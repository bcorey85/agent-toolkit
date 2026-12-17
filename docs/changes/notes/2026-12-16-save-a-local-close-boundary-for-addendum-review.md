---
type: "Change"
change_type: "fixed"
title: "Save a local close boundary for addendum review"
description: "Close reports local done without requiring CI or credit; later committed changes use the saved close commit as their review base."
generated: {"by": "claude-code/gpt-6.3-astra", "at": "2026-12-16T23:02:06-06:00"}
seq: 7
origin: "user"
asked: "2026-12-17: The user ruled that close-branch runs one full review and then reports done, reviews later corrections as addenda, never nags about credit on push or PR creation, follows the plan ADR: yes|no decision and always deletes the plan folder."
kind: "procedure-rule"
components: ["skill/close-branch", "shared/review-loop", "script/close-state", "skill/code", "shared/closing-phases"]
evidence: ["procedure run"]
watches: []
proof: ["Disposable linked-worktree procedure walk /tmp/close772-review-proof.log: an already-open PR and queued CI were simulated with a local gh fixture; the full check deferred to CI and the credit command did not record credit. The user path ran guarded ADR cleanup and saved done without waiting; unchanged selected done, dirty work was refused, and the committed correction selected /review base=<saved SHA> with only the correction commit in range. A separate autonomous path recorded credit after simulated green CI, ran the real tick, continued Step 7 through guarded deletion, and saved the cleanup commit as done. The walk did not dispatch either reviewer loop or the criteria verifier.", "Round-one draft command walk /tmp/buro772-round1-walk.log: captured the review-end tree, refused an edit after review without writing a marker, then saved done after guarded cleanup; unchanged selected done and one later commit selected addendum. The handoff through the result, stop, and main session was checked by reading the procedures, not by dispatching agents.", "Final draft `/tmp/buro772-final-smoke.log` refused a missing or changed pre-tick ADR decision and changes outside the selected plan."]
queue: "772"
---

## Change

In `claude/.claude/skills/close-branch/SKILL.md`, check the saved branch boundary before resolving the plan or reviewing. Report CI status without holding user close; keep the existing credit attempt and lane CI, credit, and tick order. Pass the saved SHA to an addendum review as described in `claude/.claude/skills/_shared/review-loop.md`, and do not reinterpret an invalid boundary as a fresh branch.

For an autonomous Close pass, `claude/.claude/skills/code/SKILL.md` now continues `/close-branch` Step 7 at `prepare-cleanup` after the tick and reports done only after the cleanup boundary is saved. The closing-phase guide in `claude/.claude/skills/_shared/closing-phases.md` points to the same handoff. No plan reread or second tick follows deletion.

`claude/.claude/skills/_shared/review-loop.md` returns `reviewed_tree` and the exact `credit_command`. `claude/.claude/skills/review-run/SKILL.md` relays both to `claude/.claude/skills/close-branch/SKILL.md`. `claude/.claude/scripts/lib/close_state.py` requires the pre-approval tree at cleanup, isolates branch state by encoded branch name, and refuses malformed boundaries. `claude/.claude/skills/code/SKILL.md` sends interactive close from the recap to the main session for Step 7 instead of ticking. The autonomous path still records the saved verdict against a newly committed reviewed tree before retrying credit and ticks before cleanup. After the tick, `claude/.claude/scripts/lib/close_state.py` permits differences only in the selected plan file and refuses a changed ADR decision. `claude/.claude/skills/close-branch/SKILL.md` limits those edits to evidence and tick marks. `claude/.claude/skills/_shared/closing-phases.md` requires recorded credit only for autonomous close.

Correct the four script owner lines under the inline owner exception: `push_branch.py` does not check or remind about review credit; the git discipline hook no longer invokes `unreviewed_push`; `local_check.py` owns the ADR default; and `git_push_checks.py` owns only refspec expansion for the hook.

## Evidence

- User close: `/tmp/close772-review-proof.log` used a local `gh` fixture for an already-open PR and queued CI on the reviewed SHA. The real full check deferred to CI; the real credit command did not record credit. The Step 7 CI query still returned `queued` before guarded ADR cleanup and `done`. The save created no credit store. Unchanged returned `done`; a dirty correction was refused.
- Addendum selection: after one correction commit, the walk selected `/review base=<saved SHA>` using the SHA returned by `status`, traced that to `review-run` inputs `repo`, `base`, and `scope=branch-exit` (no close check or criteria), and verified that only the correction commit and `app.py` were in range. The walk stopped at dispatch: it did not run the full-close reviewers, criteria verifier, or addendum reviewers.
- Autonomous close: with simulated green CI, the existing credit command recorded branch-exit credit. The real `plan_edit.py tick` succeeded with a fixture recap, then the walk continued Step 7 at `prepare-cleanup`. `done` refused while the plan folder remained; guarded deletion and its fixture commit preceded saved `done`, without a plan reread or second tick after deletion.

- Round-one draft command walk: `/tmp/buro772-round1-walk.log` refused a post-review tree edit, `{}` and a symbolic `done`; clean cleanup saved done, an unchanged branch returned done, one later commit selected addendum, and a slash/underscore branch pair kept separate state. A simulated tick in a tracked plan allowed preparation only when that plan was the sole post-review edit. The interactive and autonomous handoffs were traced in the changed procedure text; no agents or live CI were dispatched.

- Final draft smoke: `/tmp/buro772-final-smoke.log` refused a missing pre-tick ADR decision, a changed ADR decision, and an edit outside the selected plan.

## Result

The full review belongs to close; later committed corrections are reviewed against the original done commit.

## Watch

-

## Back-out

Revert the change with its linked procedures and tests.
