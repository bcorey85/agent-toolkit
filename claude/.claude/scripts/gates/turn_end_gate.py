#!/usr/bin/env python3
"""The turn-end gate, a Stop hook: blocks a main-session message that ends on a permission question for a reversible
step (permission_question.py), judged over one TurnEndState (lib/turn_end_state.py).

A second stop in a row passes (stop_hook_active), so a stuck session cannot spin. The block also carries the reply in
`systemMessage` (stop_block.py). Fails open: any error exits 0 with a line on stderr, and a crash in a check skips
only that check.
"""

import json
import os
import sys

sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "lib")]
import permission_question
import stop_block
import turn_end_state


def guarded(name, check, *args):
    """check(*args), or None when it raises. Fails open per check: a crash is reported on stderr with its name."""
    try:
        return check(*args)
    except Exception as error:
        print(f"turn-end-gate: {name} skipped: {type(error).__name__}: {error}", file=sys.stderr)
        return None


def permission_question_reason(message, state, cwd):
    """The permission-question reason for a message that ends on an offer the user did not ask for, or None."""
    if not permission_question.closing_permission_question(message, cwd):
        return None
    # The prompt is read only for a message that ends on an offer; no readable prompt judges the message alone.
    prompt = state.latest_prompt
    if prompt is not None and permission_question.asks_a_question(prompt):
        return None
    return permission_question.REASON


def main():
    hook = json.load(sys.stdin)
    # Sessions started before the code-fork checks went still run this on SubagentStop. Drop it in the next release.
    if hook.get("hook_event_name") != "Stop":
        return
    if hook.get("stop_hook_active"):
        return
    state = turn_end_state.read_state(hook.get("transcript_path"))
    message = hook.get("last_assistant_message") or ""

    cwd = hook.get("cwd") or os.getcwd()
    reason = guarded("permission_question", permission_question_reason, message, state, cwd)
    if reason is None:
        return

    # Keep the rule ID stable in transcript block reasons.
    print(stop_block.block_line(f"[turn-end rule 1] {reason}", message))


if __name__ == "__main__":
    if not os.environ.get("CLAUDE_SKIP_HOOKS"):
        try:
            main()
        except Exception as error:
            print(f"turn-end-gate: skipped: {type(error).__name__}: {error}", file=sys.stderr)
