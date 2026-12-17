---
type: "Change"
change_type: "fixed"
title: "Honor the plan ADR decision at close cleanup"
description: "Write an explicit ADR decision during spec finalization and always use guarded plan cleanup before saving done."
generated: {"by": "claude-code/gpt-6.3-astra", "at": "2026-12-16T23:02:07-06:00"}
seq: 8
origin: "user"
kind: "procedure-rule"
components: ["skill/eng-spec", "skill/adr", "skill/close-branch", "script/adr-flow", "script/close-state", "script/local-check"]
evidence: ["procedure run"]
watches: []
proof: ["Draft linked-worktree run `/tmp/close772-proof.log`: ADR yes refused done with the plan directory present and again with an uncommitted ADR; it accepted committed cleanup. Plan ADR no also refused a remaining folder. No-plan runs used both linked repository defaults. Standalone ADR safety tests passed.", "Disposable checkout run `/tmp/close-step3-walk.log`: no-change preflight passed without a pre-commit runner. With the plan removed and the checkout clean, done refused the missing required ADR both with and without an explicit ADR path; cleanup stayed pending."]
queue: "772"
---

## Change

Resolve the repo default from the main checkout name and record it in the plan, allowing an explicit plan decision. The finalization instructions in `claude/.claude/skills/eng-spec/phases/6-finalize.md` and the template in `claude/.claude/skills/eng-spec/templates/spec-template.md` record this decision. The cleanup instructions in `claude/.claude/skills/close-branch/SKILL.md` and `claude/.claude/skills/adr/SKILL.md` honor it: if yes, validate the draft before guarded deletion; if no, still run guarded deletion. The done command checks the plan is gone and the required ADR is committed. Standalone ADR options do not change.

In `claude/.claude/skills/adr/SKILL.md`, only an exact first argument token `close` selects close mode; `close-credit-1217` stays standalone. In `claude/.claude/scripts/lib/local_check.py`, `Full suite: CI` and `ADR default: no` share one boolean repo-entry lookup without changing their matching or polarity.

## Evidence

Draft linked-worktree run `/tmp/close772-proof.log`: ADR yes refused done with the plan directory present and again with an uncommitted ADR; it accepted committed cleanup. Plan ADR no also refused a remaining folder. No-plan runs used both linked repository defaults. Standalone ADR safety tests passed.

Disposable checkout run `/tmp/close-step3-walk.log`: no-change preflight passed without a pre-commit runner. With the plan removed and the checkout clean, done refused the missing required ADR both with and without an explicit ADR path; cleanup stayed pending.

## Result

Local done always confirms cleanup and follows the plan’s ADR decision or the repo default.

## Watch

-

## Back-out

Revert the change with its linked procedures and tests.
