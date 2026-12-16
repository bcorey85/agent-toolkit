"""Regression checks for quality_check_cap.py detection of Bash-made file changes and non-git tree state."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest

import toolkit_paths

HOOK_SCRIPT = pathlib.Path(os.environ.get("HOOK_SCRIPTS_DIR") or toolkit_paths.GATES_DIR) / "quality_check_cap.py"
POST_TICK_SECONDS = 0.03


class QualityCheckCapBashEditsTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = pathlib.Path(scratch.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.work = self.root / "work"
        self.work.mkdir()

    def _invoke(self, event, command, cwd=None):
        payload = {
            "hook_event_name": event,
            "tool_name": "Bash",
            "session_id": "bash-edits",
            "cwd": str(cwd or self.work),
            "tool_input": {"command": command},
        }
        env = {"PATH": os.environ["PATH"], "HOME": str(self.home), "TMPDIR": str(self.root)}
        completed = subprocess.run(
            [sys.executable, str(HOOK_SCRIPT)],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            env=env,
            cwd=str(self.work),
        )
        if event == "PostToolUse":
            time.sleep(POST_TICK_SECONDS)
        return completed

    def _expect_allow(self, command, cwd=None):
        completed = self._invoke("PreToolUse", command, cwd=cwd)
        self.assertEqual((completed.returncode, completed.stdout, completed.stderr), (0, "", ""))

    def _expect_deny(self, command, cwd=None):
        completed = self._invoke("PreToolUse", command, cwd=cwd)
        self.assertEqual((completed.returncode, completed.stderr), (0, ""))
        decision = json.loads(completed.stdout)["hookSpecificOutput"]
        self.assertEqual(decision["hookEventName"], "PreToolUse")
        self.assertEqual(decision["permissionDecision"], "deny")
        self.assertTrue(decision["permissionDecisionReason"].startswith("[quality-check-cap] "))

    def test_bash_made_changes_and_non_git_tree_state_allow_rerun(self):
        # Non-git scratch directory (including a FIFO that must not block hashing): unchanged stays denied, edit allows.
        (self.work / "mod.py").write_text("x = 1\n")
        os.mkfifo(self.work / "live.fifo")
        self._invoke("PostToolUse", "python3 -m unittest test_mod.py")
        self._expect_deny("python3 -m unittest test_mod.py")
        (self.work / "mod.py").write_text("x = 2\n")
        self._expect_allow("python3 -m unittest test_mod.py")
        self._invoke("PostToolUse", "python3 -m unittest test_mod.py")
        self._expect_deny("python3 -m unittest test_mod.py")

        # Git repo testing an external scratch path via env assignment or CLI argument.
        repo = self.root / "ext_repo"
        repo.mkdir()
        git_base = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run([*git_base, "init", "-q"], check=True)
        (repo / "tracked.py").write_text("a\n")
        (repo / ".gitignore").write_text("ignored.log\n")
        subprocess.run([*git_base, "add", "tracked.py", ".gitignore"], check=True)
        subprocess.run([*git_base, "commit", "-q", "-m", "init"], check=True)

        scratch = self.root / "scratch_copy"
        scratch.mkdir()
        (scratch / "script.py").write_text("v = 1\n")
        for command in (
            f"HOOK_SCRIPTS_DIR={scratch} python3 -m unittest tests/test_x.py",
            f"pytest {scratch}/script.py",
        ):
            with self.subTest(external=command):
                self._invoke("PostToolUse", command, cwd=repo)
                self._expect_deny(command, cwd=repo)
                (scratch / "script.py").write_text(f"v = {time.monotonic_ns()}\n")
                self._expect_allow(command, cwd=repo)
                self._invoke("PostToolUse", command, cwd=repo)
                self._expect_deny(command, cwd=repo)

        # Same-command && Bash write into scope allows rerun; .git/ignored/unrelated writes and `;` stay denied.
        self._invoke("PostToolUse", "pytest", cwd=repo)
        self._expect_deny("pytest", cwd=repo)
        for allowed in (
            "cat <<'EOF' > tracked.py && pytest\nx = 2\nEOF\n",
            "echo '🎉' > tracked.py && pytest",
            f"cp {scratch}/script.py tracked.py && pytest",
            f"pytest a.py && cp {scratch}/script.py tracked.py && pytest",
            "python3 -c \"open('tracked.py', 'w').write('x = 2')\" && pytest",
        ):
            with self.subTest(chained_allowed=allowed):
                self._expect_allow(allowed, cwd=repo)
        unrelated_log = self.root / "unrelated.log"
        for denied in (
            f"echo hi > {unrelated_log} && pytest",
            "echo hi > .git/foo.log && pytest",
            "echo hi > ignored.log && pytest",
            f"cp {scratch}/script.py tracked.py; pytest",
            "cat <<'EOF' > tracked.py\nx = 2\nEOF\npytest",
        ):
            with self.subTest(chained_denied=denied):
                self._expect_deny(denied, cwd=repo)


if __name__ == "__main__":
    unittest.main()
