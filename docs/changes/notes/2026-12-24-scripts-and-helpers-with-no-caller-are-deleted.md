---
type: "Change"
change_type: "removed"
title: "Scripts and helpers with no caller are deleted"
description: "Scripts and helpers with no caller are deleted, review-scope and the unreviewed-push check among them."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-24T09:13:37-06:00"}
seq: 6
origin: "user"
kind: "fix"
components: ["script/review-credit", "script/push-branch", "script/review-scope", "script/hook-input"]
evidence: ["census"]
watches: []
test: ""
---

## Change

- `review_credit.unreviewed_push` and the reader of the `Push without review` line in `CLAUDE.local.md` are deleted. The line has no effect, before or after this change.
- `review-scope`, `review-scope-check` and `log-perf-finding` are deleted. Their one outside user, `loopscript/loop_driver.py` in agent-evals, is retired. Commit 2e44ec5f still holds the three.
- `reply_json.py`, `plan_format.gate_env_words_in`, and the unused helpers in `hook_input.py`, `git_calls.py`, `git_subcommand_options.py`, `git_commit_calls.py` and `command_words.py` are deleted.
- `push_branch.py` keeps its JSON output, but the decision type behind it is a plain label, because no answer ever refused a push.
- Ten captured packets that no test read are deleted.
- `zsh/.zshenv` is deleted. dotfiles owns the installed file, and the test writes its own.

## Evidence

A whole-repo `/reflect` audit, then a search for each name over the toolkit, dotfiles and agent-evals. Three retired agent-evals rigs still name a deleted or changed file and would need an update before a rerun: `oneagent/rig/pins.json`, `loopcap/inputs/fixture.py` and `loopresp/inputs/control.py`. `hook_input.existing_session_scratchpad` stays, because a gate calls it.

## Result

17 affected test files pass. About 950 lines fewer.

## Watch

-

## Back-out

Revert the commit.
