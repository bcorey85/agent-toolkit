#!/usr/bin/env python3
"""The code-fork stop-file gate: a SubagentStop hook (matcher code-fork) that blocks a /code fork whose review is
done but whose run folder holds no current stop report (fork_review.py `missing_stop_reason_for_hook`). It passes
when a review gap remains, because turn_end_gate.py blocks that stop first.

A second stop in a row passes (stop_hook_active), so a stuck session cannot spin. Fails open: any error exits 0
with a line on stderr naming this gate.
"""

import json
import os
import sys

sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "lib")]
import fork_review
import stop_block


def main():
    hook = json.load(sys.stdin)
    if hook.get("stop_hook_active"):
        return
    reason = fork_review.missing_stop_reason_for_hook(hook)
    if reason is None:
        return
    reply = hook.get("last_assistant_message") or ""
    line = stop_block.block_line([reason], reply, show_reply=False)
    if line is not None:
        print(line)


if __name__ == "__main__":
    if not os.environ.get("CLAUDE_SKIP_HOOKS"):
        try:
            main()
        except Exception as error:
            print(f"fork-stop-check: skipped: {type(error).__name__}: {error}", file=sys.stderr)
