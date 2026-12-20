---
type: "Change"
change_type: "changed"
title: "Eng-spec plan review finding rows send the reviewer's text"
description: "The first finding row of each plan-reviewer finding passes the finding's full text through a quoted heredoc on desc=-."
generated: {"by": "claude-code/claude-sonnet-5-5", "at": "2026-12-20T00:02:19-06:00"}
seq: 2
origin: "user"
kind: "procedure-rule"
components: ["skill/eng-spec"]
evidence: ["log-review-finding --check run"]
watches: []
asked: "2026-12-19: the user ruled that finding text travels to finding-text.jsonl from every first finding row, prose templates included."
proof: ["2026-12-20: the 6b-review call form from claude/.claude/skills/eng-spec/phases/6b-review.md, as written with its quoted heredoc, ran through the worktree's claude/.claude/skills/review/log-review-finding with --check in a scratch git repo with every row-file variable (FINDING_TEXT_FILE included) pointed at temp files; exit 0."]
---

## Change

`claude/.claude/skills/eng-spec/phases/6b-review.md` shows the first finding call as a fenced bash block that ends with `desc=- <<'DESC'`, then the finding's title, a blank line, the body exactly as the reviewer wrote it, then `DESC`. Ask-outcome, ruling and settlement calls stay as they were and pass no text.

The eng-spec word ceiling (spec-budget-gate, 8700) refused the longer call, so five phrases that restate another line or give a reason were cut from the same file. None changes a step: "One path is the plan itself: one dispatch at the whole file" (the line above already sends one dispatch per printed path), "Round 2 reads those files.", "(declined = considered-and-rejected for `## Approaches Considered and Not Taken`)" (Phase 6 step 16 owns that section), "— a stale pointer left by a repair returns as the next round's finding" (a reason), and "(repaired)".

## Evidence

The call form, as written, ran through `log-review-finding --check` in a scratch repo: exit 0, no row written.

## Result

The first row of each finding from this template sends the reviewer's full text, which the logger stores in finding-text.jsonl.

## Watch

-

## Back-out

Restore the earlier call form without the heredoc. Rows already written stay in the local file.
