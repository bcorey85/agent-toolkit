---
type: "Change"
change_type: "fixed"
title: "Turn-end rule 1 detects exempt tracker, worktree and live-session asks from one table"
description: "Turn-end rule 1 now shares one EXEMPT_ASKS table between its detector and block message, and lets through tracker ticket edits, broader worktree creation asks, and closing another live session holding the checkout."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-19T17:14:18-06:00"}
seq: 4
origin: "work-count"
kind: "fix"
components: ["script/turn-end-gate", "script/permission-question"]
evidence: ["reproduction"]
watches: []
test: "tests/scripts/test_permission_question.py::PermissionQuestionOutwardTest"
queue: "814"
---

## Change

Replaced the monolithic `OUTWARD_STEP` regex and separate hardcoded `REASON` list in `gates/permission_question.py` with one `EXEMPT_ASKS` table that holds each exemption's label and detector predicate, generating `REASON` directly from it so the block message and detector stay in sync. Detection was chosen over an explicit reply marker because a self-certified marker lets a model bypass rule 1 on local reversible asks and still blocks the first ask without always-loaded prompt instructions.

Expanded detection within three existing exemption classes:
- Tracker writes: added `update`, `change`, `modify`, `rewrite`, `close`, and `reopen`, allowed tracker fields (`description`, `title`, `status`, `ACs`, etc.), `#<n>`, and ticket keys after tracker nouns, and matched `<field> of/on/for <ticket/issue/PR/MR/#n>`, while keeping local modifier phrases (`issue template`, `ticket parser`, `PR check`) blocked.
- Worktree creation: allowed up to 3 qualifier words (including `dedicated`, `clean`, `isolated`, `linked`, `sibling`, `feature`) and additional trailing clauses (`from`, `on`, `off`, `at`, `with`, `instead`, `first`, `before`, `here`, `named`, `called`, `and`, `or`), while keeping existing-worktree and file/feature mentions blocked.
- Another live session or process: added closing/ending/stopping/killing another live/Claude/active/holding session, apostrophe words (`other session's process`), and `PID <n>`, while keeping local DB/HTTP/test sessions and test runners blocked.

## Evidence

All 15 new exempt-ask cases in `tests/scripts/test_permission_question.py` were blocked by `HEAD`'s `permission_question.py` before the fix and pass after; all local reversible controls still block.

## Result

Turn-end rule 1 no longer forces re-sends on exempt tracker-ticket, worktree, and live-session asks, and its block message matches its detector's exempt list.

## Watch

Watch for any false passes on local session or ticket-related code edits.

## Back-out

Revert the `permission_question.py` and `test_permission_question.py` changes.
