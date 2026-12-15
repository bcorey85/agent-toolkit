"""fork_review.py: whether a code-fork that dispatched a coder for a phase finished that phase's review, or stopped
before the phase ended with an explicit incomplete stop.

`missing_review_reason` returns REASON with what is missing, or None; `review_gaps` returns the list of what is
missing. `missing_stop_reason_for_hook` returns what a reviewed run still owes: a saved report in its stop file.
A phase counts as reviewed on a finished review or an incomplete stop, read from the code-fork's own
transcript (`lib/fork_review_transcript.py`, over `lib/fork_review_commands.py`); the last phase's work tree is read
too. A shell-expanded base comes from the verified targeted receipt of the call, not from a shell parser placeholder.
It fails open on the transcript: one that is missing, unreadable or another agent's is never judged. It fails closed
on a call of phase_start.py, plan_edit.py or full_check.py that cannot be read as bash: the phase is not reviewed.
gates/turn_end_gate.py (SubagentStop) and code/coder_gate.py `hook` (SubagentHandback) call `missing_review_reason`,
and neither checks the event name here; gates/fork_stop_check.py (SubagentStop, matcher code-fork) calls
`missing_stop_reason_for_hook`."""

import os
import pathlib
import sys
from typing import NamedTuple

import close_pass_boxes
import full_check_receipt
import loop_transcript
import plan_format
import reviewed_tree
import script_utils
import source_paths
from agent_names import FORK_AGENT_TYPE
from code_run_names import REVIEW_RUNS_LINE as REVIEW_RUNS_LINE
from fork_review_commands import RUNTIME_VALUE
from fork_review_commands import starts_review as starts_review
from fork_review_transcript import (
    ForkReview,
    after,
    driver_reviewed,
    incomplete_stop_saved,
    last_phase_check,
    loop_finished,
    phase_ticks,
    read_fork_review,
    segment_reviewed,
)
from stop_file_names import STOP_FILE
from transcript_time import epoch_of_timestamp

REASON = (
    "This /code run dispatched a coder for a phase and shows neither a finished review of it nor an incomplete "
    "stop. Finish step 4 of the /code skill: the review loop in `~/.claude/skills/_shared/review-loop.md`, then "
    "step e's change-file check and tick. If the run must stop before the phase ends, write an incomplete stop "
    f"to `<run folder>/{STOP_FILE}` with the Write tool: what stopped and why, then its `To go on:` line. A "
    "phase-complete stop does not count without that review."
)


class HookFork(NamedTuple):
    transcript_path: str
    review: ForkReview


# Per transcript path: the ForkReview read, or the OSError the read raised.
HOOK_FORK_READS = {}


def checked_plan(segment, repo, check):
    """Expected plan from the phase's tick, plus any conflict with the targeted call or phase start."""
    if segment.phase is None:
        if check.plan is not None or check.phase is not None:
            return None, "the targeted check names a plan or phase in a planless run"
        return None, None
    tick = phase_ticks(segment)[-1]
    try:
        plan = phase_plan_file(repo, tick.plan)
        started_plan = phase_plan_file(repo, segment.plan)
    except (OSError, plan_format.PlanFormatError) as error:
        return None, f"the phase plan cannot be resolved: {error}"
    if segment.plan and plan != started_plan:
        return None, "the tick names a different plan from the phase start"
    if check.plan is None and check.phase is None and ticked_close_pass(tick):
        # plan_edit's successful Close tick already required current branch-exit review credit.
        return None, None
    if not check.plan or not check.phase:
        return None, "the targeted check omits the plan or phase"
    if RUNTIME_VALUE not in check.phase and check.phase != segment.phase:
        return None, "the targeted check names a different phase"
    if RUNTIME_VALUE not in check.plan and check.plan != plan:
        return None, "the targeted check names a different plan"
    return plan, None


def phase_plan_file(repo, plan):
    if not plan or RUNTIME_VALUE in plan:
        return None
    path = pathlib.Path(repo) / plan
    return str(plan_format.plan_file_of(path).resolve())


