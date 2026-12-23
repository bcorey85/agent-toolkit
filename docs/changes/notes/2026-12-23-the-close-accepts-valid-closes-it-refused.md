---
type: "Change"
change_type: "fixed"
title: "The close accepts valid closes it refused"
description: "/close-branch accepts five kinds of valid close it refused, and its recap names what nobody checked and every extra file it deletes."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T01:45:23-06:00"}
seq: 1
origin: "session-report"
kind: "procedure-rule"
components: ["skill/close-branch", "shared/review-loop", "agent/plan-verifier", "skill/adr", "script/close-state", "script/adr-flow", "script/verifier-rows", "script/plan-criteria"]
evidence: ["issue #994"]
watches: []
asked: "2026-12-22T17:11:40Z: the user approved the write gate passing a rewrite of only the Comments section of an existing 00-ticket.md"
proof: ["2026-12-23: the /close-branch run on fix/994-valid-closes-refused, base 58d612d7. In Step 4 the plan-verifier, on the new wording, gave 11 rows, and `verifier_rows.py record` printed 3 of them as `unchecked`. One is AC11, the GitHub `script-tests` run with its macOS job: `CI checks this after the push; it is not met yet`. In the same reply it gave AC6 the verdict partial, a real gap, and record counted that as 1 gap."]
queue: "994"
---

## Change

1. `claude/.claude/agents/plan-verifier.md` gives an item that only a person or CI can check the verdict `needs-manual`, with who checks it and why the verifier could not. `verifier_rows.py record` refuses such a row with no evidence and prints the kept ones as `unchecked`. `claude/.claude/skills/_shared/review-loop.md` carries them to the recap of `claude/.claude/skills/close-branch/SKILL.md`, which lists them as not checked here, never as passed.
2. `plan_criteria.py` reads criteria and odd criteria headings only before the ticket's `## Comments` section. It reads the whole ticket when no criteria heading stands before the comments.
3. `close_state.py done --adr` accepts a decision record that did not change in the close when the branch itself wrote it before the review. `adr_flow.py prep-close` names that record in place of a collision, `claude/.claude/skills/adr/SKILL.md` uses it as the draft, and an untracked ticket copy, `00-ticket.md`, no longer blocks `finish-close`. For a record the branch wrote, commit order counts only the decision log, `03-decisions.md`.
4. `close_state.py resolve-task` and `prepare-cleanup` return `extra_files`. `finish-close` and `cleanup-close` delete an extra file only when `--extra-file` names it, it sits at the top level, and it is committed and identical to HEAD. The recap names each one before the delete.
5. `close_state.py done` accepts a plain `.md` file added under `docs/`, outside `docs/decisions/`, when its content is that of a file deleted with the plan folder. Any other move after the review needs a new review, because reviewers do not read the plan folder. Step 1 lists the extra files, so one can be moved to any place before the review.

## Evidence

issue #994

## Result

Each valid case passes and its nearest bad case is still refused, in `repro.py` on the merged tree:

| Refusal | Passes now | Still refused |
| --- | --- | --- |
| 1 | A CI-only item: PASS, 0 gaps, 1 `unchecked` row | A missing item, or a CI item reported as a failed check: NEEDS CHANGES, 1 gap |
| 2 | `## Acceptance run` in a comment: PASS | The same heading in the ticket body: exit 2. A body criterion with no verdict: 1 gap |
| 3 | A record the branch wrote and had reviewed | A record of an older branch; a second record nobody reviewed; a decision-log commit newer than the record; a tracked ticket with uncommitted edits |
| 4 | A committed notes file named with `--extra-file`; an untracked ticket copy | An untracked notes file; a named file with uncommitted edits |
| 5 | A notes file moved unchanged to `docs/` | A notes file changed on the way; a code change beside it |

The delete checks of `adr_flow.py` moved unchanged to `task_dir_delete.py`, since the file was over the 800-line limit. Its tests moved with them: 121 names before and after.

The write gate `fork_write_scope.py` shares the parser of fix 2. Of 9 ticket rewrites, one verdict changed: a `### Acceptance run` heading in a comment now passes, which the user's approval above covers. A rewrite that changes the body, a criterion or a `Source:` line stays refused. Limit: a rewrite that puts a line starting with `## ` in a comment is still refused too.

The verifier wording was run directly on one fixture with four criteria (claude-sonnet-5-6; truth: C1 done, C2 done, C3 missing, C4 partial). All 7 runs:

| Wording | Prompt hash | C1 | C2 | C3 | C4 | Cost |
| --- | --- | --- | --- | --- | --- | --- |
| Old 1 | 1fdb6d4b00 | done | partial | missing | partial | $0.0627 |
| Old 2 | 1fdb6d4b00 | done | partial | missing | partial | $0.0417 |
| Old 3 | 1fdb6d4b00 | done | done | missing | partial | $0.0333 |
| Draft 1 | 2244ae00b3 | done | partial | missing | partial | $0.0626 |
| Final 2 | 7c7318bb3e | done | done | missing | partial | $0.0868 |
| Final 3 | 7c7318bb3e | done | done | missing | partial | $0.0807 |
| Final 4 | 7c7318bb3e | done | done | missing | partial | $0.0697 |

The draft had one ambiguous sentence, so its run was replaced: 3 runs per arm, about $0.44 in all. The runs show only that no real gap was relabelled `needs-manual`. They do not measure how often the verifier picks that verdict correctly. The close run in `proof` is one case where it did, for a CI-only item. The transcripts do not show the system prompt, so the evidence that each arm loaded its own file is the hash of the prompt the runner passed.

## Watch

-

## Back-out

Revert this change. The close then refuses the five cases again, and no saved state needs a repair.
