---
type: "Change"
change_type: "changed"
title: "The last conflicts of the fourth rule search that cost something are settled"
description: "The last conflicts between the rule texts that a fourth blind search found and that cost something are settled, and the hand-written rule texts are no longer than before."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T20:19:31-06:00"}
seq: 14
origin: "session-report"
kind: "user-rule"
components: ["agent/smell-reviewer", "agent/test-reviewer", "agent/plan-verifier", "agent/spec-criteria", "agent/mutation-tester", "skill/code", "skill/close-branch", "skill/refactor", "skill/review-findings", "skill/pr-comments", "skill/cc", "skill/triage", "skill/test-audit", "shared/review-loop"]
evidence: ["user rule", "judgment"]
watches: []
asked: "2026-12-29: the user asked that each toolkit rule gets one written home, after three rules were found drifted or in conflict in one morning"
unmeasured: "No session has run on the new texts and the rule meter did not run. Each changed order below is a ruling, not a result. The deleted words are repeats of a rule in the same file, or reasons and descriptions that gave no order."
searched: {"by": "a free helper that did not write the texts", "others": ["skills/_shared/closing-phases.md joined: reported was missing from the ends a finding can have", "skills/review/log-review-finding joined: its field text did not know a reported finding", "skills/close-branch/SKILL.md joined: only the code reviewer got the ticket's criteria in its prompt", "skills/code/SKILL.md joined: a test that the plan declares red held the tick", "agents/plan-verifier.md joined: the manual checks of a moved phase", "skills/_shared/reviewer/packs/test.md joined: test:S2 did not name the asks it now takes, and the report form had no place for a ticket without a folder", "skills/review-findings/SKILL.md joined: the route for a failed check holds only when no ask is open", "skills/pr-comments/SKILL.md joined: a new requirement that fits no file would have stopped the whole hand-over", "agents/mutation-tester.md stays: a new test and an older one that both fail on the mutation leave the new one in, the safe side, as before", "skills/coder-core/SKILL.md stays: a fix coder may run a check that the plan declares red, which takes a plan, a red test in the same file and a repair at once", "skills/_shared/reviewer/packs/smell.md stays: a held repeat is still filed as a copy, and the loop and the coder hold its move", "skills/test-audit/SKILL.md stays: with no test file at all the audit is skipped, as before", "skills/cc/claude-comments-consume stays: two comments on one line in one second share an id"]}
queue: "1111"
---

## Change

**Orders that a normal session meets**
- The close reports an old defect in code that the branch has no part in. It no longer has to fix it, prove it harmless or stop for an ask. A defect that breaks an AC still may not end that way.
- A file that the prompt keeps from the reviewer, such as a plan's questions, no longer counts as unread and no longer costs the credit.
- Lines of new files that git does not track yet count toward the size of a review.
- In a close every reviewer gets the ticket's criteria, not the code reviewer alone. With them in its prompt and no plan folder, the test reviewer takes them as the ticket. Both of its asks on an expected value carry a rule.
- `/refactor`: the script's list holds the accepted asks, as the skill's does.
- `/triage` gives the user the `/debug` line to type, since only the user can start it.
- The reason why only a person can check an AC stands on its own line.

**Rarer inputs**
- A finding on a file that the diff deletes is kept, at the deleted line when nothing else is stranded.
- A phase moved to another ticket: the close runs none of its commands and the plan verifier judges none of its criteria.
- A check that the plan declares red until a later phase is left out by the builder and by the review loop, and holds no tick.
- An `Agent-run` check runs in a phase when the user's own yes names that phase.
- A test file split off for length is no unasked file. A repeat that the builder had to hold is no misplaced helper; it can still be reported as a copy.
- A lane's last push takes only what the close has not pushed.
- A skill's gotcha line carries no date.
- The user can keep the plan folder at the end of a close. The close then commits the reviewed tree, no other, and says that it is not recorded as done.
- `/cc`: two comments of one second in one file have two ids. A deferred comment is listed until 48 hours after it was written, and the summary says when it goes.
- `/test-audit` sends every `fix` finding on. A mutation that only another test catches leaves the cut standing.
- A review stop names every failing check, and an answer to one reruns it.
- The review after a refactor gets the asks already ruled.
- `/pr-comments` hands a new requirement on with the defects when it fits an existing file, and names it otherwise. Only defects are logged.

**Left as they are**
- Waits for the user: a heredoc or a chain that a skill orders after `EnterWorktree`; "a criterion diff" for a ticket AC in `CLAUDE.md`; and a second Jira tool that four skills would need in `allowed-tools`, since the entry would drop a permission prompt.
- Without cost: the end of `/glossary unify` with no glossary; the stage of a defect typed in the chat; the route of an audit finding in the script's line; two areas to talk about; who runs the whole suite; the pointer to the Close pass row; the form of a coverage gap; a nit in the docs report; the row of a plan that the last check refuses; "queue item" for a line of the decision log; "recap" for the close report.

## Evidence

Three free helpers searched the texts blind for the fourth time. A judge read both places of each of 213 rows and held 38 as real: 2 of medium cost, 25 low, 11 without cost. 25 of them are repaired here. A free helper then read the change and found 21 places where it still clashed and 4 lost orders; the note lists what became of the ones that count. A second session read the pushed change and found two orders that lost a check (the plan for the test reviewer, the reviewed tree when the folder stays) and two small ones; all four are repaired.

## Result

Two comments of the same second got two ids, and resolving one kept the other. The other rows are texts that no session has run.

## Watch

-

## Back-out

Revert the commit.
