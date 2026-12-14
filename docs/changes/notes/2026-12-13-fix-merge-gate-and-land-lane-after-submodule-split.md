---
type: "Change"
change_type: "fixed"
title: "Fix merge_gate and land_lane after submodule split, local suite lookup, PR head polling, and same-day settled rulings"
description: "Fix four landing-script defects: skip absent toolkit paths in dotfiles lanes, resolve local suite commands per repo (with --suite), poll GitHub PR headRefOid briefly after merging master, and compare same-day settled ruling timestamps against finding generated.at."
generated: {"by": "antigravity/gemini-4-neon", "at": "2026-12-13T21:41:39-06:00"}
seq: 18
origin: "session-report"
kind: "fix"
components: ["script/merge-gate", "script/land-lane"]
evidence: ["session-report"]
watches: []
test: "tests/scripts/test_land_lane_pr_and_suite.py::LandLanePrAndSuiteTest.test_polls_pr_head_after_merging_master_when_github_returns_pre_merge_oid_first"
queue: ["617", "618", "619", "622"]
---

## Change

- `claude/.claude/scripts/tools/merge_gate.py`: treat `github.com/bcorey85/dotfiles` like `agent-evals` when `claude/.claude/settings.json` and `docs/changes/` are absent after the submodule split, forward `--suite` to `land_lane.py`, and pass component and reason into `settled_ruling.records_ruling_after`.
- `claude/.claude/scripts/tools/land_lane.py`: resolve local suite commands per repo (`tests/run.sh`, else `bin/test_all.sh`, overridable via `--suite`), and poll `lookup_landing_pr` briefly in `wait_for_pr_head` when GitHub still returns the pre-push `headRefOid` after `land_lane` merges master and pushes.
- `claude/.claude/scripts/lib/settled_ruling.py`: allow optional timestamps in `asked` and compare same-day rulings against the blocking finding's `generated.at` (or accept a same-day `asked` that names the finding's stem).

## Evidence

session-report

## Result

Dotfiles lanes pass `excluded` and `kind-fields` without toolkit files; `--local-tests` runs `bin/test_all.sh` in `agent-evals` (or `--suite`); `land_lane` lands a lane behind master in one run; same-day user rulings with a later timestamp clear a HOLD or settled avoid.

## Watch

-

## Back-out

Revert the branch commit in `agent-toolkit`.
