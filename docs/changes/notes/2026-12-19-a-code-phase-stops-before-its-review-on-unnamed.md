---
type: "Change"
change_type: "fixed"
title: "A /code phase stops before its review on unnamed dependency or many unnamed files"
description: "A /code phase stops before its review when it changed an unnamed dependency file or more than 20 unnamed tracked files."
generated: {"by": "claude-code/claude-sonnet-5-5", "at": "2026-12-19T17:37:37-06:00"}
seq: 4
origin: "work-count"
kind: "fix"
components: ["skill/code", "script/phase-scope"]
evidence: ["census"]
watches: []
test: "tests/scripts/test_phase_scope.py::PhaseScopeTest.test_an_unnamed_lockfile_refuses_the_phase_and_is_the_only_file_listed"
queue: "810"
---

## Change

`claude/.claude/skills/code/SKILL.md` step 4c runs the new `phase_scope.py` after the hand-back gate and before the review. It lists the tracked files that changed since the phase started and that no phase so far names, the files under a folder a phase names and the plan's own folder excepted. It refuses the phase when one is a dependency manifest or lockfile, or when more than 20 are unnamed; otherwise the files go to the review and the stop as a note. Nothing is reverted. A formatter that rewrites unnamed files, a lockfile among them, now stops the phase whatever command the coder ran. Covered by `tests/scripts/test_phase_scope.py`.

## Evidence

census: swept the 120 newest real phase commits of two repos with the new allowed set. Parsed 43 of 109 in the dotfiles repo and 43 of 51 in the agent-evals repo; the most unnamed files in one phase was 13 in the dotfiles repo and 12 in the agent-evals repo, and no phase changed an unnamed dependency file, so the limit of 20 refuses none of them.

## Result

The #810 scenario stops before the review: an unnamed lockfile alone refuses the phase, and so do 21 unnamed data files. Phases that name their files, files dirty before the run and unchanged since, and untracked files are never listed.

## Watch

-

## Back-out

Remove the step from `claude/.claude/skills/code/SKILL.md` step 4c and delete `phase_scope.py`.
