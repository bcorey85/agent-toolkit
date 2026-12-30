---
type: "Change"
change_type: "fixed"
title: "Four small repairs to skills a status line and a test"
description: "Four small repairs: the peer review logs its run without a refused command, the Antigravity status line reads the quota of its own model family, a process test waits for its child, and seven skills may call the Jira tools that they are told to call."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-29T23:22:38-06:00"}
seq: 15
origin: "session-report"
kind: "fix"
components: ["skill/peer-review", "skill/pull-ticket", "skill/eng-spec", "skill/triage", "skill/close-branch", "skill/review-run", "skill/review-findings"]
evidence: ["session-report"]
watches: []
test: "tests/scripts/test_gemini_statusline.py::GeminiStatuslineTest.test_the_weekly_reading_is_the_one_of_the_models_quota_bucket"
queue: ["1127", "1126", "1128"]
---

## Change

- `/peer-review` step 1 writes its two script paths as `~/.claude/…`. The Bash safety gate refused the quoted `$HOME` form.
- `gemini/.gemini/statusline.sh` reads `model.quota_bucket` in place of a test on the model's name.
- `test_process_group.py` waits for a line from its child before it reads the child's command line.
- `/pull-ticket`, `/eng-spec`, `/triage` and `/peer-review` list `getAccessibleAtlassianResources` in `allowed-tools`. `_shared/jira-ticket.md` tells them to call it. The tool only reads. `/close-branch`, `review-run` and `review-findings` follow that file too and listed no Jira tool: they now list this one and `getJiraIssue`.

## Evidence

Issues #1127, #1126 and #1128. The gate refused 6 of 6 forms of the snippet before and none after. Since Antigravity 1.6.4 the model id no longer starts with "Gemini", so a Gemini session showed and saved the reading of the other family. The process test failed twice in full runs with no change under it.

## Result

The status-line test fails on the old script (75 in place of 25) and passes on the new one. With no quota bucket the line shows no quota.

## Watch

-

## Back-out

Revert the commit.
