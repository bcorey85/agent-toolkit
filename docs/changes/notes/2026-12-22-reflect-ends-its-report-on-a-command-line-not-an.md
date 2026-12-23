---
type: "Change"
change_type: "changed"
title: "Reflect ends its report on a command line, not an offer"
description: "The /reflect report ends on a To fix these line with the ids, and a finding with nothing left to change stays open without a question."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T20:34:52-06:00"}
seq: 10
origin: "hillclimb"
kind: "procedure-rule"
components: ["skill/reflect", "skill/review-findings"]
evidence: ["transcript read"]
watches: []
proof: ["2026-12-22: a subagent wrote the report from the new skill text for two logged violations; it ended on `To fix these: /review findings= <id>` with the one id that had a fix, and said the other stays open"]
unmeasured: "One dry run; no work-log metric reads how a reflect report ends. No run of /review findings= on a bare id was made."
---

## Change

Step 6 of `/reflect` told the session to end by offering a hand-off, which the turn-end gate blocks. It now ends on a command line. `/review findings=` takes a bare violation id and reads its file, line and text from `reflect_rows.py list`.

Rule files: `claude/.claude/skills/reflect/SKILL.md`, `claude/.claude/skills/review-findings/SKILL.md`.

## Evidence

Seen in one user session of 2026-12-22, read by /hillclimb.

## Result

The report ends on a statement, so the gate has nothing to block.

## Watch

-

## Back-out

Revert this commit.
