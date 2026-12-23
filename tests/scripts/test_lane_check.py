"""lane_check.py previews the merge gate's static checks without landing or writing anything."""

import os
import pathlib
import subprocess
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from merge_gate_test_support import SCRIPTS_RELATIVE, MergeGateFixture, git


class LaneCheckTest(MergeGateFixture):
    def test_a_lane_that_grows_a_file_over_the_limit_is_refused_with_nothing_written(self):
        self.lane_change("src/big.py", "x = 1\n" * 801)
        git(self.lane, "push", "-q", "origin", "HEAD:master")
        self.lane_change("src/big.py", "x = 1\n" * 805, change_file=False)
        master = self.origin_master()
        head = self.lane_head()

        command = [sys.executable, str(self.main / SCRIPTS_RELATIVE / "tools" / "lane_check.py"), str(self.lane)]
        finished = subprocess.run(command, capture_output=True, text=True, env=os.environ.copy())

        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("lane_check: check collapse: FAIL", finished.stdout)
        self.assertIn("lane_check: check settled: pass", finished.stdout)
        self.assertFalse((self.agent_evals / "queue-log").exists())
        self.assertEqual(self.origin_master(), master)
        self.assertEqual(self.lane_head(), head)


if __name__ == "__main__":
    unittest.main()
