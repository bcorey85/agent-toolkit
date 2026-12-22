---
type: "Change"
change_type: "added"
title: "Save answered /cc questions to a private learning log with spaced repetition"
description: "Answered /cc questions are distilled into language/framework concepts and appended to a private XDG JSONL learning log via learning_log.py, which provides weekly digests and SM-2 spaced-repetition self-quiz commands."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-21T21:58:37-06:00"}
seq: 10
origin: "user"
kind: "user-rule"
components: ["skill/cc"]
evidence: ["user request", "tests"]
watches: []
asked: "2026-12-20: the user asked to keep answered /cc questions in a private concept-only learning log with a weekly digest and spaced-repetition scheduling, with scope ruled 2026-12-21"
unmeasured: "Private local learning log and CLI with no work-log metric"
queue: "880"
---

## Change

- `claude/.claude/scripts/tools/learning_log.py`: standalone stdlib CLI storing entries in `${XDG_DATA_HOME:-$HOME/.local/share}/cc-learning/log.jsonl` (`CC_LEARNING_LOG` override) with no repo/file/line/branch fields; provides `add`, `digest`, `due`, `grade`, and interactive `quiz` (SM-2 scheduling).
- `claude/.claude/skills/cc/SKILL.md`: Step 5a distills each answered question (including hybrid change+question items) to a pure language/framework concept with no work code, paths, symbols, or project details and calls `learning_log.py add`; Step 7 reports how many were saved.
- `tests/scripts/test_learning_log.py`: covers deduplication and project-field omission, weekly digest grouping, SM-2 grading, and early-quit quiz persistence.

## Evidence

User request (#880, 2026-12-20) and user scope ruling (2026-12-21): keep `add`/`digest`/`due`/`quiz`/`grade`, omit Anki export, and keep `/cc` saving-only without `+digest`/`+quiz` modifiers.

## Result

Answered `/cc` questions persist in a private concept-only log outside any repo, with weekly digest and SM-2 self-quiz review.

## Watch

-

## Back-out

Delete `claude/.claude/scripts/tools/learning_log.py` and `tests/scripts/test_learning_log.py`, and revert `claude/.claude/skills/cc/SKILL.md`.
