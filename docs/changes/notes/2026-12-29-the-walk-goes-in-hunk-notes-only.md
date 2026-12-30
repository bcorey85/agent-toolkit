---
type: "Change"
change_type: "changed"
title: "The walk goes in hunk notes only"
description: "The walk at a phase stop and at a close is one list of notes in hunk, in reading order. Nothing is written into the code any more, so nothing has to be cleared before an edit, a review or a commit."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T23:10:42-06:00"}
seq: 15
origin: "user"
kind: "user-rule"
components: ["skill/code", "skill/close-branch", "skill/review-findings", "skill/pr-comments", "skill/reflect", "skill/glossary", "skill/refactor", "shared/review-loop", "agent/code-fork"]
evidence: ["user rule", "home evidence"]
watches: []
asked: "2026-12-29T22:59-06:00: the walk goes in hunk notes only, now that a hunk key steps through them in reading order; the script that writes and clears the comments and the commit check for leftovers go too"
proof: ["Trial builds of 2026-12-29 in ~/dev/evals/1124: app with hunk open, one hunk-notes call, 4 of 4 notes; app-no-hunk with no session, all four stops in stop.md and that file named in the reply"]
unmeasured: "Two real stops and a look at the pane, no rule meter. No close has run with it yet. The texts that only lost a clear step have no step to show in a run."
searched: {"by": "a general-purpose subagent that did not write the texts", "others": ["skills/_shared/nvim-jump.md stays: it sends the walk of a change to walk.md and covers other lists", "skills/code/SKILL.md joined: a toolkit lane's stop lists no walk stops", "skills/close-branch/SKILL.md stays: its call after the commit shows the branch diff, walk.md covers the call before it", "skills/_shared/closing-phases.md stays: it only asks that the walk was delivered"]}
queue: "1124"
---

## Change

This reverses two user rules: [Temporary review notes at phase stops](2026-12-26-temporary-review-notes-at-phase-stops.md) of 2026-12-26 and [The close's walk sits in the code too](2026-12-27-the-close-s-walk-sits-in-the-code-too.md) of 2026-12-27.

- `claude/.claude/skills/_shared/walk.md` gives one way: one `hunk-notes` call with every stop in reading order.
- A stop on deleted code anchors on the nearest line that hunk shows and says what was removed.
- `stop.md` or the close report lists every stop's place and title, since hunk can lose its notes. It holds the note text of each stop that hunk did not take, or of all when no hunk session is open.
- At a close with every change staged or committed the call takes `--base`. While a change is unstaged or untracked it does not, so the pane stays on those changes.
- Deleted: `review_notes.py`, `clear-review-notes`, their test, the leftover check in the git gate, the marker in the branch sweep, and every step that cleared notes or skipped them. The `walk:` line of a review result goes with them.
- Texts that lost such a step or line: `claude/.claude/skills/code/SKILL.md`, `claude/.claude/skills/close-branch/SKILL.md`, `claude/.claude/skills/review-findings/SKILL.md`, `claude/.claude/skills/pr-comments/SKILL.md`, `claude/.claude/skills/reflect/SKILL.md`, `claude/.claude/skills/glossary/SKILL.md`, `claude/.claude/skills/_shared/review-loop.md`, `claude/.claude/skills/_shared/fork-runner.md` and `claude/.claude/agents/code-fork.md`.

## Evidence

User rule. The reason for the comments was that notes in hunk were hard to follow in order. A hunk extension now steps through them with one key.

## Result

One phase was built twice in a throwaway web app by an agent that followed the new text.

- With hunk open: one call, 4 of 4 notes posted. The key stepped through them in the posted order, which was not file order. `git status` listed only the four files of the phase.
- With no hunk session: the call failed, `stop.md` held all four stops with their text, and the reply named that file.
- On a clean tree the plain call posted nothing and the call with `--base` posted 2 of 2.

## Watch

A close with phases committed and fixes unstaged: the stops on committed code stand only in the report until the commit.

## Back-out

Revert the commit.
