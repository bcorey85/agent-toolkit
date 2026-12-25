---
type: "Change"
change_type: "fixed"
title: "A session reads its running skill again after a compaction, so its rules are not lost"
description: "The SessionStart hook that loads the orchestration rules now also says, after a compaction only, to Read the running skill and the files it names again before the next step."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T13:20:00-06:00"}
seq: 6
origin: "session-report"
kind: "user-rule"
asked: "2026-12-24: the user accepted that 2.0.0 ships this always-loaded text without proof, and that work on the flow goes on after it"
components: ["skill/code", "skill/close-branch"]
evidence: ["user rule", "one build transcript"]
watches: []
unmeasured: "No on and off run of the new section exists."
queue: "6"
---

## Change

After a compaction, `emit_orchestration.py` adds one short section to the rules it already loads: the text of every loaded skill is gone, so Read a running skill's `SKILL.md` and each file it names before the next step. Startup, resume and agent seats are unchanged.

## Evidence

One nine-phase `/code` build compacted three times. CLAUDE.md and the orchestration rules came back each time; the skill text did not, and no summary carried its test rule. After the second compaction the build ran whole apps, ticked a phase before its last steps and skipped two of the phase-end scripts, all against rules it could no longer see. Work logs show 111 automatic compactions, so this is not one ticket's problem.

## Result

Not measured yet. The next paid builds show whether the session reads the skill again.

## Watch

-

## Back-out

Revert the commit.
