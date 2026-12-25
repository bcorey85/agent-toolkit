---
type: "Change"
change_type: "changed"
title: "The builder reads its own diff as the next maintainer, and the quality list is read only at the close"
description: "/code no longer reads quality-read.md for each phase. It extends the code that owns a rule, keeps one version, and reads its diff once as the next maintainer. The close still tests every line of the list."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T23:30:00-06:00"}
seq: 33
origin: "work-count"
kind: "procedure-rule"
proof: ["multi-app round, row 34: twelve builds of two phases, 2026-12-24"]
components: ["skill/code", "skill/coder-core", "agent/coder"]
evidence: ["controlled replay"]
watches: []
unmeasured: "The replay measured a page that also dropped the readability, placement and copy rules and changed the test rule. This text keeps those rules and has not run."
---

## Change

- `skills/code/SKILL.md`: the builder reads `coder-core` and `agents/coder.md`, no longer `quality-read.md`. It reads its phase diff as the next maintainer.
- `skills/code/SKILL.md`, Tradeoff decisions: the two stops of the list (a mechanism much larger than the phase, a path the plan never named) stand here.
- `skills/code/SKILL.md`: "Never make an existing test pass by asking less of the code" moved here from the list.
- `agents/coder.md`: the sentence on the owner of a rule moved here from the list, so a dispatched coder reads it too.
- `skills/coder-core/quality-read.md`: keeps all eleven points, written for its only reader, `/close-branch`.

## Evidence

Two phases on two apps, three builds each per version: a 193-word page in place of the three rule files had 6 serious causes against 12, and cost 9% less. A narrow pass. An earlier page failed on two other phases.

## Result

The builder reads about 580 words less per session.

## Watch

-

## Back-out

Revert the commit.
