"""Checks for lib/branch_ci.py: the default branch of a repo, by local refs only."""

import os
import subprocess
import sys
import tempfile
import unittest

import toolkit_paths
from isolated_state import GIT_ENV

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
import branch_ci


class DefaultBranchTest(unittest.TestCase):
    def test_origin_main_is_the_default_when_origin_head_and_master_are_missing(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        for arguments in (
            ("init", "-q"),
            ("commit", "-q", "--allow-empty", "-m", "seed"),
            ("update-ref", "refs/remotes/origin/main", "HEAD"),
        ):
            command = ["git", "-C", scratch.name, *arguments]
            subprocess.run(command, check=True, env={**os.environ, **GIT_ENV})

        self.assertEqual("main", branch_ci.default_branch(scratch.name))


if __name__ == "__main__":
    unittest.main()
