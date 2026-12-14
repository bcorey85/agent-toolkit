---
type: "Change"
change_type: "changed"
title: "The repo README becomes the toolkit guide"
description: "The repo README now holds the toolkit guide from claude/.claude/README.md, plus install, updating and how the toolkit evolves; the evaluation and improvement-loop pages move here from dotfiles."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-13T18:10:15-06:00"}
seq: 12
origin: "user"
kind: "user-rule"
components: ["method/toolkit-readme"]
evidence: ["user rule"]
watches: []
test: ""
asked: "2026-12-13: the user said the agent-toolkit README was poor, asked to use the one from the claude folder instead, and asked whether it should explain the relation to agent-evals and how the toolkit evolves with tests and benches."
proof: ["2026-12-13: every relative link in README.md and docs/improvement-loop.md resolves to a tracked file in the branch."]
---

## Change

`README.md` replaces the extraction notes with the guide that lived in `claude/.claude/README.md` (telemetry, the ticket lifecycle), plus what each folder holds, install with dotfiles or standalone, weekly release tags, how the toolkit evolves through `agent-evals`, and how to work on it. `claude/.claude/README.md` now points at it. `docs/agent-evals.md` and `docs/improvement-loop.md` come over from dotfiles at `bbdbe1d13`, where the claude README linked them; the loop page drops its dotfiles references, the missing `/prune` skill and links to untracked built pages.

## Evidence

The old README described the extraction, not the toolkit. The claude README linked two pages that #139 left in dotfiles, so both links were dead in this repo.

## Result

Docs only. No prompt, script or setting changes behavior.

## Watch

None.

## Back-out

Revert the commit.
