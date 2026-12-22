"""Checks for tools/repo-name.

Script location: REPO_NAME_SCRIPT, defaulting to claude/.claude/scripts/tools/repo-name in this checkout
(TOOLKIT_CLAUDE_DIR overrides the claude/.claude root).
"""

import os
import pathlib
import subprocess
import tempfile
import unittest

import toolkit_paths

REPO_NAME = pathlib.Path(os.environ.get("REPO_NAME_SCRIPT") or toolkit_paths.TOOLS_DIR / "repo-name")
GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_SYSTEM": "/dev/null",
}


class RepoNameTest(unittest.TestCase):
    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.temp_root = pathlib.Path(temp_dir.name).resolve()
        self.env = {**os.environ, **GIT_ENV}

    def git(self, folder, *args):
        subprocess.run(["git", *args], cwd=folder, env=self.env, check=True, capture_output=True)

    def printed_name(self, folder):
        done = subprocess.run(
            ["bash", str(REPO_NAME)], cwd=folder, env=self.env, check=True, capture_output=True, text=True
        )
        return done.stdout.strip()

    def test_a_submodule_prints_its_own_name_from_its_checkout_and_a_linked_worktree(self):
        source = self.temp_root / "source"
        superproject = self.temp_root / "superproject"
        for repo in (source, superproject):
            repo.mkdir()
            self.git(repo, "init", "-q")
            self.git(repo, "commit", "-q", "--allow-empty", "-m", "base")
        self.git(superproject, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(source), "planted-sub")
        checkout = superproject / "planted-sub"
        linked = self.temp_root / "linked-worktree"
        self.git(checkout, "worktree", "add", "-q", str(linked))

        for folder in (checkout, linked):
            with self.subTest(folder=folder.name):
                self.assertEqual(self.printed_name(folder), "planted-sub")


if __name__ == "__main__":
    unittest.main()
