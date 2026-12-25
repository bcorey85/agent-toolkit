---
type: "Change"
change_type: "changed"
title: "The naming reviewer compares names, runs on Opus, and logs the kind of each clash"
description: "domain-language-reviewer lists what each word and glossary entry stands for before it judges, runs on Opus in place of Haiku, and its finding rows carry the kind of clash."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T21:41:18-06:00"}
seq: 35
origin: "bench"
kind: "fix"
components: ["agent/domain-language-reviewer", "shared/review-loop"]
evidence: ["bench"]
watches: []
unmeasured: "The text ran on three finished branches, not yet in a real close. The line that names the kind did not run at all."
---

## Change

- `_shared/reviewer/packs/domain-language.md`: a new **Compare** step, two new checks (one word for two concepts; an entry the diff makes untrue), a glossary word is never ordinary English, and each finding ends with its kind. Model `opus`.
- `_shared/review-loop.md` § Rows: a finding of this reviewer carries `failure_class=<its kind>`, a field that `log-review-finding` already stores.

## Evidence

Three finished branches with a glossary, 33 clashes, two runs on two of them: today's text on Haiku found 15%, this text on Haiku 18%, on Opus 58%, with no false find. 95% of the finds on Opus were worth a change. It costs 1.03 dollars a branch against 0.02.
The bar set before the runs was two thirds, so this ships only by the user's ruling.

## Result

Expected: about a dozen more clashes found per close, one dollar more, no added step.
