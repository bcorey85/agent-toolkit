---
type: "Change"
change_type: "changed"
title: "Ten rules found twice by /reflect have one home each"
description: "Ten rules that lanes merged since v1.15.0 stated or coded more than once now have one home; one behavior changes, the stop file that a review-run resume reads."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T08:54:15-06:00"}
seq: 5
origin: "session-report"
kind: "user-rule"
components: ["skill/review-run", "skill/review-findings", "skill/close-branch", "skill/adr", "script/adr-flow", "script/stop-file-names", "script/close-state", "script/source-paths", "script/base-environment", "script/failure-classes", "script/git-discipline-gate", "script/land-lane-calls"]
evidence: ["ten /reflect violations logged 2026-12-23 on five merged branches"]
watches: []
test: ""
asked: "2026-12-23T14:50:37Z: the user approved fixing all ten open /reflect violations, after a report that listed each one with its fix"
proof: ["2026-12-23: five subagents each followed the new skill text in a throwaway repo and stopped before the review loop: a fresh /review beside a paused /code phase moved its two old files and left review-loop.md and stop.md; a findings= start moved seeded-loop.md and review-stop.md; an inline close loop moved close-review-loop.md and named it in its recap line; a resume of a pending ask moved nothing and picked review-stop.md, and with close_check=true saved in the state it picked close-review-stop.md. No Write was refused."]
queue: ["1013"]
---

## Change

- `claude/.claude/skills/_shared/fork-runner.md` states when and where `write_stop.py --start` runs. `claude/.claude/skills/review-run/SKILL.md`, `claude/.claude/skills/review-findings/SKILL.md` and `claude/.claude/skills/close-branch/SKILL.md` keep their file names and what they do with the `moved` line.
- The resume step of review-run picks its stop file by the rule that the start uses.
- `lib/stop_file_names.py` pairs each run file with its moved-aside name in one dict.
- `lib/plan_file_names.py` holds the decision-record folder. `lib/close_state.py` and `adr_flow.py` read it there.
- `lib/source_paths.py` has one `is_environment_folder`, beside the folder names, which the close, the comparison guards and the worktree setup call.
- `lib/close_state.py` has one named check for a path inside the task folder.
- `task_dir_delete.py` checks committed and unchanged through one function, and its own command runner is gone: it and `adr_flow.py` use the shared runners.
- `failure_classes.add_class` returns an `ApprovedClass` with `is_new`.
- `gates/git_discipline_gate.py` points to `lib/land_lane_calls.py` for the accepted landing forms.
- `tests/scripts/adr_flow_test_support.py` copies `script_utils.py` once. The Owners list in `claude/.claude/scripts/CLAUDE.md` names the new owners.

## Evidence

/reflect on the lanes merged since v1.15.0 found each of these.

## Result

Exit codes, refusals and JSON stay the same. One behavior changes: a review-run resume of a run with `close_check=true` saved in its state reads `close-review-stop.md`. Before, it read `review-stop.md` unless `state=` named `close-review-loop.md`. The proof shows that the skills still reach the moved rule.

## Watch

-

## Back-out

Revert this change.
