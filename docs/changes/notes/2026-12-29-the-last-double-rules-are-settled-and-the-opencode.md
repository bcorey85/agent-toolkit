---
type: "Change"
change_type: "changed"
title: "The last double rules are settled and the opencode agent copies are gone"
description: "The last rows of #1111. A business rule gets a name even when it is one line, a part is split off for a reason, planning's scope step is the one home for depth, only the user posts replies on a PR, and the opencode agent copies are gone."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T11:49:41-06:00"}
seq: 7
origin: "user"
kind: "user-rule"
components: ["agent/coder", "agent/smell-reviewer", "skill/architect-core", "skill/review-findings", "skill/pr-comments", "skill/triage", "skill/eng-spec", "script/fix-loop-end", "script/claude-doctor"]
evidence: ["user rule", "judgment"]
watches: []
asked: "2026-12-29: the user agreed to name a one-line business rule at once, to split a part off only for a reason, to delete the opencode agent copies, and to keep posting on a PR for themselves"
unmeasured: "No session has run on the new texts and the rule meter did not run. Each change is a ruling, not a result."
queue: "1111"
---

## Change

- **A one-line business rule gets a name at once** (`CLAUDE.md`, `helper-placement.md`). Before, one text kept it inline until a second caller and another asked for a name. Any other one- or two-line expression still stays inline. The frontend rules say the same.
- **A part is split off for reuse, for behavior of its own, or because the whole is hard to read** (`CLAUDE.md`). Before, that text never let a split wait, while the frontend rules start a component as one file. Where a responsibility belongs is still settled at the start.
- **Depth of planning** (`phases/3-scope.md` is the home). `/triage` no longer forces DEEP for a migration or a dependency that the ticket itself asks for. A changed access boundary is DEEP in both texts, and it rules out the lean path. `/triage` keeps its rule on new endpoints.
- **Only the user posts a reply on a PR.** `/review findings=` posted its Aikido replies itself, through `fix_loop_end.py reply`. That command now prints one `!` line with all replies, the stop shows it, and the user runs it. It no longer remembers which replies went out, so a line run twice posts twice, and after one failed post the later ones wait.
- **Deleted: the three opencode agent copies** (`code-reviewer`, `mutation-tester`, `spec-criteria`), the opencode check in `claude-doctor.sh`, their mentions in two shared texts, and the parts of tests that read them. The formatter still leaves files under `.config/opencode/` alone. The doctor's check read the installed opencode folder, so opencode agents kept outside this repo no longer get its warning when they differ from Claude's.

## Evidence

The rows come from the list of rules that stood in several texts, made for #1111. The user ruled on the first two, the replies and the copies on 2026-12-29. The orchestrating session ruled on planning depth the same day. The work logs hold no use of the opencode copies outside the user's own repos, but they would not record most of it.

## Result

Not measured.

## Watch

-

## Back-out

Revert the commits.
