#!/usr/bin/env python3
"""PreToolUse hook for Bash: blocks a call when a rule in `../lib/bash_safety_rules.py` matches a program it runs.

The command is read through tree-sitter-bash (`../lib/bash_calls.py`), so a rule fires on the words of a real call and
never on text inside quotes, heredoc bodies or comments. A command the parser cannot read is blocked.

Gate pilot build 2 (`../lib/bash_gate_pilot.py`): under auto mode a moved rule writes a shadow row and does not block.
It blocks as before when the row cannot be written, when the off switch file exists, and, for a command rule, when a
deny entry it stands on is missing from the user's settings or the command runs another command handed to it. The
logs, the off switch and the settings live in the user's Claude home folder, not beside the toolkit code.
"""

import datetime
import json
import os
import pathlib
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / "lib")]
import import_guard

import_guard.guard("bash-safety-gate", __name__)
import bash_ast
import bash_calls
import bash_gate_pilot
import bash_safety_rules

HOOK = "bash-safety-gate"
UNREADABLE_MESSAGE = (
    "[unreadable] [threat:7] The Bash safety gate could not read this command ({reason}), so it is blocked. "
    "Write it as plain bash: put a long script or heredoc in a file and run the file."
)


def claude_home():
    return pathlib.Path.home() / ".claude"


def timestamp_now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def append_log_row(path, row):
    """Append one JSON row, non-ASCII text escaped; False when the file cannot be written."""
    try:
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row) + "\n")
    except (OSError, ValueError):
        return False
    return True


BLOCKED = []


def print_block(reason, command):
    """Print the one deny decision this run gives, then log it; a log that fails changes nothing."""
    if not BLOCKED:
        BLOCKED.append(reason)
        decision = {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }
        }
        print(json.dumps(decision), flush=True)
    row = {"ts": timestamp_now(), "hook": HOOK, "reason": reason, "value": command}
    append_log_row(claude_home() / "security-hook-block-log.jsonl", row)
    return 0


def record_pilot_pass(event, reason):
    """Log a moved rule's match under auto mode; False when it must block instead."""
    if (claude_home() / "security-pilot-off").exists():
        return False
    if event.get("permission_mode") != "auto":
        return False
    row = {
        "ts": timestamp_now(),
        "hook": HOOK,
        "reason": reason,
        "value": (event.get("tool_input") or {}).get("command") or "",
        "mode": event.get("permission_mode"),
        "session_id": event.get("session_id"),
        "tool_use_id": event.get("tool_use_id"),
        "transcript_path": event.get("transcript_path"),
        "agent_id": event.get("agent_id"),
    }
    return append_log_row(claude_home() / "security-hook-shadow-log.jsonl", row)


def deny_entries_hold():
    """True while ~/.claude/settings.json holds every permissions.deny entry the command rules stand on."""
    try:
        settings = json.loads((claude_home() / "settings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    permissions = settings.get("permissions") if isinstance(settings, dict) else None
    have = permissions.get("deny") if isinstance(permissions, dict) else None
    if not isinstance(have, list):
        return False
    return all(entry in have for entry in bash_gate_pilot.PERMISSION_DENY_ENTRIES)


def record_pilot_pass_for_rule(rule, calls, reading, event):
    if rule.rule_id not in bash_gate_pilot.MOVED_RULES:
        return False
    stands_on_deny_entries = rule.rule_id in bash_gate_pilot.COMMAND_RULES
    if stands_on_deny_entries and not (bash_gate_pilot.deny_entry_stands_in(calls, reading) and deny_entries_hold()):
        return False
    return record_pilot_pass(event, rule.message)


def judge(event):
    command = (event.get("tool_input") or {}).get("command") or ""
    if not command:
        return print_block("Could not parse command from hook input — denying for safety", "")
    bash_ast.start_command(command)
    reading = bash_calls.read_calls(command)
    if reading.unreadable:
        return print_block(UNREADABLE_MESSAGE.format(reason=reading.unreadable), command)
    for rule, calls in bash_safety_rules.matching_rules(reading):
        if record_pilot_pass_for_rule(rule, calls, reading, event):
            continue
        return print_block(rule.message, command)
    return 0


def main():
    if os.environ.get("CLAUDE_SKIP_HOOKS"):
        return 0
    try:
        event = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return print_block("Could not parse hook input — denying for safety", "")
    if not isinstance(event, dict):
        return print_block("Could not parse hook input — denying for safety", "")
    return judge(event)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print_block(
            f"bash-safety-gate encountered an unexpected error ({type(error).__name__}) — denying for safety", ""
        )
        sys.exit(0)
