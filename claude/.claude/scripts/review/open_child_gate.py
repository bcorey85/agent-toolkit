#!/usr/bin/env python3
"""open_child_gate.py — PreToolUse on SubagentHandback: a code-fork hands back only after the background agents it
dispatched have reported or ended.

Blocks a hand-back while a background dispatch has not reported back and its agent's own transcript does not show it
finished or dead (`loop_transcript.agent_finished`: its meta file says finished or it delivered a hand-back, the
finish test code_wait.py also applies), and tells the fork to stay active and wait with code_wait.py. A Skill call
whose result says `status: "forked"` and `background: true` starts such a child too, named by the `agentId` of that
result. The block is once per child agent.

Each block is kept in the handback store, so a child that never reports cannot trap its caller: a later hand-back
passes. Every other agent type passes, and so does a hand-back with no open child.

Hook JSON on stdin; a deny decision JSON on stdout; exit 0. Any parse failure passes (fail open) and says why on
stderr: this gate adds a check, it must never stop an agent on its own error. A child dispatched in the foreground has
no dispatch notice, so it is never counted.
"""

import json
import os
import pathlib
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent / folder) for folder in (".", "../lib")]
import handback_store
import hook_input
import loop_transcript
import script_utils
from agent_names import FORK_AGENT_TYPE

BLOCKED_KIND = "open_child_denied"

CODE_FORK_BLOCK_REASON = (
    "A child run you started is still running ({children}). Do not hand back and do not end your turn: you stay "
    "active. For each child named by an agent id, run `python3 ~/.claude/scripts/code/code_wait.py agent <agentId>` "
    "with the Bash timeout at 600000, again while it prints `Still working`; a `toolu_` id has no agent id, so wait "
    "for its completion notice. Then go on with the step that waits on its report: after /code's phase coder, that "
    "is step 4's hand-back gate (`coder_gate.py finish`), then the review loop. After the wait, write your stop file "
    "again before you hand back: a waited-on /review findings= run writes a newer stop file of its own."
)


def live_children(transcript):
    """The ids of the background dispatches, and of the background forked runs a Skill call started, that have not
    reported back and whose agent's own transcript does not show it finished or dead: the agent id, or the dispatch's
    tool_use_id when its result names none."""
    children = []
    for launch_id in transcript.open_launches():
        agent_id = transcript.launched_agent(launch_id)
        if not agent_id:
            children.append(launch_id)
            continue
        child_transcript = script_utils.sibling_transcript_path(transcript.path, agent_id)
        if not loop_transcript.agent_finished(child_transcript):
            children.append(agent_id)
    for agent_id in transcript.open_skill_forks():
        child_transcript = script_utils.sibling_transcript_path(transcript.path, agent_id)
        if not loop_transcript.agent_finished(child_transcript):
            children.append(agent_id)
    return children


def code_fork_block_reason_once(hook, transcript):
    children = live_children(transcript)
    if not children:
        return None

    # Once per child: a child that never ends must not trap the fork. Without a session id the block cannot be
    # remembered, so the call passes.
    session_id, agent_id = hook.get("session_id"), hook.get("agent_id") or "unknown"
    if not session_id:
        return None
    blocked_rows = handback_store.session_rows(session_id, BLOCKED_KIND, agent_id)
    blocked = {child for row in blocked_rows for child in row.get("children", [])}
    unblocked = [child for child in children if child not in blocked]
    if not unblocked:
        return None

    handback_store.record(session_id, BLOCKED_KIND, agent_id=agent_id, children=unblocked)
    return CODE_FORK_BLOCK_REASON.format(children=", ".join(children))


def block_reason_once(hook):
    """The block reason when the hook is a code-fork's hand-back with a child still open, else None."""
    if hook.get("agent_type") != FORK_AGENT_TYPE:
        return None
    transcript = loop_transcript.LoopTranscript(script_utils.agent_transcript_path(hook))
    return code_fork_block_reason_once(hook, transcript)


def main():
    if os.environ.get("CLAUDE_SKIP_HOOKS"):
        return
    hook = json.load(sys.stdin)
    reason = block_reason_once(hook)
    if reason:
        hook_input.emit_decision("deny", reason)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # fail open, visibly
        print(f"open-child-gate: skipped, {type(e).__name__}: {e}", file=sys.stderr)
