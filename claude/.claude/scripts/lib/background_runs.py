"""background_runs.py: whether a background Bash run that a transcript started is still going, and the command that
started it. Not a hook itself."""

import loop_transcript
import script_utils
import transcript_lines


def running_command(transcript_path, task_id):
    """The command of the Bash call that started the background run `task_id`, or None when the transcript shows no
    such start, or shows the run's exit notification or a TaskStop of it. A Monitor event notification carries no
    status and is no exit. Raises OSError when the transcript cannot be read."""
    launch_id = None
    with transcript_lines.mapped_file(transcript_path) as mapped:
        for found in transcript_lines.records_forward(mapped, task_id.encode()):
            record = found.record
            if _reports_exit(record, task_id):
                return None
            if not script_utils.makes_own_calls(record):
                continue
            if _stops(record, task_id):
                return None
            launch_id = launch_id or _launch_call_id(record, task_id)
        if launch_id is None:
            return None
        return _bash_command(mapped, launch_id)


def _reports_exit(record, task_id):
    carrier = loop_transcript.notification_carrier(record)
    if record.get("type") == "queue-operation":
        carrier += str(record.get("content") or "")
    notifications = loop_transcript.task_notifications(carrier)
    return any(notified_id == task_id and "<status>" in body for notified_id, body in notifications)


def _stops(record, task_id):
    calls = script_utils.record_tool_calls(record)
    return any(name == "TaskStop" and tool_input.get("task_id") == task_id for name, tool_input in calls)


def _launch_call_id(record, task_id):
    if loop_transcript.background_task_id(record) != task_id:
        return None
    results = script_utils.record_blocks(record, "tool_result")
    return next((block.get("tool_use_id") for block in results), None)


def _bash_command(mapped, call_id):
    for found in transcript_lines.records_forward(mapped, call_id.encode()):
        if not script_utils.makes_own_calls(found.record):
            continue
        for block in script_utils.record_blocks(found.record, "tool_use"):
            if block.get("id") == call_id and block.get("name") == "Bash":
                return block["input"]["command"]
    return None
