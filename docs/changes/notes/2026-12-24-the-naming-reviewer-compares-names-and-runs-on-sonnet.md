---
type: "Change"
change_type: "changed"
title: "The naming reviewer compares names, runs on Sonnet, and logs the kind of each clash"
description: "domain-language-reviewer lists what each word and glossary entry stands for before it judges, runs on Sonnet in place of Haiku, and its finding rows carry the kind of clash."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T21:57:06-06:00"}
seq: 37
origin: "bench"
kind: "fix"
components: ["agent/domain-language-reviewer", "shared/review-loop"]
evidence: ["bench"]
watches: []
unmeasured: "The text ran on three finished branches, not yet in a real close. The line that names the kind did not run at all."
---

## Change

- `_shared/reviewer/packs/domain-language.md`: a new **Compare** step, two new checks (one word for two concepts; an entry the diff makes untrue), a glossary word is never ordinary English, and each finding ends with its kind. Model `sonnet`, before `haiku`.
- `_shared/review-loop.md` § Rows: a finding of this reviewer carries `failure_class=<its kind>`, a field that `log-review-finding` already stores.

## Evidence

Three finished branches with a glossary, 34 clashes, two runs on each: the old text on Haiku found 15%, this text on Haiku 18%, on Sonnet 49%, on Opus 53%, with no false find. Worth a change were 82% of Sonnet's finds and 95% of those on Opus.
A branch costs 0.49 dollars on Sonnet, 0.99 on Opus and 0.02 before. Sonnet met the rule set before its runs: at least 80% of what Opus finds, at most one false find a branch, at least 70% worth a change.
The first bar, two thirds of the clashes, was not reached by any model. The user approved Sonnet with this text on 2026-12-24.

## Result

Expected: about eleven more clashes found per three closes and half a dollar more a close, with no added step.

## Watch

-

## Back-out

Revert the commit.
