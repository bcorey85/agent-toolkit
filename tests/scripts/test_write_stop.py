"""Checks for write_stop.py: bare-layout worktree stop writes, fixed allowlist, and resume gate parity.

run: python3 tests/parallel_tests.py test_write_stop.py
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

sys.path.insert(0, str(toolkit_paths.CODE_DIR))
import resume_review_gate
import write_stop

WRITE_STOP = pathlib.Path(os.environ.get("WRITE_STOP") or toolkit_paths.CODE_DIR / "write_stop.py")

GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_SYSTEM": "/dev/null",
}


class WriteStopTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name).resolve()
        self.env = {**os.environ, **GIT_ENV}
        bare = self.root / ".bare"
        subprocess.run(["git", "init", "-q", "--bare", str(bare)], env=self.env, check=True)
        seed = self.root / "seed"
        subprocess.run(["git", "clone", "-q", str(bare), str(seed)], env=self.env, check=True)
        (seed / "app.py").write_text("x = 1\n")
        subprocess.run(["git", "add", "app.py"], cwd=seed, env=self.env, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=seed, env=self.env, check=True)
        subprocess.run(["git", "push", "-q", "origin", "HEAD:main"], cwd=seed, env=self.env, check=True)
        self.worktree = self.root / "lane"
        subprocess.run(
            ["git", "--git-dir", str(bare), "worktree", "add", "-q", "-b", "lane", str(self.worktree), "main"],
            env=self.env,
            check=True,
        )
        self.run_folder = pathlib.Path(
            subprocess.run(
                ["git", "rev-parse", "--path-format=absolute", "--git-path", "code-phase"],
                cwd=self.worktree,
                env=self.env,
                text=True,
                capture_output=True,
                check=True,
            ).stdout.strip()
        )

    def _run(self, *args, content="stop body\n"):
        return subprocess.run(
            [sys.executable, str(WRITE_STOP), *args],
            cwd=self.worktree,
            env=self.env,
            input=content,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_writes_stop_md_into_bare_worktree_run_folder(self):
        res = self._run(content="Phase 1 done.\n\nTo go on: /code resume\n")
        self.assertEqual(res.returncode, 0, res.stderr)
        stop_file = self.run_folder / "stop.md"
        self.assertTrue(stop_file.is_file())
        self.assertEqual(stop_file.read_text(), "Phase 1 done.\n\nTo go on: /code resume\n")

    def test_named_file_is_written_beside_an_unchanged_stop_md(self):
        self.assertEqual(self._run(content="previous stop\n").returncode, 0)
        res = self._run("review-loop.md", content="round: 1\n")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual((self.run_folder / "review-loop.md").read_text(), "round: 1\n")
        self.assertEqual((self.run_folder / "stop.md").read_text(), "previous stop\n")

    def test_rejects_paths_and_disallowed_file_names(self):
        for bad in ("../stop.md", "/tmp/stop.md", "resume.json", "loop-dir"):
            stderr = io.StringIO()
            # Empty stdin keeps a broken allowlist from writing into the real run folder.
            with self.subTest(bad=bad), mock.patch("sys.stdin", io.StringIO()), contextlib.redirect_stderr(stderr):
                self.assertEqual(write_stop.main([bad]), 2)
                self.assertIn("not an allowed", stderr.getvalue())

    def test_empty_stdin_keeps_the_previous_stop(self):
        self.assertEqual(self._run(content="previous stop\n").returncode, 0)
        res = self._run(content="")
        self.assertEqual(res.returncode, 2)
        self.assertEqual((self.run_folder / "stop.md").read_text(), "previous stop\n")

    def test_start_moves_a_review_runs_files_and_never_a_code_phases(self):
        self.run_folder.mkdir(parents=True, exist_ok=True)
        phase_files = {"review-loop.md": "pending ask\n", "stop.md": "paused\n"}
        review_files = {"review-run-loop.md": "old round\n", "review-stop.md": "old stop\n"}
        for name, text in {**phase_files, **review_files}.items():
            (self.run_folder / name).write_text(text)

        moved = self._run("--start", *review_files)

        self.assertEqual(moved.returncode, 0, moved.stderr)
        for name in phase_files:
            stderr = io.StringIO()
            # The patched cwd keeps a broken allowlist from moving files in the real run folder.
            in_worktree = mock.patch.object(write_stop.os, "getcwd", return_value=str(self.worktree))
            with self.subTest(name=name), in_worktree, contextlib.redirect_stderr(stderr):
                self.assertEqual(write_stop.main(["--start", name]), 2)
        self.assertFalse((self.run_folder / "review-run-loop.md").exists())
        self.assertFalse((self.run_folder / "review-stop.md").exists())
        self.assertEqual((self.run_folder / "review-run-loop.prev.md").read_text(), "old round\n")
        self.assertEqual((self.run_folder / "review-stop.prev.md").read_text(), "old stop\n")
        for name, text in phase_files.items():
            self.assertEqual((self.run_folder / name).read_text(), text)

    def test_start_with_repo_moves_the_files_of_that_worktrees_run_folder(self):
        reviewed = self.root / "reviewed"
        subprocess.run(
            ["git", "worktree", "add", "-q", "-b", "reviewed", str(reviewed)],
            cwd=self.worktree,
            env=self.env,
            check=True,
        )
        reviewed_folder = self.root / ".bare" / "worktrees" / "reviewed" / "code-phase"
        for folder in (self.run_folder, reviewed_folder):
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "review-stop.md").write_text("old stop\n")

        moved = self._run("--start", "review-stop.md", "--repo", str(reviewed))

        self.assertEqual(moved.returncode, 0, moved.stderr)
        self.assertFalse((reviewed_folder / "review-stop.md").exists())
        self.assertEqual((reviewed_folder / "review-stop.prev.md").read_text(), "old stop\n")
        self.assertEqual((self.run_folder / "review-stop.md").read_text(), "old stop\n")
        self.assertFalse((self.run_folder / "review-stop.prev.md").exists())

    def test_enforces_resume_review_gate_on_stop_md(self):

        self.run_folder.mkdir(parents=True, exist_ok=True)
        resume_review_gate.record_resume(self.run_folder, self.worktree)
        (self.worktree / "app.py").write_text("x = 2\n")

        denied = self._run(content="stopping without review\n")
        self.assertEqual(denied.returncode, 2)
        self.assertFalse((self.run_folder / "stop.md").exists())

        (self.run_folder / "close-review-loop.md").write_text("round: 1\n")
        allowed = self._run(content="stopping after close review\n")
        self.assertEqual(allowed.returncode, 0, allowed.stderr)
        self.assertEqual((self.run_folder / "stop.md").read_text(), "stopping after close review\n")


if __name__ == "__main__":
    unittest.main()
