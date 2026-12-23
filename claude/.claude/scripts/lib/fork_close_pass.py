"""fork_close_pass.py: whether a /code run ended on a close pass it ticked without running /close-branch, or with a
counted criteria box still open.

A tick is the code-fork's own `plan_edit.py tick <plan> <N>` call (read by lib/fork_review), or a coder's Edit, in a
transcript whose meta file names this code-fork as parent, whose old_string holds `[ ] Phase N` and whose new_string
holds `[x] Phase N`; either counts only on a file that is a plan now whose phase N is a close pass
(lib/close_pass_boxes) and is ticked now. A plan that is gone or a phase that is open now is no tick. The code-fork
review's record of the code-fork's own Skill calls decides whether /close-branch ran; a ticked close pass without a
/close-branch call in this fork is also accepted when the plan's git repo holds a matching `branch-exit` credit on the
live work tree (still checking open criteria boxes). A tick made by an earlier run is in no child of this code-fork,
so it is not judged. Keeps no state file.

Fails open: an unreadable transcript, meta file or plan, and a plan that does not parse, pass with a line on stderr
that names this check. Two callers, each beside fork_review.missing_review_reason: gates/turn_end_gate.py
(SubagentStop) and code/coder_gate.py `hook` (PreToolUse SubagentHandback). This module checks no event name."""

import os
import pathlib
import re
import sys
from typing import NamedTuple

import close_pass_boxes
import fork_review
import loop_transcript
import plan_format
import script_utils
from agent_names import FORK_AGENT_TYPE

OPEN_PHASE_BOX = re.compile(rf"\[ \] Phase ({plan_format.PHASE_ID})(?![A-Za-z0-9])")
TICKED_PHASE_BOX = re.compile(rf"\[[xX]\] Phase ({plan_format.PHASE_ID})(?![A-Za-z0-9])")

NOT_RUN_REASON = (
    "This /code run ticked the close pass of {plan} (Phase {number}) and never ran /close-branch. Run "
    "/close-branch to its end with the Skill tool, or dispatch a coder to set `- [ ] Phase {number}` "
    "back in {plan}."
)
OPEN_BOXES_REASON = (
    "This /code run ticked the close pass of {plan} (Phase {number}) with criteria boxes still "
    "open:\n{boxes}\nA coder ticks a box only when its command or record passed on this tree, and "
    "writes that evidence under the box. Those box edits are allowed in the coder call that answers "
    "this message. With no such evidence for a box, the coder sets `- [ ] Phase {number}` back "
    "instead. Never tick a box in order to pass."
)


class Tick(NamedTuple):
    plan: str
    number: str


def edit_ticks(tool_input):
    """The Ticks one Edit call makes: each phase number that old_string holds as `[ ] Phase N` and new_string holds
    as `[x] Phase N`, on the call's file_path."""
    plan = tool_input.get("file_path")
    old_text = tool_input.get("old_string")
    new_text = tool_input.get("new_string")
    if not isinstance(plan, str) or not isinstance(old_text, str) or not isinstance(new_text, str):
        return []

    opened = set(OPEN_PHASE_BOX.findall(old_text))
    ticked = set(TICKED_PHASE_BOX.findall(new_text))
    return [Tick(plan, number) for number in sorted(opened & ticked)]


def coder_ticks(coder_transcript):
    """The Ticks the coder's Edit calls make."""
    ticks = []
    for name, tool_input in loop_transcript.own_tool_calls(coder_transcript):
        if name == "Edit":
            ticks += edit_ticks(tool_input)
    return ticks


def note_unreadable_metas(fork_transcript):
    """A stderr line for each sibling subagent whose meta file is missing, unreadable or not a JSON object, whether
    or not its transcript is written. Such an agent is never read as a child of the fork."""
    folder = pathlib.Path(fork_transcript).parent
    transcript_pattern = script_utils.subagent_transcript_name("*")
    meta_pattern = script_utils.subagent_meta_name("*")
    fork_meta = pathlib.Path(fork_transcript).with_suffix(script_utils.SUBAGENT_META_SUFFIX)
    meta_files = {
        transcript.with_suffix(script_utils.SUBAGENT_META_SUFFIX) for transcript in folder.glob(transcript_pattern)
    }
    meta_files.update(folder.glob(meta_pattern))
    meta_files.discard(fork_meta)
    for meta_file in sorted(meta_files):
        problem = script_utils.json_object_problem(meta_file)
        if problem:
            print(f"fork-close-pass: skipped {meta_file}: {problem}", file=sys.stderr)


def child_coder_ticks(fork_transcript, fork_id):
    """The distinct Ticks of the coders whose meta file names the fork as parent, in the order read."""
    note_unreadable_metas(fork_transcript)
    ticks = {}
    child_ids = loop_transcript.children_named_by_meta(fork_transcript, fork_id, report_torn=False)
    for agent_id in child_ids:
        coder_transcript = script_utils.sibling_transcript_path(fork_transcript, agent_id)
        agent_type = loop_transcript.agent_meta(coder_transcript).get("agentType")
        if not isinstance(agent_type, str) or not script_utils.CODERS.match(agent_type):
            continue
        try:
            coder_found = coder_ticks(coder_transcript)
        except OSError as error:
            print(f"fork-close-pass: skipped, cannot read {coder_transcript}: {error}", file=sys.stderr)
            continue
        for tick in coder_found:
            ticks[tick] = None
    return list(ticks)


