"""Checks for resume_review_gate.changed_source_paths.

run: python3 tests/scripts/test_resume_review_gate.py
"""

import contextlib
import io
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import toolkit_paths
from isolated_state import GIT_ENV

sys.path.insert(0, str(toolkit_paths.CODE_DIR))
import resume_review_gate


class ChangedSourcePaths(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.repo = pathlib.Path(directory.name) / "repo"
        self.repo.mkdir()
        patcher = mock.patch.dict(os.environ, GIT_ENV)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.git("init", "-q")
        (self.repo / ".claude").mkdir()
        (self.repo / ".claude" / "notes-paths").write_text("../outside/\n")
        (self.repo / "a.txt").write_text("one\n")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "init")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, check=True, capture_output=True)

    def test_a_bad_notes_list_is_named_on_stderr_by_the_resume_gate(self):
        (self.repo / "a.txt").write_text("two\n")

        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            paths = resume_review_gate.changed_source_paths(self.repo, "HEAD")

        self.assertIn("a.txt", paths)
        self.assertIn("[resume-review-gate] ", stderr.getvalue())
        self.assertIn(".claude/notes-paths", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
