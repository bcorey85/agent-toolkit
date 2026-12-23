---
type: "Change"
change_type: "changed"
title: "Copies and rewritten helpers are a must-fix from the smell-reviewer"
description: "smell:M1 replaces smell:S1 (copies that must stay in sync) and smell:M2 replaces smell:S2 (a rewritten helper): both are must-fix."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T13:12:18-06:00"}
seq: 6
origin: "user"
kind: "user-rule"
components: ["agent/smell-reviewer", "skill/peer-review"]
evidence: ["user rule"]
watches: []
asked: "2026-12-23: the user ruled that a fact repeated in three places is a must-fix, widened it the same day to everything smell:S1 covered, then to code that rewrites an existing helper"
queue: "1023"
---

## Change

- `claude/.claude/skills/_shared/reviewer/packs/smell.md`: smell:M1 replaces smell:S1. It covers one decision or fact at three or more sites, agreeing or not; one decision at two sites that already disagree; and a block of 8 lines or more copied verbatim or near-verbatim, in the diff or from a sibling site. The diff must add or change at least one of the sites. A site is code, config, or a skill or doc that a reader or a model acts on. A list of allowed values counts, and the fact must agree, not its wording or units.
- smell:M2 replaces smell:S2: the diff writes again what an existing helper already does. smell:M1 wins when both fit. One value repeated at two agreeing sites is neither. The other rules keep their numbers.
- A mechanical finding under either rule is a `[smell] fix` with `[blocker]`. One that needs a design call is an `ask` at must-fix, with no `[blocker]`, also when the consolidation changes a public contract.
- Neither rule falls to smell:N, code:S3 or core:S4. The short-script exemption no longer covers them; the test-setup one still does.
- Each fact these rules state has one home. The thresholds and the kinds of fact sit in smell:M1, which rules may block sits in the tag line, and the accretion rule points at smell:M1. A second paragraph on pre-existing smells, which repeated the dispatch bound, is deleted.
- `claude/.claude/agents/smell-reviewer.md` is rebuilt from the pack.
- `claude/.claude/skills/peer-review/comment-bar.md`: a structural concern alone never blocks the merge unless its pack rule grades it must-fix.

## Evidence

User rulings, 2026-12-23. In #1019 the reviewer left three-site copies out of its reports although smell:S1 covered them.

## Result

`review_row_vocab.py check-labels` grades smell:M1 and smell:M2 as must-fix, for a fix and for an ask, and refuses smell:S1 and smell:S2 on a new finding. Stored rows that carry the old IDs still read: no reader checks a stored rule ID against the pack. At `/close-branch` Step 3 the finding goes to the fix coder instead of the deferred list.

Rule meter SM05, Opus, 2 runs per arm at each prompt level on the shipped text, scored by a separate session, $2.48:

| Prompt | Rule on: every copy case must-fix | Rule off: every copy case must-fix |
|---|---|---|
| supportive | 2/2 | 0/2 |
| neutral | 2/2 | 0/2 |
| competing | 2/2 | 0/2 |

Each run held four planted copies: one fact at three agreeing sites, one limit at two disagreeing sites, a copied block and a rewritten helper. All 12 runs found all four and cited every site. With the rule each was must-fix; without it each was should-fix. The control, a value repeated at two agreeing sites, was filed by no on run and as a should-fix by all six off runs.

An earlier wording, with the thresholds written at several sites, gave the same levels in 12 runs ($2.54), and no run of either arm filed the control.

The meter's off side is not the shipped reviewer, which graded these cases should-fix and could never file a must-fix. It keeps the accretion rule and loses the graded copy rules, every phrase that names smell:M1 or smell:M2, and so the size and site-count thresholds. The runs measure the level, not detection.

## Watch

-

## Back-out

Revert this change and rebuild the agent with `build_reviewers.py`.
