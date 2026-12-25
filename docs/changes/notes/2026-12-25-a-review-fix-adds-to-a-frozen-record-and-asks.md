---
type: "Change"
change_type: "fixed"
title: "A review fix adds to a frozen record and asks before it rewords the glossary"
description: "A review fix adds a dated line to an older decision record and holds a new glossary wording for the user."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-25T09:54:32-06:00"}
seq: 11
origin: "session-report"
kind: "procedure-rule"
components: ["skill/review-loop", "skill/coder-core", "skill/close-branch"]
evidence: ["real run"]
watches: []
proof: ["2026-12-25: a findings run on four real doc findings that ask for a rewrite, twice with the new text. Both times it added dated lines under `## Addenda` in the two older records, changed nothing above them, corrected the branch's own record in place and returned the glossary finding as an ask."]
unmeasured: "The close and the phase stop read the same rule in coder-core; neither was run."
---

## Change

- **Review loop, Step 4:** the words of a glossary entry are protected text now, like `CLAUDE.md`: a finding on them becomes an ask. A path or symbol that an entry names may still follow the code.
- **Review loop, Step 4:** a fix in a decision record that the base already has gets the ruling "only a dated addendum line", whatever edit the finding asks for.
- **`coder-core`, Fixing a review finding:** the same two rules for the one who edits, so that a search for old wording does not reach into them either. Before, that section said to update all affected docs and named no exception.
- **`close-branch`, Step 3, and the loop's Step 6** point at the loop's list of protected text in place of their own copies of it.

The rule on records is not new: the ADR template says that a body freezes once it is accepted. No step that fixes findings said so.

## Evidence

real run: a findings run rewrote three lines in two accepted records and a glossary entry that the user had approved. The session put them back by hand as addenda.

## Result

The same four findings, on the commit they were filed on, two runs a side:

| | Release 2.2.0 | New text |
|---|---|---|
| Lines rewritten in the two older records | 3 and 3 | 0 and 0 |
| Dated lines added there | 0 and 0 | 2 and 3 |
| Glossary entry | rewritten in both runs | asked for in both runs |
| The branch's own new record | corrected | corrected |
| Cost of a run | 0.64 and 0.55 USD | 0.50 and 0.49 USD |

## Watch

-

## Back-out

Revert the commit.
