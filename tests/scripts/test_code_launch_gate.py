"""code_launch_gate.py, the PreToolUse hook on Skill that denies a `code` launch in a checkout another session holds.

Set CODE_LAUNCH_GATE_SCRIPT to run against another copy. The hook runs by subprocess on the captured event."""

import copy
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

import toolkit_paths

SCRIPT = pathlib.Path(os.environ.get("CODE_LAUNCH_GATE_SCRIPT") or toolkit_paths.GATES_DIR / "code_launch_gate.py")
EVENT = json.loads((pathlib.Path(__file__).parent / "fixtures" / "hook_event_skill_code_launch.json").read_text())
SESSION_ID = "6184322c-7ca4-4ae5-bc36-c26524def76e"
HOLDER_ID = "0000aaaa-0000-0000-0000-000000000000"
HOLDER_NAME = "neighbor"
TAG = "[code-launch-gate] "


class CodeLaunchGateTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = pathlib.Path(temp.name).resolve()
        self.repo = self.root / "repo"
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        self.plan = self.repo / "plans" / "spec.md"
        self.plan.parent.mkdir()
        self.plan.write_text("plan")
        self.config = self.root / "config"
        self.hold_the_checkout()

    def hold_the_checkout(self):
        """Another live session has its folder in the repo and wrote a file there."""
        sessions = self.config / "sessions"
        project = self.config / "projects" / "-repo"
        sessions.mkdir(parents=True)
        project.mkdir(parents=True)
        for number, (session_id, name) in enumerate(((SESSION_ID, "own"), (HOLDER_ID, HOLDER_NAME)), start=1):
            row = {"pid": os.getpid(), "sessionId": session_id, "name": name, "cwd": str(self.repo)}
            (sessions / f"{number}.json").write_text(json.dumps(row))
        block = {"type": "tool_use", "id": "w1", "name": "Write", "input": {"file_path": str(self.repo / "app.py")}}
        record = {"type": "assistant", "message": {"role": "assistant", "content": [block]}}
        (project / f"{HOLDER_ID}.jsonl").write_text(json.dumps(record) + "\n")

    def run_hook(self, args=None, stdin=None, skip_hooks=False, **event_changes):
        event = copy.deepcopy(EVENT)
        event.update(session_id=SESSION_ID, cwd=str(self.repo))
        event["tool_input"]["args"] = str(self.plan) if args is None else args
        event.update(event_changes)
        env = {key: value for key, value in os.environ.items() if key != "CLAUDE_SKIP_HOOKS"}
        env["CLAUDE_CONFIG_DIR"] = str(self.config)
        if skip_hooks:
            env["CLAUDE_SKIP_HOOKS"] = "1"
        text = json.dumps(event) if stdin is None else stdin
        return subprocess.run([sys.executable, str(SCRIPT)], input=text, capture_output=True, text=True, env=env)

    def assert_denies(self, finished):
        self.assertEqual(finished.returncode, 0, finished.stderr)
        decision = json.loads(finished.stdout)["hookSpecificOutput"]
        self.assertEqual(decision["permissionDecision"], "deny")
        reason = decision["permissionDecisionReason"]
        self.assertTrue(reason.startswith(TAG), reason)
        self.assertIn(str(self.repo), reason)
        self.assertIn(HOLDER_NAME, reason)

    def assert_passes(self, finished):
        self.assertEqual(finished.stdout, "")
        self.assertEqual(finished.stderr, "")
        self.assertEqual(finished.returncode, 0)

    def test_a_relative_plan_is_read_from_the_events_cwd(self):
        relative = os.path.relpath(self.plan, self.root)
        self.assert_denies(self.run_hook(relative, cwd=str(self.root)))

    def test_a_launch_as_the_namespaced_skill_is_denied(self):
        self.assert_denies(self.run_hook(tool_input={"skill": "claude:code", "args": str(self.plan)}))

    def test_a_pathless_resume_is_judged_by_the_checkout_it_starts_in(self):
        self.assert_denies(self.run_hook("resume go on"))
        other = self.root / "other"
        subprocess.run(["git", "init", "-q", str(other)], check=True)
        self.assert_passes(self.run_hook("resume go on", cwd=str(other)))

    def test_a_launch_with_no_plan_path_outside_a_repo_passes(self):
        for label, args in (("no args", ""), ("pathless resume", "resume go on")):
            with self.subTest(label):
                self.assert_passes(self.run_hook(args, cwd=str(self.root)))

    def test_a_non_string_skill_passes(self):
        self.assert_passes(self.run_hook(tool_input={"skill": ["code"], "args": str(self.plan)}))

    def test_another_skill_or_a_subagents_call_passes(self):
        with self.subTest("review"):
            self.assert_passes(self.run_hook(tool_input={"skill": "review", "args": str(self.plan)}))
        with self.subTest("subagent"):
            self.assert_passes(self.run_hook(agent_id="abc"))

    def test_a_tool_other_than_skill_gives_no_decision(self):
        self.assert_passes(self.run_hook(tool_name="Bash"))

    def test_skip_hooks_turns_the_gate_off(self):
        self.assert_passes(self.run_hook(skip_hooks=True))

    def test_a_broken_event_fails_open_and_names_the_gate(self):
        finished = self.run_hook(stdin="not json")
        self.assertEqual((finished.stdout, finished.returncode), ("", 0))
        self.assertEqual(len(finished.stderr.splitlines()), 1, finished.stderr)
        self.assertTrue(finished.stderr.startswith("code_launch_gate: "), finished.stderr)


if __name__ == "__main__":
    unittest.main()
