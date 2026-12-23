"""background_runs.py: whether a background Bash run that a transcript started is still going, and the command that
started it. Not a hook itself."""

import loop_transcript
import script_utils

LAUNCH_TEXT = "Command running in background with ID: "


def running_command(transcript_path, task_id):
    """The command of the Bash call that started the background run `task_id`, or None when the transcript shows no
    such start, or shows the run's exit notification or a TaskStop of it. A Monitor event notification carries no
    status and is no exit. Raises OSError when the transcript cannot be read."""
    launch_id = None
    for record in _records_holding(transcript_path, task_id):
        if _reports_exit(record, task_id):
            return None
        if not script_utils.makes_own_calls(record):
            continue
        if _stops(record, task_id):
            return None
        launch_id = launch_id or _launch_call_id(record, task_id)
    if launch_id is None:
        return None
    return _bash_command(transcript_path, launch_id)


def _records_holding(transcript_path, text):
    """The record of each transcript line that holds `text`. Other lines are not parsed."""
    with open(transcript_path, encoding="utf-8", errors="replace") as transcript:
        for line in transcript:
            if text not in line:
                continue
            record = script_utils.transcript_record(line)
            if record is not None:
                yield record


def _reports_exit(record, task_id):
    carrier = loop_transcript.notification_carrier(record)
    if record.get("type") == "queue-operation":
        carrier += str(record.get("content") or "")
    for notification in carrier.split("<task-notification>")[1:]:
        body = notification.split("</task-notification>")[0]
        if f"<task-id>{task_id}</task-id>" in body and "<status>" in body:
            return True
    return False


def _stops(record, task_id):
    calls = script_utils.record_tool_calls(record)
    return any(name == "TaskStop" and tool_input.get("task_id") == task_id for name, tool_input in calls)


def _launch_call_id(record, task_id):
    for block in script_utils.record_blocks(record, "tool_result"):
        result_text = loop_transcript.text_of(block.get("content"))
        if result_text.startswith(LAUNCH_TEXT + task_id):
            return block.get("tool_use_id")
    return None


def _bash_command(transcript_path, call_id):
    for record in _records_holding(transcript_path, call_id):
        if not script_utils.makes_own_calls(record):
            continue
        for block in script_utils.record_blocks(record, "tool_use"):
            if block.get("id") == call_id and block.get("name") == "Bash":
                return block["input"]["command"]
    return None