def ticked_close_pass(tick):
    plan = plan_format.plan_file_of(tick.plan)
    try:
        lines = plan.read_text(encoding="utf-8").splitlines()
        boxes = close_pass_boxes.open_boxes_of_ticked_phase(lines, tick.phase, name=tick.plan)
    except (OSError, plan_format.PlanFormatError) as error:
        print(f"fork-review: cannot read the close pass in {tick.plan}: {error}", file=sys.stderr)
        return False
    return boxes is not None


def phase_base(repo, segment, check):
    """Use HEAD without a targeted check; otherwise verify a receipt against a concrete base or use its runtime base."""
    if check is None:
        base = full_check_receipt.resolve_check_base(repo, "HEAD")
        return base, None if base else "the phase base HEAD names no commit"
    if not check.repo or RUNTIME_VALUE in check.repo or script_utils.repo_root(check.repo) != repo:
        return None, "the targeted check does not name the phase's git work tree"
    if not check.base:
        return None, "the targeted check does not name a phase base"

    symbolic = RUNTIME_VALUE in check.base
    base = None if symbolic else full_check_receipt.resolve_check_base(repo, check.base)
    if not symbolic and not base:
        return None, f"the phase base {check.base} names no commit"
    plan, problem = checked_plan(segment, repo, check)
    if problem:
        return None, problem
    phase = segment.phase if check.phase is not None else None
    return receipt_base(repo, check, plan, phase, base)


def receipt_base(repo, check, plan, phase, expected_base):
    log = check.log if check.log and RUNTIME_VALUE not in check.log else None
    if not isinstance(check.started, str) or not isinstance(check.finished, str):
        return None, "the targeted check needs call and result timestamps to verify its receipt; rerun the check"
    try:
        started = epoch_of_timestamp(check.started)
        finished = epoch_of_timestamp(check.finished)
    except ValueError as error:
        return None, f"cannot place the targeted check in the transcript: {error}"
    scope = full_check_receipt.TargetedCallScope(plan, phase, started, finished, expected_base, log)
    base = full_check_receipt.base_from_targeted_call(repo, scope)
    if not base:
        return None, "no matching finished targeted check covers the work tree as it stands"
    return base, None


def empty_diff(repo, base):
    """Whether the work tree of `repo` holds no change against `base`; None when it cannot be read."""
    try:
        fingerprint = reviewed_tree.tree_fingerprint(repo, base=base)
    except (reviewed_tree.TreeFingerprintError, OSError):
        return None
    return fingerprint == reviewed_tree.NO_CHANGE_FINGERPRINT


def transcript_gaps(segment, repo):
    """What the transcript leaves out of the phase's end: the tick of a planned phase, or for a planless phase with a
    diff, the targeted check and change-file check."""
    if after(segment.pending_check_lines, segment.coder_line):
        return ["a targeted check after the coder has no completion result"]
    check = last_phase_check(segment)
    if check and check.failed:
        return ["the latest targeted check after the coder failed; rerun it before handback"]
    if segment.phase is not None:
        if phase_ticks(segment):
            return []
        return [f"no `plan_edit.py tick` of Phase {segment.phase} came after the coder"]
    if loop_finished(segment) or (repo and check is None and empty_diff(repo, "HEAD")):
        return []
    return ["no targeted check followed by a passing phase_change_file.py came after the coder"]


def plan_gaps(segment):
    plan = phase_ticks(segment)[-1].plan
    try:
        ticked = plan_format.phase_is_done(plan, segment.phase)
    except (OSError, plan_format.PlanFormatError) as error:
        return [f"the plan {plan} cannot be read: {error}"]
    return [] if ticked else [f"the plan {plan} does not mark Phase {segment.phase} done"]


