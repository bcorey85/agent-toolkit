---
type: "Change"
change_type: "changed"
title: "The conflicts that the last rule search found are settled in the text"
description: "A blind search found 21 places where two rule texts disagree. Thirteen of them are settled here by a few words each. No wording was tried in a run."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-30T23:30:00-06:00"}
seq: 9
origin: "session-report"
kind: "fix"
components: ["skill/close-branch", "skill/eng-spec", "skill/code", "skill/glossary", "skill/escape", "skill/refactor", "shared/lane-brief", "agent/domain-language-reviewer", "agent/test-reviewer", "agent/smell-reviewer", "agent/coder", "skill/stage"]
evidence: ["code read", "judgment"]
watches: []
asked: "2026-12-30: the user said yes to merging these wording changes, after being shown what each kind of change does, with every wording in the PR; passed on by the lead session of agent-evals. On 2026-12-29 the user had asked that each toolkit rule gets one written home"
unmeasured: "No wording was tried in a run and the rule meter did not run. The change claims no effect on copies or names. Each new order is a ruling, not a result."
searched: {"by": "two blind readers of the whole text and a judge that wrote none of it; then the session that wrote the change, with rg over the rule texts for each new wording", "others": ["skills/_shared/review-loop.md stays: it says that the repo's CI runs the whole suite, which is not so in a repo without CI, but the order is the same", "agents/copy-reviewer.md stays: its definition of a copy is the one that was measured", "skills/_shared/jira-ticket.md stays: it asks only where a key is looked for", "the opencode agents in dotfiles stay: they hold none of the changed sentences"]}
queue: "1111"
---

## Change

- `claude/.claude/skills/close-branch/SKILL.md`: two like screen texts become one unless a change is named that must not reach both. That is the burden of proof of the copies rule. The old line asked for a reason to join them.
- `claude/.claude/skills/eng-spec/phases/1-ticket.md`: takes the issue's own text, which `/triage` hands over, and asks only when there is no source at all.
- `claude/.claude/skills/code/SKILL.md`: the tick follows the rule on older failures of the same file.
- `claude/.claude/skills/_shared/lane-brief.md`: a lane never runs the whole suite where the repo's CI runs it. Without CI the rule of `/code` holds.
- `claude/.claude/skills/eng-spec/phases/7-handoff.md`: every open choice about access gets its line, also past four.
- `claude/.claude/skills/glossary/SKILL.md`: `/glossary setup` asks before it writes the repo's `CLAUDE.md`.
- `claude/.claude/skills/escape/SKILL.md`: `cc` also stands for a pasted defect, as the seed script writes it.
- `claude/.claude/skills/refactor/SKILL.md`: the list of ruled asks goes only to reviewers that take notes.

**Texts of reviewers and the one-screen rule**
- `claude/.claude/agents/domain-language-reviewer.md`: its first list takes the names of test files. The description says that it looks for fixed words in the names of test functions.
- `claude/.claude/skills/_shared/reviewer/packs/test.md`: the reason "only a person can say which is intended" is gone. The session may rule such an ask.
- `claude/.claude/skills/_shared/rules/copies.md`: two numbers that only a comment ties together are no copy. The user ruled so on 29 December; until now it stood only in the copy-reviewer.
- `claude/.claude/skills/stage/SKILL.md`: a report longer than one screen is saved whole and printed as `display.md` says. A repeat in the description is gone.
- `claude/.claude/agents/coder.md`, `claude/.claude/agents/smell-reviewer.md`, `claude/.claude/agents/test-reviewer.md` and `claude/.claude/skills/_shared/reviewer/packs/smell.md` are filled or built from these.

## Left as they are

- **What counts as a second word** (`rules/names.md` and the domain-language-reviewer): the builder's rule is stricter for local names. No finding follows and nothing is undone.
- **UI rules on props and derived values** (`rules/frontend-style.md` and the smell pack): the builder follows the stricter text and gets no finding.
- **A command for the user in a fork's stop** (`CLAUDE.md` and `review-findings`): only the main session shows it, as `CLAUDE.md` wants.
- **The last line of a transcript reader** (`general-purpose` and `hillclimb`): a script, not this line, says whether the group is done.
- **When the plan folder stays** (`CLAUDE.md` and `adr`): `CLAUDE.md` describes, the ADR skill does the step.
- **What the user types into a lane** (`CLAUDE.md` and the lane brief): waits for the next change of `CLAUDE.md`, which loads on every turn.
- **Heredocs and chains after `EnterWorktree`** (`commit`, `test-audit` and `orchestration.md`): settled in another change.

## Evidence

- Two readers searched the texts at ce14f9b52, each alone. A judge held 21 of 55 rows as real, 4 of them in normal use with a wrong action.
- The old line of the close on screen texts came from a trial close. It had given a webhook's stored failure text the key of another screen's "Connection failed". The new line still orders the look that would have shown this.
- The readers shared 6 of the 21 rows. More conflicts are likely left.

## Result

Not measured.

## Watch

Nothing.

## Back-out

Revert the commit.
