#!/usr/bin/env python3
"""The turn-end gate: runs every Stop and SubagentStop check over one TurnEndState (lib/turn_end_state.py).
On Stop only, block a main-session message that ends on a permission question for a reversible step
(permission_question.py), and a main-session turn that ends with a /code run dead on a server error and neither
a retry wait started nor the run restarted (overload_retry.py); send every reason that holds. On SubagentStop
only, block a code-fork that dispatched a coder for a phase and ran no review of it and shows neither a
finished review nor an incomplete stop (fork_review.py), and a code-fork whose coder ticked a close pass with
no /close-branch call in the run or with a counted criteria box open (fork_close_pass.py).

A second stop in a row passes (stop_hook_active), so a stuck session cannot spin. A Stop block also carries the
reply in `systemMessage` (stop_block.py); a SubagentStop block does not. Fails open: any error exits 0 with a line
on stderr. A crash in one check skips only that check; the other checks' reasons still go out.
"""

import json
import os
import sys

sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "lib")]
import fork_close_pass
import fork_review
import overload_retry
import permission_question
import stop_block
import turn_end_state


def guarded(name, check, *args):
    """check(*args), or None when it raises. Fails open per check: a crash in one stop check is reported on stderr
    and the other checks' reasons still go out."""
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
    if hook.get("stop_hook_active"):
        return
    state = turn_end_state.read_state(hook.get("transcript_path"))
    message = hook.get("last_assistant_message") or ""

    reasons = []
    is_main_session = hook.get("hook_event_name") == "Stop"
    if is_main_session:
        # Keep the rule ID stable in transcript block reasons.
        cwd = hook.get("cwd") or os.getcwd()
        reason = guarded("permission_question", permission_question_reason, message, state, cwd)
        if reason:
            reasons.append(f"[turn-end rule 1] {reason}")
        retry = guarded("overload_retry", overload_retry.retry_reason, state)
        reasons.append(retry)
    if hook.get("hook_event_name") == "SubagentStop":
        reasons.append(guarded("fork_review", fork_review.missing_review_reason, hook))
        reasons.append(guarded("fork_close_pass", fork_close_pass.close_pass_reason, hook))

    line = stop_block.block_line(reasons, message, show_reply=is_main_session)
    if line is not None:
        print(line)


if __name__ == "__main__":
    if not os.environ.get("CLAUDE_SKIP_HOOKS"):
        try:
            main()
        except Exception as error:
            print(f"turn-end-gate: skipped: {type(error).__name__}: {error}", file=sys.stderr)
