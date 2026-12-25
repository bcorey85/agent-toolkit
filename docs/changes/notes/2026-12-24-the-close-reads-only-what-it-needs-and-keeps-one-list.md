---
type: "Change"
change_type: "changed"
title: "The close reads only what it needs and keeps one list of what is open"
description: "The close reads four parts of the review loop, runs two scripts less and copies the open points of the last phase stop into its own list. The session rules no longer demand the edit tools."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T20:50:00-06:00"}
seq: 30
origin: "work-count"
kind: "user-rule"
asked: "2026-12-24: the user accepted that 2.0.0 ships this change without proof, its edit to the always-loaded orchestration.md included, and that work on the flow goes on after it"
components: ["skill/close-branch", "rule/orchestration"]
evidence: ["user rule", "work log"]
watches: []
unmeasured: "No run has used the new text yet."
---

## Change

- `skills/close-branch/SKILL.md`: one command prints the parts of `review-loop.md` that the close uses. It is run again on a resume and after a compaction.
- The close no longer runs `toolkit_brief.py` or `phase_change_file.py`. `lane_check.py` and the merge gate still check the change notes of a branch that they land. Nothing calls `phase_change_file.py --branch` now.
- The open points, unanswered asks and person-only checks of the last `stop.md` are copied into the state file before the reviewers go out. The last message goes through that list.
- When an ask stops the close stands in one place. The rule is the same.
- Reviewers may get the criteria, the open points and the prepared prompt as a path. The query plan of a changed query may run in the fix batch. CI status is read when the branch is pushed.
- `orchestration.md`: the bullet that a new file needs Write, and the sentence that the auto-mode notice does not apply to file I/O, are gone. No hook, gate or setting changes.

## Evidence

Eight closes read all 4,481 words of `review-loop.md` and used about 2,000. In the same eight, the change-note check passed each time and the weekly notes gave nothing. In two leaner closes the person never heard how some open points of the phase stops had ended, although the text asked for it in three places.

The auto-mode sentence was metered on 2026-11-22 and kept, for a small effect: 6 shell writes with it, 9 without. See `2026-11-22-the-auto-mode-file-i-o-line-stays-the-meter-shows.md`. That test counted the tool used, not harm. Three leaner runs ignored the sentence and nothing came of it but short waits.

## Result

About 2,500 words less to read in a close. A toolkit branch that is closed without `lane_check.py` learns of missing meter counts in a change note at the merge gate.

## Watch

- Does every line of the list reach the last message?

## Back-out

Revert the commit.
