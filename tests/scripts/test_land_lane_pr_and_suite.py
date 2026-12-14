"""Regression tests for land_lane.py PR head polling and per-repo local suite resolution."""

import json
import pathlib
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from gh_stub import GhStub
from test_land_lane import LandLaneFixture
from toolkit_paths import TOOLS_DIR

PR_URL = "https://github.com/bcorey85/agent-evals/pull/1"
OTHER_REPO_PR_URL = "https://github.com/bcorey85/other-repo/pull/7"
LANE_PR_SCRIPT = TOOLS_DIR / "lane_pr.py"


def claim_comment(comment_id, pull_request_line):
    return {"id": comment_id, "body": f"**Claimed (today)**.\n{pull_request_line}"}


class LanePrClaimsTest(unittest.TestCase):
    def test_claims_mode_lists_a_reserved_repo_with_no_claim_only_under_reservations(self):
        reservation_a = json.dumps(["github.com/bcorey85/agent-evals", "master", "lane-a"])
        reservation_b = json.dumps(["github.com/bcorey85/other-repo", "master", "lane-b"])
        issue = {
            "comments": [
                {"id": "setup-a", "body": f"**Claim setup:** {reservation_a}"},
                {"id": "setup-b", "body": f"**Claim setup:** {reservation_b}"},
                claim_comment("claim-a", f"Pull request: {PR_URL}"),
            ]
        }

        finished = subprocess.run(
            [sys.executable, str(LANE_PR_SCRIPT), "claims"],
            input=json.dumps(issue),
            capture_output=True,
            text=True,
        )

        self.assertEqual(finished.returncode, 0, finished.stderr)
        records = json.loads(finished.stdout)
        self.assertEqual(list(records["claims"]), ["bcorey85/agent-evals"])
        self.assertEqual(records["claims"]["bcorey85/agent-evals"]["url"], PR_URL)
        self.assertFalse(records["claims"]["bcorey85/agent-evals"]["released"])
        self.assertEqual(set(records["reservations"]), {"bcorey85/agent-evals", "bcorey85/other-repo"})


class LanePrAndSuiteTestBase(LandLaneFixture):
    def land(self, suite=None, extra_env=None, extra_arguments=()):
        return super().land(suite, extra_env, (*extra_arguments, "--local-tests"))

    def land_environment_for_issue_comments(self, comments):
        """Stub GitHub so the lane's PR is open and its issue carries `comments`; returns the land environment."""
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
        self.push_from_elsewhere("elsewhere.txt", "e\n")
        base_pr = {
            "url": PR_URL,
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
            "comments": comments,
        }
        answers = [[base_pr], [base_pr], [updated_pr], [merged_pr]]
        stub.set_state(default_branch="master", visibility="PRIVATE", viewed_issue=issue, pull_requests=answers)
        return {**stub.environment(), "GIT_ALLOW_PROTOCOL": "file", "LAND_LANE_MERGE_POLL_SECONDS": "0"}


class LanePrAndSuiteTest(LanePrAndSuiteTestBase):
    def test_polls_pr_head_after_merging_master_when_github_returns_pre_merge_oid_first(self):
        environment = self.land_environment_for_issue_comments([claim_comment("claim-1", f"Pull request: {PR_URL}")])

        finished = self.land(extra_env=environment)

        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertIn(PR_URL, finished.stdout)
        self.assertEqual(self.origin_master(), self.git(self.lane, "rev-parse", "HEAD"))

    def test_lands_when_another_repo_holds_a_newer_claim(self):
        environment = self.land_environment_for_issue_comments(
            [
                claim_comment("claim-1", f"Pull request: {PR_URL}"),
                claim_comment("claim-2", f"Pull request: {OTHER_REPO_PR_URL}"),
            ]
        )

        finished = self.land(extra_env=environment)

        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertEqual(self.origin_master(), self.git(self.lane, "rev-parse", "HEAD"))

    def test_refuses_cleanly_when_the_newest_claim_has_an_unreadable_pull_request_link(self):
        environment = self.land_environment_for_issue_comments([claim_comment("claim-1", f"Pull request: {PR_URL}.")])
        origin_before = self.origin_master()

        finished = self.land(extra_env=environment)

        self.assertNotEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        output = finished.stdout + finished.stderr
        self.assertNotIn("Traceback", output)
        self.assertIn("example/queue#1 has a claim comment that cannot be read", output)
        self.assertEqual(self.origin_master(), origin_before)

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
