#!/usr/bin/env python3
"""PreToolUse hook on Skill: block a `code` run on a checkout another live session holds.

The checkout is the plan's, else the one the call starts in. A subagent's call is exempt.

Fail-open: any error exits 0 with no decision and names the gate on stderr, because a false block stops a start.
"""

import json
import os
import sys

_SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(_SCRIPT_DIR), "lib")]
import gate_refusal
import script_utils
from code_fork_runs import is_code_skill, parse_launch_args
from plan_format import repo_root_for_plan
from session_registry import checkout_holder_refusal


def code_dispatch_block_reason(event):
    """Return the checkout-holder block for this Skill call, or None."""
    if os.environ.get("CLAUDE_SKIP_HOOKS"):
        return None
    if event.get("tool_name") != "Skill" or event.get("agent_id"):
        return None
    tool_input = event.get("tool_input") or {}
    if not is_code_skill(tool_input.get("skill")):
        return None
    cwd = event.get("cwd")
    plan = parse_launch_args(tool_input.get("args"), cwd)
    repo = repo_root_for_plan(plan) if plan and os.path.isfile(plan) else None
    if repo is None and cwd:
        repo = script_utils.repo_root(cwd)
    if repo is None:
        return None
    return checkout_holder_refusal(repo, event.get("session_id"), "code_launch_gate")


def main():
    try:
        event = json.loads(sys.stdin.read())
        reason = code_dispatch_block_reason(event)
        if reason:
            gate_refusal.emit_decision("deny", reason)
    except Exception as error:  # fail-open: a gate bug never blocks a start
        sys.stderr.write(f"code_launch_gate: {type(error).__name__}: {error}\n")
    sys.exit(0)


if __name__ == "__main__":
    main()
