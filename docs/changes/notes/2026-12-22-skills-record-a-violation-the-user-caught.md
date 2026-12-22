---
type: "Change"
change_type: "added"
title: "Skills record a violation the user caught"
description: "/reflect, /cc and /escape say when a session records an engineering violation the user caught."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-22T08:24:22-06:00"}
seq: 4
origin: "session-report"
kind: "procedure-rule"
components: ["skill/reflect", "skill/cc", "skill/escape"]
evidence: ["user report"]
watches: []
proof: ["2026-12-22: a subagent followed the three skill texts in a throwaway repo with scratch row files; its output shows reflect_rows.py catch run once per scenario, the printed id passed on as reflect_id in /cc, one sighting for the declined violation, and counts still at 1 run and 1.00 per run"]
unmeasured: "no work-log metric reads reflect rows"
queue: "952"
---

## Change

`/reflect` (`claude/.claude/skills/reflect/SKILL.md`) step 6 records a violation the user names with `reflect_rows.py catch`, never with `log`. `/cc` (`claude/.claude/skills/cc/SKILL.md`) records one when a change comment is about how the code is written and the code breaks a sentence of ENGINEERING.md, and passes the printed id on as `reflect_id`, so the fix loop closes it. `/escape` (`claude/.claude/skills/escape/SKILL.md`) step 4 does the same for a defect reported outside those two. `/reflect` and `/cc` also say that a decline sends its own sighting.

## Evidence

user report

## Result

In the proof run each skill's step ran as written and no user catch moved the run count. The `/escape` run also recorded a plain bug as a violation, so its step now covers only how the code is written. In a second run with the narrowed step, a wrong-result defect recorded nothing, and a naming complaint reached `list` and recorded nothing, because a declined violation already covered it.

## Watch

-

## Back-out

Revert this change. The `catch` command stays usable by hand.
