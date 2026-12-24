"""Every gate that names a working tree gets its identity from reviewed_tree.tree_fingerprint, so a change to an
untracked file gives each of them a new value, and a tree that did not change gives the same one."""

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import toolkit_paths

for folder in (toolkit_paths.REVIEW_DIR, toolkit_paths.LIB_DIR):
    sys.path.insert(0, str(folder))
import review_credit  # noqa: E402
import reviewed_tree  # noqa: E402

UNTRACKED_NAME = "scratch.txt"


def git(top, *args):
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=top, check=True, capture_output=True
    )


class TreeIdentityCallers(unittest.TestCase):
    def setUp(self):
        isolated_git_config = mock.patch.dict(
            os.environ, {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
        )
        isolated_git_config.start()
        self.addCleanup(isolated_git_config.stop)
        directory = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, directory, ignore_errors=True)
        self.top = pathlib.Path(directory).resolve()
        git(self.top, "init", "-q")
        (self.top / "kept.txt").write_text("committed\n")
        git(self.top, "add", ".")
        git(self.top, "commit", "-q", "-m", "base")
        (self.top / UNTRACKED_NAME).write_text("first\n")
        self.log = self.top.parent / (self.top.name + ".log")

    def callers(self):
        """Each caller's name and its value for the tree as it stands."""
        return {
            "reviewed_tree.fingerprint": reviewed_tree.fingerprint(self.top)[1],
            "review_credit.code_fingerprint": review_credit.code_fingerprint(self.top, "HEAD", target=None).fingerprint,
        }

    def test_untracked_file_change_gives_every_caller_a_new_fingerprint(self):
        before = self.callers()

        (self.top / UNTRACKED_NAME).write_text("second\n")
        after = self.callers()

        for name, value in before.items():
            self.assertNotEqual(after[name], value, f"{name} ignored an untracked file's new content")

    def test_unchanged_tree_gives_every_caller_the_one_tree_value(self):
        values = self.callers()
        tree_value = values.pop("reviewed_tree.fingerprint")

        for name, value in values.items():
            self.assertEqual(value, tree_value, f"{name} disagrees with reviewed_tree on the same tree")


if __name__ == "__main__":
    unittest.main()
