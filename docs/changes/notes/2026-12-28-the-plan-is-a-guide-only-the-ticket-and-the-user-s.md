---
type: "Change"
change_type: "changed"
title: "The plan is a guide: only the ticket and the user's own rulings bind"
description: "Only the ticket and the user's own rulings bind. The builder may leave the rest of a plan when the code shows something better, and says so at the stop. A reviewer never leaves out a finding because the plan or a planner's choice says so."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-28T20:50:02-06:00"}
seq: 33
origin: "user"
kind: "user-rule"
components: ["skill/coder-core", "skill/code", "agent/review-loop", "agent/code-reviewer", "agent/test-reviewer", "agent/plan-verifier", "agent/domain-language-reviewer", "agent/docs-reviewer", "agent/smell-reviewer", "agent/coder", "skill/eng-spec", "skill/reflect"]
evidence: ["census", "bench run", "user rule"]
watches: []
asked: "2026-12-28: the user ruled that the plan is a guide, that only the ticket and the user's own decisions bind, and that no reviewer leaves a finding out because of the plan or a planner's choice"
unmeasured: "No run has been made on this text. The test is designed, with its bar, and waits for a go. Open: whether reviewers now ask again what the user has already answered."
queue: "1104"
---

## Change

One shared rule, `skills/_shared/rules/plan-is-a-guide.md`, stands in `coder-core`, in the reviewer core and in `plan-verifier`: only the ticket's own words and the user's rulings bind, and the rest of a plan is the planner's best guess, a second version or a second name that it orders included. It takes the place of the line in `quality-read.md` that called an approved plan choice settled.

**The builder**

- `coder-core`: follow the code where it contradicts the plan or shows something better. A change to a public contract or stored format still goes through **Tradeoff decisions** first. `PLAN-IMPACT` is now only for a ticket criterion or a wrong toolkit part.
- `coder-core`: a review finding is no longer skipped because its fix would undo the plan. The name the code has comes before a word the plan orders.
- `/code`: each place where the build left the plan gets one line in `## Plan Deviations` and one at the stop. The ask before a ticket criterion changes is as it was.
- `agents/coder.md`: a merge that would change a public contract is an open question, no longer a plan impact.
- The section `Read the plan phase-scoped` is gone from `coder-core`. `/code` says what to read, and a sibling phase may be read when needed.

**The reviewers**

- Reviewer core: a planner's choice never drops or lowers a finding and proves neither code nor a test right. What the user ruled is not asked again.
- Review loop: the line that told reviewers not to file a question that a ruling "in the plan" answers is gone. An open ask is ruled from the ticket, the code and the diff.
- Test reviewer: an assertion that contradicts the ticket is a finding also when the code and the plan agree with it. The plan's criteria count only where the ticket is silent.
- Domain-language reviewer: only the glossary and the user's word rulings are written rules, not the plan's `Use` column.
- `plan-verifier`: an item only the plan asks for is done when it was built another way or a logged line leaves it out. Ticket criteria are checked as before.
- `reviewer-calibration.md`: the text on plan impacts is gone. Its two readers get no plan.

**Planning**

- `03-decisions.md` and the spec's `## Decisions` say who ruled: `planner`, `user <date>` or `open`.
- `plan-format.md`: contracts are no longer frozen at approval, and a file that only a later phase names is no longer closed.

Built again from these: `code-reviewer`, `docs-reviewer`, `domain-language-reviewer`, `smell-reviewer`, `test-reviewer`.

## Evidence

The user's ruling.

Finished builds: every copy that a plan ordered reached the code, 17 of 17 in one set and 6 of 6 in another. 24 plans ordered 43 second names for things the code already named.

Planted weak assertions: the test reviewer named 6 of 6 where only the ticket was against the test, and 2 of 6 where the plan repeated the mistake. One code reviewer left a find out because it was "ruled".

## Result

Not measured. A reviewer with ticket-first wording alone did no better in one earlier bench, 9 finds against 8, so this change may prove too weak where a plan repeats a mistake.

## Watch

Nothing by script. On the next finished branches, count findings left out because of a planner's choice, copies and second names that a plan ordered, and questions the user had already answered.

## Back-out

Revert the commit.
