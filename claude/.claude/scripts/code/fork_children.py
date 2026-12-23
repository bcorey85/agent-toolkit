#!/usr/bin/env python3
"""fork_children.py — the live children of a /code code-fork, and the PreToolUse hook that blocks a TaskStop of a
code-fork that still has some.

`fork_children.py <fork id>` prints one JSON object: the code-fork's id, the agent ids of the coders and reviewers it
started that have not finished or been stopped, and the dispatches whose result names no agent id yet. Exit 0 with the
report; exit 2 for a usage error, a missing transcript or an id that is not a code-fork.

`fork_children.py hook` reads a PreToolUse event on stdin. It blocks, once per code-fork and session, a TaskStop of a
code-fork that has a live child or an unresolved dispatch, and names them. Any other call passes. Any error passes and
says why on stderr (fail open): the cancel must never be blocked by a broken gate.
"""

import argparse
import json
import os
import pathlib
import sys

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(SCRIPTS_DIR / folder) for folder in ("lib", "review", "code")]

import code_wait
import handback_store
import hook_input
import loop_transcript
import open_child_gate
import script_utils
from agent_names import FORK_AGENT_TYPE

KIND_TASKSTOP_BLOCKED = "taskstop_children_denied"
HOOK_VERB = "hook"
BLOCK_REASON = (
    "code-fork {fork} has live children: {ids}. Run python3 {script} {fork}: TaskStop each agent id it "
    "names; for a dispatch with no agent id yet, rerun it once the dispatch result names one. "
    "Then TaskStop the code-fork."
)
UNRESOLVED_LAUNCH = "dispatch {launch} (no agent id yet)"


def is_live_agent(fork_transcript, agent_id):
    """False once the agent's meta file or transcript shows it finished, or its transcript shows it stopped."""
    transcript = script_utils.sibling_transcript_path(fork_transcript, agent_id)
    return not (loop_transcript.agent_finished(transcript) or loop_transcript.agent_interrupted(transcript))


def is_code_fork(transcript):
    """Whether the agent whose transcript this is was started as a code-fork."""
    return loop_transcript.agent_meta(transcript, report_torn=True).get("agentType") == FORK_AGENT_TYPE


def child_ids(fork_transcript, fork_id):
    """(sorted live child agent ids, sorted unresolved dispatch tool_use_ids) from both dispatch results and meta
    parent pointers, filtered through one liveness check."""
    launched = open_child_gate.live_children(loop_transcript.LoopTranscript(fork_transcript))
    unresolved = sorted(name for name in launched if not code_wait.AGENT_ID.fullmatch(name))
    candidates = {name for name in launched if code_wait.AGENT_ID.fullmatch(name)}
    candidates.update(loop_transcript.children_named_by_meta(fork_transcript, fork_id))
    live = sorted(agent_id for agent_id in candidates if is_live_agent(fork_transcript, agent_id))
    return live, unresolved


def hook_agent_transcript(hook, agent_id):
    """The transcript of agent `agent_id`: the one beside the hook event's session transcript when it exists, else the
    newest one under any session of the projects folder (None when there is none)."""
    session_transcript = hook.get("transcript_path")
    if isinstance(session_transcript, str) and session_transcript:
        sibling = pathlib.Path(script_utils.subagent_transcript_path(session_transcript, agent_id))
        if sibling.is_file():
            return sibling
    return code_wait.agent_transcript(agent_id)


def taskstop_block_reason(hook):
    """The block text when the hook is a TaskStop of a code-fork with a live child, not blocked before, else None."""
    if hook.get("tool_name") != "TaskStop":
        return None
    task_id = (hook.get("tool_input") or {}).get("task_id")
    if not isinstance(task_id, str) or not code_wait.AGENT_ID.fullmatch(task_id):
        return None

    transcript = hook_agent_transcript(hook, task_id)
    if transcript is None or not is_code_fork(transcript):
        return None
    children, unresolved = child_ids(transcript, task_id)
    if not (children or unresolved):
        return None

    session_id = hook.get("session_id")
    if not session_id or handback_store.was_recorded(session_id, task_id, KIND_TASKSTOP_BLOCKED):
        return None
    handback_store.record(
        session_id, KIND_TASKSTOP_BLOCKED, agent_id=task_id, children=children, unresolved_launches=unresolved
    )
    names = [*children, *(UNRESOLVED_LAUNCH.format(launch=launch) for launch in unresolved)]
    return BLOCK_REASON.format(fork=task_id, ids=", ".join(names), script=pathlib.Path(__file__).resolve())


def run_hook_verb():
    if os.environ.get("CLAUDE_SKIP_HOOKS"):
        return
    try:
        hook = json.load(sys.stdin)
        reason = taskstop_block_reason(hook)
    except Exception as error:  # fail open, visibly: a broken gate must not block the cancel
        print(f"fork-children-hook: skipped, {type(error).__name__}: {error}", file=sys.stderr)
        return
    if reason:
        hook_input.emit_decision("deny", reason)


def run_report(parser, fork_id):
    if not code_wait.AGENT_ID.fullmatch(fork_id):
        parser.error(f"{fork_id!r} is not an agent id: {code_wait.AGENT_ID_FORM}")
    transcript = code_wait.agent_transcript(fork_id)
    if transcript is None:
        parser.error(f"no transcript found for agent {fork_id}")
    if not is_code_fork(transcript):
        parser.error(f"agent {fork_id} is not a {FORK_AGENT_TYPE}")

    children, unresolved = child_ids(transcript, fork_id)
    print(json.dumps({"fork": fork_id, "children": children, "unresolved_launches": unresolved}))


def main():
    parser = argparse.ArgumentParser(description="Name a code-fork's live children.")
    parser.add_argument("target", help=f"`{HOOK_VERB}` (PreToolUse hook, event on stdin) or a code-fork's agent id")
    args = parser.parse_args()
    if args.target == HOOK_VERB:
        run_hook_verb()
        return
    run_report(parser, args.target)


if __name__ == "__main__":
    main()
