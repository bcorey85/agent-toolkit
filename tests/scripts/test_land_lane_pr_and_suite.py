"""Regression tests for land_lane.py PR head polling and per-repo local suite resolution."""

import pathlib
import shutil
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from gh_stub import GhStub
from test_land_lane import LandLaneFixture


class LandLanePrAndSuiteTest(LandLaneFixture):
    def land(self, suite=None, extra_env=None, extra_arguments=()):
        return super().land(suite, extra_env, (*extra_arguments, "--local-tests"))

    def test_polls_pr_head_after_merging_master_when_github_returns_pre_merge_oid_first(self):
        self.lane_commit("lane.txt", "lane\n")
        pre_merge = self.git(self.lane, "rev-parse", "HEAD")
        stub = GhStub(self.tmp / "github")
        real_git = shutil.which("git")
        git_shim = stub.bin / "git"
        git_shim.write_text(
            f"#!{sys.executable}\nimport os, sys\n"
            "if sys.argv[1:3] == ['remote', 'get-url']:\n"
            "    print('https://github.com/bcorey85/agent-evals.git')\n"
            "else:\n"
            f"    os.execv({real_git!r}, [{real_git!r}, *sys.argv[1:]])\n"
        )
        git_shim.chmod(0o755)
        url = "https://github.com/bcorey85/agent-evals/pull/1"
        self.push_from_elsewhere("elsewhere.txt", "e\n")
        base_pr = {
            "url": url,
            "state": "OPEN",
            "isDraft": False,
            "isCrossRepository": False,
            "baseRefName": "master",
            "body": "Tracks example/queue#1.",
            "headRefOid": pre_merge,
        }
        updated_pr = {**base_pr, "headRefOid": "@HEAD"}
        merged_pr = {**updated_pr, "state": "MERGED"}
        issue = {
            "state": "OPEN",
            "labels": [{"name": "in-progress"}, {"name": "hotfix"}],
            "comments": [{"id": "claim-1", "body": f"**Claimed (today)**.\nPull request: {url}"}],
        }
        answers = [[base_pr], [base_pr], [updated_pr], [merged_pr]]
        stub.set_state(default_branch="master", visibility="PRIVATE", viewed_issue=issue, pull_requests=answers)
        finished = self.land(
            extra_env={**stub.environment(), "GIT_ALLOW_PROTOCOL": "file", "LAND_LANE_MERGE_POLL_SECONDS": "0"}
        )

        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertIn(url, finished.stdout)
        self.assertEqual(self.origin_master(), self.git(self.lane, "rev-parse", "HEAD"))

    def test_local_tests_uses_bin_test_all_when_tests_run_sh_is_absent_and_respects_suite_flag(self):
        (self.lane / "tests" / "run.sh").unlink()
        (self.lane / "bin").mkdir(exist_ok=True)
        alt_marker = self.tmp / "bin-suite-ran"
        self.write(self.lane / "bin", "test_all.sh", f"touch {alt_marker}\n")
        self.git(self.lane, "add", "-A")
        self.git(self.lane, "commit", "-qm", "use bin/test_all.sh")

        finished = self.land()
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertTrue(alt_marker.exists())

        custom_marker = self.tmp / "custom-suite-ran"
        self.lane_commit("second.txt", "2\n")
        finished = self.land(extra_arguments=("--suite", f"touch {custom_marker}"))
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertTrue(custom_marker.exists())


if __name__ == "__main__":
    unittest.main()
