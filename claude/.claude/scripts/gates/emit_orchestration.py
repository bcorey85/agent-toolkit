#!/usr/bin/env python3
"""SessionStart hook: inject ~/.claude/orchestration.md as additionalContext.

Main session only; emits nothing when the hook input has `agent_type` (an `--agent` seat), since the rules
tell it not to code. A readable file is emitted as pretty-printed JSON (two-space indent, as `jq -Rs`
printed it). After a compaction it also says to read a running skill again. A missing or
unreadable file emits a compact one-line warning. Always exits 0.
"""

import json
import os
import sys

_SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(_SCRIPT_DIR), "lib")]
import hook_input

MISSING_WARNING = (
    "WARNING: ~/.claude/orchestration.md is missing or unreadable. Delegation rules are NOT loaded "
    "this session. Tell the user before coding or dispatching any work."
)

# A compaction drops the text of every skill the session had loaded, and the summary does not carry its rules.
SKILL_TEXT_LOST = (
    "### After this compaction\n\n"
    "The text of every skill you had loaded is gone, and the summary does not replace it. If a skill is still running, "
    "such as `/code` or `/close-branch`, Read its `SKILL.md` and each file it tells you to Read, whole, before your "
    "next step. Do not work from memory of its rules."
)


def read_event():
    """The hook input as a dict, or {} when it cannot be read, so a main session still gets the rules."""
    try:
        event_text = hook_input.read_stdin_text()
    except OSError as error:
        hook_input.emit_stderr(f"{hook_input.hook_name()}: cannot read hook input ({error}); loading rules\n")
        return {}
    if not event_text:
        return {}

    try:
        event = json.loads(event_text)
    except ValueError as error:
        hook_input.emit_stderr(f"{hook_input.hook_name()}: cannot parse hook input ({error}); loading rules\n")
        return {}
    return event if isinstance(event, dict) else {}


def is_agent_seat(event):
    """True when the event has a non-empty string agent_type."""
    agent_type = event.get("agent_type")
    return isinstance(agent_type, str) and agent_type != ""


def main():
    event = read_event()
    if is_agent_seat(event):
        return 0

    path = os.path.join(os.environ.get("HOME", ""), ".claude", "orchestration.md")
    context = hook_input.read_file_text(path, errors="replace")

    if context is not None:
        if event.get("source") == "compact":
            context = f"{context.rstrip()}\n\n{SKILL_TEXT_LOST}\n"
        document = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": context}}
        encoded = json.dumps(document, indent=2, ensure_ascii=False)
    else:
        document = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": MISSING_WARNING}}
        encoded = json.dumps(document, separators=(",", ":"), ensure_ascii=False)
    sys.stdout.buffer.write((encoded.replace("\x7f", "\\u007f") + "\n").encode("utf-8", "replace"))
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
