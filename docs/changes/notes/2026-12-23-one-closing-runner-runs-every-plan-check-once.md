---
type: "Change"
change_type: "changed"
title: "The close records each plan command once and the AC checker judges its log"
description: "A script runs each plan command once per code state and stores facts; the AC checker gives every plan item a verdict with the log line that shows it."
generated: {"by": "claude-code/claude-opus-5-6", "at": "2026-12-23T16:06:13-06:00"}
seq: 8
origin: "user"
kind: "fix"
components: ["shared/review-loop", "agent/plan-verifier", "script/close-commands", "script/criteria-dry-run", "skill/close-branch"]
evidence: ["procedure-run", "user-rule", "unproven"]
proof: ["2026-12-23-the-thin-close-caught-all-six-planted-faults-and", "2026-12-24-the-thin-close-settles-more-acs-on-a-real-branch"]
watches: []
asked: "2026-12-24T10:19:00-06:00: the user ruled that #1015 may land despite the HOLD on skill/close-branch from finding 2026-12-24-the-thin-close-settles-more-acs-on-a-real-branch, once its final review and CI pass; at 09:28 the user ruled that #1015 may land with AC14 not shown, and despite the HOLD on agent/plan-verifier from finding 2026-12-24-the-thin-close-settles-more-acs-on-a-real-branch and the HOLD on agent/spec-criteria from finding 2026-10-09-critrun-dropped-at-smoke (relayed by the orchestrating session)"
unmeasured: "The two proof findings cover only plan-verifier.md, review-loop.md and ac-proof.md, one session a side. Nothing tested the new text of close-branch and review-run, and no full close reached the final tests. No rule-meter run: the lane may not run a paid meter."
queue: "1015"
---

## Change

`close_commands.py run` runs each distinct command of a plan's Automated Verification items, or one it is handed, once per code state. It stores the command, exit code, log, tree, base, times, and whether it finished or timed out. It no longer decides what a command is or what its output means. A plan tick, a note or a commit of the same content keeps the records. Starting a command again voids its old record.

The plan-verifier runs none of these commands. It reads each log and records a verdict per item with `close_commands.py verdict`, on exit 0 too, with the log line that shows it. An AC whose proof has not run yet is `waiting`: no gap and no pass. It stays waiting until a later report gives it `done` with evidence or a signed override. An item may cite the run of a wider command, or a recorded read of a GitHub job, when that log names its tests.

Credit and cleanup are refused on facts only: an item has no finished record on this code, no verdict on its newest run or a cited line that is not in that log, or it failed. A passed full check of the same command stands in for its run only when it ran in the same environment. The close's records, base runs included, leave out `COLUMNS`, `LINES` and the harness's rm-guard folder on `PATH` when they compare environments, unless the command names one. A failure stops blocking only when the newest base run at the same base commit shows the same one, or when a named person accepts it. When the base moves, the old base run no longer counts. Neither proves an AC, and `close_commands.py show` lists both as exceptions. It also lists each pass on a nonzero exit by run, under its own label, with the cited line and the reason, because such a pass can be real or wrong; the loop result and the recap repeat that list. A close that lacks only CI proof ends as `waiting_for_ci` and still hands back what the caller needs to publish.

The review loop settles known problems and the quick items before the full suite and the long items. That is a rule in the prompt, not a gate.

Gone from the close: the automatic comparison with the base and the rerun of failed tests (`run --on-base` runs a command on the base when asked), the shared run of overlapping Django commands, a person's `answer`, green CI as proof of a plan command, the zero-test refusal, `criteria_dry_run.py --scoped-only`, and test commands listed in a closing phase.

The rule files are `claude/.claude/skills/_shared/review-loop.md`, `claude/.claude/agents/plan-verifier.md`, `claude/.claude/skills/close-branch/SKILL.md`, `claude/.claude/skills/review-run/SKILL.md`.

## Evidence

The user ruled on 2026-12-23 (issue #1015) that scripts record facts and the model judges meaning, and dropped the first version of this change, which had grown a rule for each command shape.

In scratch repos, a plan with a shared unittest run, eight linters called by path and a Playwright wrapper needed ten runs for eleven items. A second run started nothing. Credit and cleanup were refused with no record, with exit 0 and no verdict, with a line that was not in the log, after a restart, after a code change, for a failure with a written reason alone, and while an AC waited. A plan with one wide test command and three narrow ones inside it started one command.

The two findings in `proof` are paid runs of the close's final checks, one session a side. Those sessions followed only `review-loop.md`, `plan-verifier.md` and `ac-proof.md`, so they prove nothing about the other rule files named above. On six planted faults (`fa22007a`) the new close and the old one each surfaced all six. On a real stopped branch (`c3db6751`) the new one agreed with the key on 31 of 32 ACs and the old one on 24, and both passed AC25, which is false.

A repeat of the new side on that branch, on a shared machine, took 92.0 min and 4.28 USD. Two scorers each found 31 of 32 again and no new blocker from this change. The old version took 55.0 min and 2.96 USD.

Limits of these runs: AC25 is passed falsely in all three runs on that branch, the old version's included. None of the 6 hidden leaks was named. Time saved cannot be put down to grouping alone.

## Result

No run shows that this close is faster. Not shown, accepted by the user: a close on the saved T15 tree that runs its final tests once (the done line of #1015). The scripts prove that each command ran on this code and that someone cited a real line. They do not prove that the verdict is right.

## Watch

A `pass` verdict on a log that shows no test ran, and a written reason that excuses a failure this branch caused.

## Back-out

Revert the commit.
