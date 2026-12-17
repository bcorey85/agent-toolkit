---
type: "Change"
change_type: "fixed"
title: "Honor the plan ADR decision at close cleanup"
description: "Write an explicit ADR decision during spec finalization and always use guarded plan cleanup before saving done."
generated: {"by": "claude-code/gpt-6.3-astra", "at": "2026-12-16T23:02:07-06:00"}
seq: 8
origin: "user"
asked: "2026-12-17: The user ruled that close-branch runs one full review and then reports done, reviews later corrections as addenda, never nags about credit on push or PR creation, follows the plan ADR: yes|no decision and always deletes the plan folder."
kind: "procedure-rule"
components: ["skill/eng-spec", "skill/adr", "skill/close-branch", "script/adr-flow", "script/close-state", "script/local-check"]
evidence: ["procedure run"]
watches: []
proof: ["Draft linked-worktree run `/tmp/close772-proof.log`: ADR yes refused done with the plan directory present and again with an uncommitted ADR; it accepted committed cleanup. Plan ADR no also refused a remaining folder. No-plan runs used both linked repository defaults. Standalone ADR safety tests passed.", "Disposable checkout run `/tmp/close-step3-walk.log`: no-change preflight passed without a pre-commit runner. With the plan removed and the checkout clean, done refused the missing required ADR both with and without an explicit ADR path; cleanup stayed pending.", "Round-one draft /tmp/buro772-round1-walk.log: the linked checkout needed an exact task path; a disposable checkout exercised no plan, clean exact-folder deletion with prior-work, plan.md source selection, and invalid/duplicate ADR metadata refusals. Scoped ADR tests proved invalid drafts preserve the folder and valid drafts permit guarded cleanup.", "Final draft `/tmp/buro772-final-smoke.log` left unrelated candidates untouched on confirmed no-task cleanup and verified close and standalone prep name their respective finish verbs."]
queue: "772"
---

## Change

Resolve the repo default from the main checkout name and record it in the plan, allowing an explicit plan decision. The finalization instructions in `claude/.claude/skills/eng-spec/phases/6-finalize.md` and the template in `claude/.claude/skills/eng-spec/templates/spec-template.md` record this decision. The cleanup instructions in `claude/.claude/skills/close-branch/SKILL.md` and `claude/.claude/skills/adr/SKILL.md` honor it: if yes, validate the draft before guarded deletion; if no, still run guarded deletion. The done command checks the plan is gone and the required ADR is committed. Standalone ADR options do not change.

In `claude/.claude/skills/adr/SKILL.md`, only an exact first argument token `close` selects close mode; `close-credit-1217` stays standalone. In `claude/.claude/scripts/lib/local_check.py`, `Full suite: CI` and `ADR default: no` share one boolean repo-entry lookup without changing their matching or polarity.

`claude/.claude/scripts/lib/close_state.py` resolves the exact task and does not search for another task at done. `claude/.claude/skills/close-branch/SKILL.md` uses `--no-task` only after the resolver finds no match and the caller confirms no associated task; it leaves unrelated files alone. Its `check-plan` command runs from `claude/.claude/skills/eng-spec/phases/6-finalize.md` just after writing the explicit ADR line. `claude/.claude/skills/adr/scripts/adr_flow.py` reads the selected close plan, flattens the close ADR slug, names `finish-close` in close prep output, and permits generated `prior-work.md` only in the guarded close routes. `claude/.claude/skills/adr/SKILL.md` retries refused paths with the exact folder; `claude/.claude/skills/close-branch/SKILL.md` uses the separate guarded route when ADR is no. `claude/.claude/scripts/tools/resolve-task-dir.sh` and `README.md` no longer describe plan retention or publication as part of close.

## Evidence

Draft linked-worktree run `/tmp/close772-proof.log`: ADR yes refused done with the plan directory present and again with an uncommitted ADR; it accepted committed cleanup. Plan ADR no also refused a remaining folder. No-plan runs used both linked repository defaults. Standalone ADR safety tests passed.

Disposable checkout run `/tmp/close-step3-walk.log`: no-change preflight passed without a pre-commit runner. With the plan removed and the checkout clean, done refused the missing required ADR both with and without an explicit ADR path; cleanup stayed pending.

Round one: in the linked checkout the unmatched `close-credit-1217` folder stopped implicit selection and passed explicit resolution and metadata validation (one real plan parsed of one collected). `/tmp/buro772-round1-walk.log` shows no-plan defaults, valid and invalid plan headers, flat close slug and `plan.md` source, and only the exact selected folder deleted while another survived. `test_adr_flow.py` refused an invalid close ADR without deleting the plan, then accepted the valid retry with `prior-work.md`.

Final draft smoke `/tmp/buro772-final-smoke.log` accepted `--no-task` only with no match and no explicit source, left the unrelated README and task untouched, and confirmed that close prep names `finish-close` while standalone prep still names `finish`.

## Result

Local done always confirms cleanup and follows the plan’s ADR decision or the repo default.

## Watch

-

## Back-out

Revert the change with its linked procedures and tests.
