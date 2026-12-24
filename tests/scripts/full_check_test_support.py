"""Shared script location, temporary repo and CLI runners for full_check.py tests."""

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

import toolkit_paths

SCRIPT = pathlib.Path(os.environ.get("FULL_CHECK_SCRIPT") or toolkit_paths.REVIEW_DIR / "full_check.py")


class FullCheckCliCase(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.repo = pathlib.Path(scratch.name)
        self.log = self.repo / "review-gate.log"

    def declare_check(self, command, claude_md=None):
        claude_md = claude_md or ""
        if command is not None and "Quality check:" not in claude_md:
            if "`" in command:
                (self.repo / "declared-check.sh").write_text(command + "\n")
                command = "sh declared-check.sh"
            claude_md += f"\nQuality check: `{command}`\n"
        (self.repo / "CLAUDE.md").write_text(claude_md)

    def cli(self, *extra, repo=None, env=None):
        argv = [sys.executable, "-B", str(SCRIPT), str(repo or self.repo), "--log", str(self.log), *extra]
        return subprocess.run(argv, capture_output=True, text=True, timeout=60, env=env)

    def check(self, command, claude_md=None, timeout=None, env=None):
        self.declare_check(command, claude_md)
        extra = ["--timeout", str(timeout)] if timeout is not None else []
        return self.cli(*extra, env=env)

    def first(self, command, claude_md=None, timeout=None, env=None):
        return self.check(command, claude_md=claude_md, timeout=timeout, env=env).stdout.splitlines()[0]

    def check_rc(self, command, rc, line, **kwargs):
        c = self.check(command, **kwargs)
        self.assertEqual((c.returncode, c.stdout.splitlines()[0]), (rc, line))
        return c

    def env_with_home(self, local_text=None):
        home = self.repo.parent / (self.repo.name + "-home")
        (home / ".claude").mkdir(parents=True, exist_ok=True)
        self.addCleanup(shutil.rmtree, home, ignore_errors=True)
        if local_text is not None:
            (home / ".claude" / "CLAUDE.local.md").write_text(local_text)
        return {**os.environ, "HOME": str(home)}