def last_segment_gaps(segment):
    """What keeps the last phase from counting as reviewed; empty when it is reviewed."""
    if segment.coder_line is None:
        return []
    if after(segment.unread_call_lines, segment.coder_line):
        return [
            "a call of phase_start.py, plan_edit.py or full_check.py after the coder cannot be read as bash, so "
            "the phase's end is unknown"
        ]
    if incomplete_stop_saved(segment) or driver_reviewed(segment):
        return []
    repo = script_utils.repo_root(segment.repo) if segment.repo else None
    gaps = transcript_gaps(segment, repo)
    if gaps:
        return gaps
    if repo is None:
        return ["the folder the phase ran in is no git work tree, so the phase's end cannot be read"]

    check = last_phase_check(segment)
    base, problem = phase_base(repo, segment, check)
    if problem:
        return [problem]
    if segment.phase is not None and (gaps := plan_gaps(segment)):
        return gaps
    tests = source_paths.changed_test_paths(repo, base)
    if tests is None:
        return [f"the changed tests against {base} cannot be listed"]
    if tests and not after(segment.test_report_lines, segment.coder_line):
        return [f"tests changed ({', '.join(tests[:3])}) and no test-reviewer report came back after the coder"]
    return []


def review_gaps(fork_review):
    """What keeps the code-fork's phases from counting as reviewed; empty when every phase is."""
    *earlier, last = fork_review.segments
    if not all(segment_reviewed(segment) for segment in earlier):
        return ["an earlier phase of this run has no review after its coder"]
    return last_segment_gaps(last)


def transcript_path_of(hook):
    """The code-fork's transcript path from the event, None when the event names no way to find it."""
    names_agent_path = hook.get("agent_transcript_path")
    names_session_path = hook.get("transcript_path") and hook.get("agent_id")
    if not names_agent_path and not names_session_path:
        return None
    return script_utils.agent_transcript_path(hook)


def code_fork_transcript(hook):
    """The transcript path of the hook's agent when it is a code-fork and the file exists, else None."""
    transcript_path = transcript_path_of(hook)
    if transcript_path is None or not os.path.isfile(transcript_path):
        return None

    agent_type = hook.get("agent_type") or loop_transcript.agent_meta(transcript_path).get("agentType")
    if agent_type != FORK_AGENT_TYPE:
        return None
    return transcript_path


def read_hook_fork(hook):
    """The HookFork of the hook's agent when it is a code-fork whose transcript exists, else None. The transcript is
    read once per process: a read that raised OSError raises the same error on each later call."""
    transcript_path = code_fork_transcript(hook)
    if transcript_path is None:
        return None

    if transcript_path not in HOOK_FORK_READS:
        try:
            HOOK_FORK_READS[transcript_path] = read_fork_review(transcript_path)
        except OSError as error:
            HOOK_FORK_READS[transcript_path] = error
    result = HOOK_FORK_READS[transcript_path]
    if isinstance(result, OSError):
        raise result
    return HookFork(transcript_path, result)


def missing_stop_reason(segment):
    """A review can finish without saving the report that /code resume will need."""
    if not segment.started:
        return None
    saved = segment.stop
    if saved and saved.text.strip():
        stop = pathlib.Path(saved.path)
        try:
            if stop.read_text().strip() == saved.text.strip():
                return None
        except (OSError, UnicodeError) as error:
            return f"Cannot read this run's {stop}: {error}. Restore the current report before handing back."
    return (
        "Save this run's report with Write to <run folder>/stop.md before handing back. "
        "Keep pending decisions and the resume line. Do not repeat the work or reuse the previous stop."
    )


def code_run_fork(hook):
    """The HookFork of the hook's agent when it is a code-fork running /code, else None; an unreadable transcript is
    reported on stderr and judged as none."""
    try:
        fork = read_hook_fork(hook)
    except OSError as error:
        print(f"fork-review: cannot read {transcript_path_of(hook)}: {error}", file=sys.stderr)
        return None
    if fork is None or not fork.review.is_code_run:
        return None
    return fork


def missing_review_reason(hook):
    """What this /code fork still owes for its phases: a finished review or an explicit incomplete stop, or None.
    Both handback hooks call this; neither can attest to delivery outside the fork."""
    fork = code_run_fork(hook)
    if fork is None:
        return None
    gaps = review_gaps(fork.review)
    if gaps:
        return f"{REASON} Missing: {'; '.join(gaps)}."
    return None


def missing_stop_reason_for_hook(hook):
    """The missing_stop_reason of a /code fork's last segment, or None. None too while review gaps remain: the
    turn-end gate blocks that stop for review first."""
    fork = code_run_fork(hook)
    if fork is None:
        return None
    if review_gaps(fork.review):
        return None
    return missing_stop_reason(fork.review.segments[-1])
