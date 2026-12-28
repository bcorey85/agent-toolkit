---
type: "Change"
change_type: "changed"
title: "Code keeps one version of each thing before a phase stops"
description: "/code ends each phase by opening every pair the helper search lists and keeping one version, or naming the rule that keeps two; the search now covers test helpers and prints one line for each new place, naming what it may repeat."
generated: {"by": "claude-code/claude-sonnet-5-6", "at": "2026-12-27T19:48:55-06:00"}
seq: 8
origin: "user"
kind: "user-rule"
components: ["skill/code", "skill/coder-core", "script/refactor-flow", "shared/review-loop", "agent/coder"]
evidence: ["user ruling", "controlled replay"]
watches: []
asked: "2026-12-27: The user asked that code built through /code stop leaving second versions of things that already exist."
---

## Change

- `/code` § Build the phase gets one step: a second version is a defect even when the tests pass. It runs the check and the definition of a copy in `agents/coder.md` at phase end, and adds: open every listed pair, change every named site, small size or an existing pattern is no reason to keep two, and the stop names each pair left as two with its rule.
- `refactor_flow.py helpers` compares test helpers with test files, adds jscpd's repeated blocks, matches same names, and prints one line for each new place, naming each place it may repeat, strongest first, with no shape strings. Markdown is scanned as plain text, so a fenced copy in a plan does not stand in for the source.
- `agents/coder.md`: before replacing a version, compare both on missing, empty and failing inputs, returned text, limits, fallbacks and waits. Share only the part that is the same; what one version alone does stays with its caller, and a merge never removes behavior.
- `coder-core` drops the `HELPER TRIAL` request after that search, and passes it every source file the change touched.
- The review loop's read-only reviewer reports each real copy from that search as a finding and edits nothing; the loop collects `HELPER TRIAL` lines from its caller only.

## Evidence

Old against new toolkit on the finished diffs of four public changes, Opus, medium effort, two runs a side on three and one on the fourth. Cases, copies and bar were written down before the first run.

## Result

Known copies gone, counted blind: old 3 of 14, new 8 of 14 (5 more half gone: the new code uses the shared version, older test files keep theirs). Test helpers: old 1 of 10, new 4 of 10. Pairs that must stay apart: old merged one once; new merged none, but removed one unrequested pair of limits in both runs and asked about it. Type checks and tests: no new failure. Extra change lines: old 4,169, new 5,776. Cost: old 2.43 USD a run, new 2.65. Fourteen runs cannot separate the parts of this change. A blind read of every merge found unannounced behavior changes about even, old 18 and new 20. Four more runs with the later fixes removed no more copies, and one merged a pair that must stay apart. All four changed what a caller gets: two limits removed or tied together, one fallback dropped, an undo that waits for more. With the sentence above that shares only the same part, five runs on the same two cases kept both limits apart (3 of 3) and the fallback (3 of 3), and one of two undo changes stayed as it was; the other added a wait and said so.

Five finished branches of a real project, read by two readers: no app behavior was lost where two versions became one, but two shared test helpers dropped a check that the old tests had. Hence "each test keeps every check it had", which has not been tried in a run.

## Watch

Stops that list many pairs left as two, merges that change behavior, and phase ends that run out of budget.

## Back-out

Revert the commit.
