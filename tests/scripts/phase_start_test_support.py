"""Shared repo, environment and run helpers for the phase_start tests.
Set PHASE_START_SCRIPT to run against another copy."""

import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

import toolkit_paths

PHASE_START = pathlib.Path(os.environ.get("PHASE_START_SCRIPT") or toolkit_paths.CODE_DIR / "phase_start.py")
ENV = {**os.environ, "CLAUDE_CODE_SESSION_ID": "test-session"}


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


class PhaseStartFixture(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        scratch = pathlib.Path(folder.name).resolve()
        self.repo = scratch / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        for name in ("mine.py", "theirs.py", "shared.py"):
            (self.repo / name).write_text(f"# {name}\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", "base")
        self.home = scratch / "home"
        self.home.mkdir()
        self.config_dir = scratch / "config"
        (self.config_dir / "sessions").mkdir(parents=True)
        self.handoff = scratch / "handoff.txt"
        self.handoff.write_text("  files:\n    - path: mine.py\n      why: the phase change\n")

    def phase_start(self):
        return self.phase_start_with()

    def phase_start_with(self, *flags, session_id="test-session"):
        environment = {
            **ENV,
            "XDG_STATE_HOME": str(self.home / "state"),
            "HOME": str(self.home),
            "CLAUDE_CONFIG_DIR": str(self.config_dir),
            "CLAUDE_CODE_SESSION_ID": session_id,
        }
        return subprocess.run(
            [sys.executable, str(PHASE_START), *flags],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=False,
            env=environment,
        )
