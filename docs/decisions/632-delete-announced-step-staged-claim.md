# 632: Delete turn-end rule 2 and the staged-claim check

- **Status**: Accepted
- **Ticket**: bcorey85/agent-evals#632
- **PR**: [agent-toolkit#16](https://github.com/bcorey85/agent-toolkit/pull/16)
- **Date**: 2026-12-13
- **Reversibility**: two-way door — reverting the deletion commit restores both checks and their tests

## TL;DR

The turn-end gate no longer blocks a final message that announces a step (rule 2) or claims files are staged. On this machine, 3 of 28 rule-2 blocks and 0 of 2 staged-claim blocks since #207 were real. The user ruled both checks deleted rather than patched again.

## Problem

Rule 2 (`announced_step.py`) blocked a turn whose last message said the session would do a step it had not started. It had five fix items (#112, #207, #77, #436, #515) and about 22 commits since October, each one exempting another wording. The work logs do not record Stop blocks, so the count came from this machine's transcripts since #207 landed (2026-12-07 14:29Z).

- **Rule 2**: 28 blocks, 3 real (11%). 17 of the false ones were "I'm writing the report now" inside a message that was the report. 6 waited on another party, 1 was a choice not to act and 1 was a classification. They cost 25 extra turns and 21.6k output tokens.
- **Staged claim**: 2 blocks, both false. The message said "everything staged except X", and that was true.

## Decision

Delete both checks from `claude/.claude/scripts/gates/turn_end_gate.py`, the `announced_step.py` module, and the helpers only they used (`message_text.without_draft_blocks`, `script_text.closed_fence_indexes`). Also delete the tests, fixtures and replay-corpus rows whose only subject was the deleted code. Rule 1 (permission question), `overload_retry`, `fork_review` and `fork_close_pass` stay unchanged, and rule 1 keeps the ID `[turn-end rule 1]`.

The user knowingly overrode the toolkit's work-log evidence rule for these two cuts, because the work logs cannot show Stop blocks.

## Alternatives rejected

- **Narrow rule 2 again** (pass a promise whose trigger is another party's later event, the first #632 ruling). It would fix 6 of the 25 false blocks. The other 19 have different causes, and five earlier narrowings had not stopped the drift.
- **Delete the whole turn-end gate.** The same count showed rule 1 right 8 of 15 times and `fork_review` right 19 of 28 times (forks stopping while their coder still ran), so both still save turns.

## Assumptions

- Valid while the 3 real rule-2 catches stay rare. They were a session ending on a step it could start: revisit if a stalled main-session turn, with no promised step started, shows up in transcripts again.
- The counts are from one machine and one week, and the real-or-false labels are one session's reading of each message. Revisit if work-machine Stop blocks become countable.

## Watch out for

- Nothing now checks a "files are staged" claim against the index. A wrong claim reaches the user unchecked.
- Rule 1 still has false blocks (6 of 15 in the window, including two that pushed a session to edit the glossary against a repo rule). This decision does not touch it.
- `lib/turn_end_state.py` keeps `work_pending` and `bash_commands`, because agent-evals `stop_idle_orchestrator.py` reads them. They no longer serve this gate.
- `gates/staged_claim_gate.py` is the old file name of the whole gate, not the deleted check. Do not delete it as a leftover.
