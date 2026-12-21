---
type: "Change"
change_type: "fixed"
title: "Check commands take the env words of the declared quality check"
description: "Targeted checks, the coder gate and the full check get the NAME=value words that lead any && step of the repo's declared quality check."
generated: {"by": "claude-code/claude-opus-5-5", "at": "2026-12-21T09:00:49-06:00"}
seq: 4
origin: "bench"
kind: "fix"
components: ["skill/code", "skill/review"]
evidence: ["bench"]
watches: []
test: "tests/scripts/test_targeted_review_check.py::TargetedReviewCheckTest.test_env_words_of_the_declared_quality_check_reach_the_targeted_test_command"
queue: "902"
asked: "2026-12-21: the user asked for #902 fixed after the v1.11.0 bench cell hit it"
---

## Change

lib/gate_env.py reads the literal NAME=value words that start each && step of the declared quality check (CLAUDE.local.md entry, else the CLAUDE.md line) and merges them under the personal gate-env.json entry and the plan's words, which still win for the same name. Every caller of repo_check_env gets them: the targeted check, the coder gate, the criteria dry run and the full check, where steps without a prefix now see the variables too. The && step splitter moved from expected_red.py to bash_ast.py so the three readers share one copy. Base-failure rows recorded under the old environment run once more because the environment digest changes.

## Evidence

bench: a Django repo whose quality check runs INVENTREE_PLUGINS_ENABLED=true ... manage.py test got 11 errors under the targeted check and 0 under its own check, so no phase receipt could form.

## Result

A targeted test command that needs a variable only the declared quality check sets now passes with no gate-env.json entry.

## Watch

-

## Back-out

Drop declared_check_env from repo_gate_env's merge.
