---
type: "Change"
change_type: "changed"
title: "A call about code or a name shows A and B as code"
description: "A choice about code or a name shows both sides as code on the planning page, a phase stop and the close."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2027-01-01T22:27:38-06:00"}
seq: 5
origin: "user"
kind: "user-rule"
components: ["skill/code", "skill/eng-spec", "skill/close-branch"]
evidence: ["user rule", "one trial"]
watches: []
asked: "2027-01-01T22:23-06:00: wants to see code for both sides of a call, words alone are hard to compare; approved the exact wording and that code no longer counts in the page's word limit"
proof: ["one run, 2027-01-01: a fresh session rewrote the two calls of a real phase stop page by the new text; both came out as an A and a B block of at most 10 lines that parse, with one line of cost each"]
searched: {"by": "a fresh agent read the rules, skills, agents, script messages, README and docs for how a choice is shown and for limits on a page", "others": ["claude/.claude/skills/code/SKILL.md joined: its YOUR CALL form points to the rule and keeps the bullets for other choices", "claude/.claude/skills/architect-core/SKILL.md joined: a call no more has to be bullets", "claude/.claude/display.md stays: it is for messages, these are pages in a file", "claude/.claude/skills/eng-spec/phases/5-interview.md stays: that talk is about the product and has no code"]}
queue: "1159"
---

## Change

`claude/.claude/skills/_shared/page-head.md` holds the rule for all three pages. `claude/.claude/skills/code/SKILL.md` points to it under YOUR CALL, `claude/.claude/skills/architect-core/SKILL.md` no more asks for bullets, and the first leaves code out of the page's 400 to 600 words. Other lines of both files lost words to stay under the ceiling; no rule was taken out.

## Evidence

The user's ruling, 2027-01-01.

## Result

In the one run the two calls went from 131 words to 68 words and four code blocks. The B sides were not run as code. The run found one clash, which bullets a code choice keeps, and the form now says so.

## Watch

Does B stay honest code, or does a page draw it worse than it would be?

## Back-out

Revert the commit.
