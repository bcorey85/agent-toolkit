---
type: "Change"
change_type: "fixed"
title: "agent-model-guard checks user agent pin when project agent lacks model"
description: "agent-model-guard checks the user agent file when a repo ships a model-less agent of the same name."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-13T20:16:39-06:00"}
seq: 15
origin: "bench"
kind: "fix"
components: ["script/agent-model-guard"]
evidence: ["incident"]
watches: []
test: "tests/scripts/test_agent_model_guard.py::AgentModelGuardTest.test_unpinned_project_agent_file_does_not_shadow_pinned_home_agent"
queue: "570"
---

## Change

`agent-model-guard.sh` checks both `${CLAUDE_PROJECT_DIR}/.claude/agents/<name>.md` and `${HOME}/.claude/agents/<name>.md` for a `model:` frontmatter pin instead of stopping at a model-less project agent file.

## Evidence

incident

## Result

Dispatching a pinned user reviewer in a repo that ships a model-less agent of the same name passes the guard.

## Watch

-

## Back-out

Revert the loop in `claude/.claude/scripts/agent-model-guard.sh`.
