---
type: "Change"
change_type: "changed"
title: "The message after planning asks first, in about 100 words"
description: "The message that ends planning opens with the question and its options, then what was decided, one line each, and what no reviewer read. The read-back, what each choice costs if wrong and the problems left alone go in the plan's files."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-31T17:05:00-06:00"}
seq: 7
origin: "user"
kind: "user-rule"
components: ["skill/eng-spec", "skill/code"]
evidence: ["user rule"]
watches: []
proof: []
asked: "2026-12-31: the message at the end of planning is too long to take in after a day of parallel tickets; the question first, then what was decided, one line each"
unmeasured: "Whether a session keeps to about 100 words. No plan has been handed off from these words."
searched: {"by": "rg over the toolkit for Check these, read-back, step 18 and Not reviewed", "others": ["skills/_shared/rules/who-rules.md joined: it names the list by its new heading and by the mark in the files", "skills/_shared/rules/plan-is-a-guide.md stays: it goes by the mark in the plan's files, which keeps its words, so plans written before still count"]}
queue: "1152"
---

## Change

- **The question comes first,** in the title, with every real option under it. Several open questions are numbered and get one reply.
- **Decided for you** takes the place of Check these: at most four lines, the costliest when wrong, plus every choice on access or personal data.
- **Out of the message, into the files:** the read-back (`## Summary`), what a choice costs if wrong, why, and the problems found and left alone (`03-decisions.md`).
- **More choices:** one line with the number of the other choices and of the problems left alone, their topics and the key. A glossary word that the page did not rule counts among the four. A follow-up ticket text gets its own line.
- **Always in the message:** access, personal data, a changed promise, an outside account or secret key, and each line that needs its own yes.
- **A detail** that needs more than a few words goes one level down.
- **The mark in the files** stays `Listed under Check these on <date>`.

Files: `claude/.claude/skills/eng-spec/phases/7-handoff.md`, `claude/.claude/skills/_shared/rules/who-rules.md`, `claude/.claude/skills/code/SKILL.md`.

## Evidence

The user, 2026-12-31, on a real message at the end of planning.

## Result

Not run: no plan has been handed off from these words. The phase's text went from 957 to 942 words.

## Watch

The next message after planning: its word count, and whether a choice on access was left out.

## Back-out

Revert the commit.
