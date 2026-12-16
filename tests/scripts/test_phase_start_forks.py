"""Tests for phase_start.py's same-session overlapping code-fork refusal."""

import datetime
import json
import os
import unittest

from phase_start_test_support import PhaseStartFixture, git


def _stamp(now_utc, seconds_ago):
    moment = now_utc - datetime.timedelta(seconds=seconds_ago)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _assistant_tool(name, tool_input, timestamp):
    return {
        "type": "assistant",
        "timestamp": timestamp,
        "message": {
            "role": "assistant",
            "content": [{"type": "tool_use", "id": "w1", "name": name, "input": tool_input}],
            "stop_reason": "tool_use",
        },
    }


class PhaseStartSameSessionForkTest(PhaseStartFixture):
    def _write_jsonl(self, path, records):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(record) + "\n" for record in records))

    def test_typed_resume_refuses_while_same_session_skill_fork_runs_and_allows_cross_repo_self_call_and_finished(self):
        plan = self.repo / "docs" / "plans" / "p" / "spec.md"
        plan.parent.mkdir(parents=True)
        plan.write_text("# Plan\n")

        repo_b = self.repo.parent / "repo-b"
        repo_b.mkdir()
        git(repo_b, "init", "-q")
        (repo_b / "b.py").write_text("# b\n")
        git(repo_b, "add", "b.py")
        git(repo_b, "commit", "-q", "-m", "base")

        now_utc = datetime.datetime.now(datetime.timezone.utc)
        started_at_ms = int((now_utc.timestamp() - 3600) * 1000)
        session_row = {
            "pid": os.getpid(),
            "sessionId": "test-session",
            "name": "main-lane",
            "startedAt": started_at_ms,
        }
        (self.config_dir / "sessions" / f"{os.getpid()}.json").write_text(json.dumps(session_row))

        agent_id = "a1234567890abcdef"
        project = self.config_dir / "projects" / "p"
        session_transcript = project / "test-session.jsonl"
        fork_transcript = project / "test-session" / "subagents" / f"agent-{agent_id}.jsonl"

        skill_call = {
            "type": "assistant",
            "cwd": str(self.repo),
            "message": {
                "role": "assistant",
                "content": [
                    {"type": "tool_use", "id": "c1", "name": "Skill", "input": {"skill": "code", "args": f"{plan} 1"}}
                ],
            },
        }
        fork_result = {
            "type": "user",
            "toolUseResult": {"status": "forked", "agentId": agent_id, "background": True},
            "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "c1", "content": "forked"}]},
        }
        typed_same_repo = {
            "type": "user",
            "cwd": str(self.repo),
            "message": {
                "role": "user",
                "content": "<command-name>/code</command-name><command-args>resume</command-args>",
            },
        }
        typed_other_repo = {
            "type": "user",
            "cwd": str(repo_b),
            "message": {
                "role": "user",
                "content": "<command-name>/code</command-name><command-args>resume</command-args>",
            },
        }

        busy_read = _assistant_tool("Read", {"file_path": str(plan)}, _stamp(now_utc, 30))
        running_phase_start = _assistant_tool(
            "Bash", {"command": "python3 ~/.claude/scripts/code/phase_start.py --resume"}, _stamp(now_utc, 20)
        )
        finished_turn = {
            "type": "assistant",
            "timestamp": _stamp(now_utc, 10),
            "message": {
                "role": "assistant",
                "content": [{"type": "text", "text": "done"}],
                "stop_reason": "end_turn",
            },
        }

        # (a) Overlapping typed /code resume on same repo while Skill fork is busy on Read -> refused.
        self._write_jsonl(session_transcript, [skill_call, fork_result, typed_same_repo])
        self._write_jsonl(fork_transcript, [busy_read])
        refused = self.phase_start_with("--resume")
        self.assertNotEqual(refused.returncode, 0, refused.stdout)
        self.assertIn(agent_id, refused.stderr)
        self.assertFalse((self.repo / ".git/code-phase/start.json").exists())

        # (b) Cross-repo typed /code on repoB does not block live Skill fork on repoA (still busy on Read).
        self._write_jsonl(session_transcript, [skill_call, fork_result, typed_other_repo])
        cross_repo_allowed = self.phase_start_with("--resume")
        self.assertEqual(cross_repo_allowed.returncode, 0, cross_repo_allowed.stderr)

        # (c) After a refused typed /code on repoA, the live Skill fork calling phase_start.py itself is not blocked.
        self._write_jsonl(session_transcript, [skill_call, fork_result, typed_same_repo])
        self._write_jsonl(fork_transcript, [busy_read, running_phase_start])
        self_call_allowed = self.phase_start_with("--resume")
        self.assertEqual(self_call_allowed.returncode, 0, self_call_allowed.stderr)

        # (d) Once the live Skill fork finishes, typed /code resume on repoA exits 0.
        self._write_jsonl(fork_transcript, [busy_read, finished_turn])
        after_finish_allowed = self.phase_start_with("--resume")
        self.assertEqual(after_finish_allowed.returncode, 0, after_finish_allowed.stderr)


if __name__ == "__main__":
    unittest.main()
