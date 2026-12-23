"""Builders for a /code fork transcript in tests: records in the shape Claude Code writes, and the captured fork that
coded a phase and ended with no review."""

import json
import pathlib
import subprocess
import tempfile

FIXTURE = pathlib.Path(__file__).resolve().parent / "fixtures" / "code_fork_no_review.jsonl"
WAIT_AGENT_COMMAND = "python3 ~/.claude/scripts/code/code_wait.py agent a1"
PHASE_START_NEW_RUN_COMMAND = "python3 ~/.claude/scripts/code/phase_start.py --new-run"
PHASE_START_COMMAND = "python3 ~/.claude/scripts/code/phase_start.py"
# What the send-back text must tell the fork: what it missed, and where to find the review step.
REASON_PHRASES = (
    "shows neither a finished review of it nor an incomplete stop",
    "step 4 of the /code skill",
    "review-loop.md",
    "stop.md",
    "Missing:",
)
INCOMPLETE_STOP_TEXT = (
    "The check failed twice: tests/test_a.py fails.\n\nTo go on: /code resume /tmp/repo/spec.md <feedback>\n"
)


def skill_record(skill="code"):
    text = f"Base directory for this skill: /home/user/.claude/skills/{skill}\n\n# Title\n"
    return {"type": "user", "message": {"role": "user", "content": text}}


def queued_records(*prompts):
    """The attachment records the harness writes ahead of the skill text, one for each message copied into the fork."""
    records = []
    parent = None
    for number, prompt in enumerate(prompts, start=1):
        stamp = f"2026-01-01T00:00:0{number}.000Z"
        attachment = {
            "type": "queued_command",
            "prompt": prompt,
            "source_uuid": f"source-{number}",
            "origin": {"kind": "unclassified"},
            "timestamp": stamp,
            "isMeta": True,
            "forwardedIntent": {"lineage": f"lineage-{number}", "source": "typed"},
            "reminderId": f"reminder-{number}",
        }
        record = {
            "parentUuid": parent,
            "isSidechain": True,
            "agentId": "a1",
            "type": "attachment",
            "uuid": f"queued-{number}",
            "timestamp": stamp,
            "attachment": attachment,
            "rendered": [{"content": f"<system-reminder>\n{prompt}\n</system-reminder>"}],
            "renderedRole": "user",
            "userType": "external",
            "entrypoint": "cli",
            "cwd": "/tmp/repo",
            "sessionId": "s1",
        }
        records.append(record)
        parent = record["uuid"]
    return records


def tool_record(name, tool_input, call_id="toolu_1", cwd=None):
    block = {"type": "tool_use", "id": call_id, "name": name, "input": tool_input}
    record = {"type": "assistant", "message": {"role": "assistant", "content": [block]}}
    if cwd is not None:
        record["cwd"] = cwd
    return record


def result_record(call_id, output, is_error=False):
    """The result the harness records for a tool call."""
    result = {"type": "tool_result", "tool_use_id": call_id, "content": output, "is_error": is_error}
    return {"type": "user", "message": {"role": "user", "content": [result]}}


def bash_record(command):
    return tool_record("Bash", {"command": command})


def coder_record(subagent_type="coder"):
    return tool_record("Agent", {"subagent_type": subagent_type, "prompt": "do the phase"})


class StopRepo:
    """A git repo owned by one test, and stop Write records for its run folder: a stop counts only in the run folder
    git names for a real repo."""

    def __init__(self, test_case):
        temp_directory = tempfile.TemporaryDirectory()
        test_case.addCleanup(temp_directory.cleanup)
        self.repo_dir = str(pathlib.Path(temp_directory.name).resolve())
        subprocess.run(["git", "init", "-q", self.repo_dir], check=True)
        self.stop_file = f"{self.repo_dir}/.git/code-phase/stop.md"

    def write_record(self, file_path=None, content=INCOMPLETE_STOP_TEXT, call_id="toolu_1", cwd=None):
        tool_input = {"file_path": file_path or self.stop_file, "content": content}
        return tool_record("Write", tool_input, call_id, cwd or self.repo_dir)

    def write_records(self, file_path=None, content=INCOMPLETE_STOP_TEXT, is_error=False, cwd=None):
        """A stop Write call and its result."""
        call = self.write_record(file_path, content, "toolu_stop", cwd)
        return [call, result_record("toolu_stop", "File created", is_error)]


def text_record(text="done"):
    return {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": text}]}}


def jsonl_text(records, torn_tail=""):
    lines = [json.dumps(record) for record in records]
    return "\n".join(lines) + "\n" + torn_tail


def fixture_lines():
    return FIXTURE.read_text().splitlines()


def fixture_text_with(*extra_records):
    """The captured fork transcript with records appended after its last record."""
    extra_lines = [json.dumps(record) for record in extra_records]
    return "\n".join(fixture_lines() + extra_lines) + "\n"
