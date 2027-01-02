---
type: "Change"
change_type: "changed"
title: "A phase stop opens with why, what we did and where it fits"
description: "A phase stop opens with why, what we did and where it fits, and ends with the next phase's problem."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2027-01-01T22:40:40-06:00"}
seq: 6
origin: "user"
kind: "user-rule"
components: ["skill/code", "skill/close-branch"]
evidence: ["user rule", "one trial", "outside research"]
watches: []
asked: "2027-01-01T22:38-06:00: a phase diff reads without the starting point its writer had; asked for what, why and where it fits, and approved the exact wording after reading a real page in this form"
proof: ["one run, 2027-01-01: a fresh session wrote these sections for two finished phases of a real ticket without seeing their real stop pages; the main claims of the second were checked against the code and held"]
searched: {"by": "a fresh agent read the rules, skills, agents, scripts, README and docs for what opens or ends the page and for the three sentences that went", "others": ["README.md joined: it said that a stop hunk cannot show stands in full on the page", "claude/.claude/skills/_shared/page-head.md stays: the head comes before WHY", "claude/.claude/skills/coder-core/SKILL.md stays: how a coder reports a decision needed stands there, so the copy in the code skill went"]}
queue: "1160"
---

## Change

`claude/.claude/skills/code/SKILL.md`: WHY, WHAT WE DID and WHERE IT FITS take the place of HOW IT WORKS NOW and its list of steps that hunk did not show; NEXT ends the page, and the next WHY starts from it. Three sentences that stand elsewhere went. `claude/.claude/skills/_shared/walk.md` names the new section. `claude/.claude/skills/close-branch/SKILL.md` leaves NEXT out of the close page.

## Evidence

The user's ruling, 2027-01-01. Two observed studies of code review (arXiv 2507.09637 and 2503.21455) find that reviewers first settle why and what, and then check the code against what they expect.

## Result

In the one run the sections had 375 and 317 words, too many for a page of 400 to 600, so a step now has 20 words and the exceptions are at most three. No run was made with those limits. Whether a person understands the diff better is not measured.

## Watch

Does the user know what to look for in the diff? Does a neat reason ever hide a fault?

## Back-out

Revert the commit.