def _resolve_plan_file(plan_path, cwd=None):
    expanded = os.path.expanduser(plan_path)
    if isinstance(cwd, str) and cwd and not os.path.isabs(expanded):
        return plan_format.plan_file_of(pathlib.Path(cwd) / expanded)
    return plan_format.plan_file_of(expanded)


def ticked_close_passes(ticks, cwd=None):
    """(tick, plan_file, open boxes) for each tick whose plan holds that close-pass phase ticked now. A plan that is
    gone, unreadable or does not parse is named on stderr and left out."""
    found = []
    for tick in ticks:
        try:
            plan_file = _resolve_plan_file(tick.plan, cwd=cwd)
            plan_lines = plan_file.read_text(encoding="utf-8", errors="replace").splitlines()
            boxes = close_pass_boxes.open_boxes_of_ticked_phase(plan_lines, tick.number, name=tick.plan)
        except (OSError, plan_format.PlanFormatError) as error:
            print(f"fork-close-pass: skipped {tick.plan}: {type(error).__name__}: {error}", file=sys.stderr)
            continue
        if boxes is None:
            continue
        found.append((tick, plan_file, boxes))
    return found


def _has_prior_branch_exit_credit(plan_file):
    try:
        import review_credit

        repo = plan_format.repo_root_for_plan(plan_file)
        if repo is None:
            return False
        return review_credit.matching_branch_exit_credit(repo, target=None) is not None
    except Exception as error:
        print(
            f"fork-close-pass: credit check failed for {plan_file}: {type(error).__name__}: {error}",
            file=sys.stderr,
        )
        return False


def _uncovered_close_passes_reason(ticked):
    uncovered = [tick for tick, plan_file, _boxes in ticked if not _has_prior_branch_exit_credit(plan_file)]
    if not uncovered:
        return None
    return " ".join(NOT_RUN_REASON.format(plan=tick.plan, number=tick.number) for tick in uncovered)


def fork_ticks(review):
    """The Ticks of the code-fork's own plan_edit.py tick calls, as lib/fork_review read them."""
    return [Tick(tick.plan, tick.phase) for segment in review.segments for tick in segment.ticks if tick.phase]


def reason_for_run(fork_transcript, fork_id, review, cwd=None):
    """The reason text for the run, None when it holds none. `review` is lib/fork_review's read of the code-fork's own
    calls: its tick calls, and whether they include a Skill call of /close-branch."""
    ticks = dict.fromkeys(fork_ticks(review) + child_coder_ticks(fork_transcript, fork_id))
    ticked = ticked_close_passes(list(ticks), cwd=cwd)
    if not ticked:
        return None

    if not review.ran_close_branch:
        not_run = _uncovered_close_passes_reason(ticked)
        if not_run is not None:
            return not_run

    reasons = []
    for tick, _plan_file, boxes in ticked:
        if boxes:
            box_list = "\n".join(f"  {tick.plan}:{line} {text}" for line, text in boxes)
            reasons.append(OPEN_BOXES_REASON.format(plan=tick.plan, number=tick.number, boxes=box_list))
    return " ".join(reasons) or None


def fork_id_of(hook, fork_transcript):
    """The fork's agent id: the event's, else the one in its transcript's file name."""
    agent_id = hook.get("agent_id")
    if isinstance(agent_id, str) and agent_id:
        return agent_id
    transcript_name = os.path.basename(fork_transcript)
    return script_utils.subagent_id_from_transcript_name(transcript_name)


def note_missing_transcript(hook):
    """A stderr line when the event names a code-fork whose transcript file is not there. Any other agent is passed
    over with no line."""
    if hook.get("agent_type") != FORK_AGENT_TYPE:
        return
    transcript_path = fork_review.transcript_path_of(hook)
    if transcript_path is None or os.path.isfile(transcript_path):
        return
    print(f"fork-close-pass: skipped, no transcript at {transcript_path}", file=sys.stderr)


def close_pass_reason(hook):
    """The reason text when the hook's agent is a /code run that ticked a close pass it did not run /close-branch for,
    or ticked with a counted box open, else None. It does not check the event name."""
    try:
        fork = fork_review.read_hook_fork(hook)
        if fork is None:
            note_missing_transcript(hook)
            return None
        if not fork.review.is_code_run:
            return None
        fork_id = fork_id_of(hook, fork.transcript_path)
        return reason_for_run(fork.transcript_path, fork_id, fork.review, cwd=hook.get("cwd"))
    except OSError as error:
        transcript_path = fork_review.transcript_path_of(hook)
        print(f"fork-close-pass: skipped, cannot read {transcript_path}: {error}", file=sys.stderr)
        return None
