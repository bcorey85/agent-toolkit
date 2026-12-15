"""Regression tests for land_lane.py PR head polling, per-repo local suite resolution, per-repo claim records
and the lane_pr.py claims mode."""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from gh_stub import GhStub
from land_lane_test_support import LandLaneFixture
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

    def test_claims_mode_returns_the_lane_repo_key_when_given_an_identity(self):
        identity = json.dumps(["github.com/BCorey85/Agent-Evals", "master", "lane-a"])

        finished = subprocess.run(
            [sys.executable, str(LANE_PR_SCRIPT), "claims", "--identity", identity],
            input=json.dumps({"comments": []}),
            capture_output=True,
            text=True,
        )

        self.assertEqual(finished.returncode, 0, finished.stderr)
        self.assertEqual(json.loads(finished.stdout)["key"], "bcorey85/agent-evals")

    def test_claims_mode_skips_a_malformed_claim_a_newer_claim_of_the_same_repo_outranks(self):
        issue = {
            "comments": [
                claim_comment("claim-old", f"Pull request: {PR_URL}."),
                claim_comment("claim-new", "Pull request: https://github.com/bcorey85/agent-evals/pull/2"),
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
        self.assertTrue(records["claims"]["bcorey85/agent-evals"]["url"].endswith("/pull/2"))

    def test_claims_mode_fails_when_the_newest_claim_of_a_repo_has_an_unreadable_pull_request_link(self):
        issue = {
            "comments": [claim_comment("claim-bad", "Pull request: https://github.com/bcorey85/agent-evals/pull/1.")]
        }

        finished = subprocess.run(
            [sys.executable, str(LANE_PR_SCRIPT), "claims"],
            input=json.dumps(issue),
            capture_output=True,
            text=True,
        )

        self.assertEqual(finished.returncode, 1)
        self.assertIn("lane_pr:", finished.stderr)


class LandLanePrAndSuiteTestBase(LandLaneFixture):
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


class LandLanePrAndSuiteTest(LandLanePrAndSuiteTestBase):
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

    def test_refuses_when_the_issues_only_claim_names_a_pull_request_in_another_repo(self):
        environment = self.land_environment_for_issue_comments(
            [claim_comment("claim-1", f"Pull request: {OTHER_REPO_PR_URL}")]
        )
        origin_before = self.origin_master()

        finished = self.land(extra_env=environment)

        self.assertNotEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertEqual(self.origin_master(), origin_before)

    def test_refuses_when_the_claim_was_released_by_a_newer_unclaim(self):
        environment = self.land_environment_for_issue_comments(
            [
                claim_comment("claim-1", f"Pull request: {PR_URL}"),
                {"id": "unclaim-1", "body": "Unclaimed on `h`."},
            ]
        )
        origin_before = self.origin_master()

        finished = self.land(extra_env=environment)

        self.assertNotEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertEqual(self.origin_master(), origin_before)

    def test_refuses_when_the_claim_was_superseded_by_a_newer_claim_with_no_pull_request(self):
        environment = self.land_environment_for_issue_comments(
            [
                claim_comment("claim-1", f"Pull request: {PR_URL}"),
                {"id": "claim-2", "body": "**Claimed (today)** on `h`. Branch: `other`."},
            ]
        )
        origin_before = self.origin_master()

        finished = self.land(extra_env=environment)

        self.assertNotEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertEqual(self.origin_master(), origin_before)

    def test_opening_a_pr_refuses_an_existing_pull_request_in_another_repo(self):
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
        existing = {
            "url": OTHER_REPO_PR_URL,
            "state": "OPEN",
            "isDraft": False,
            "isCrossRepository": False,
            "baseRefName": "master",
            "body": "Tracks example/queue#1.",
            "headRefOid": "abc",
        }
        stub.set_state(pull_requests=[[existing]])
        environment = {**os.environ, **stub.environment()}

        finished = subprocess.run(
            [
                sys.executable,
                str(LANE_PR_SCRIPT),
                str(self.lane),
                "lane",
                "example/queue#1",
                "title",
                "--base",
                "master",
            ],
            capture_output=True,
            text=True,
            env=environment,
        )

        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("lane_pr:", finished.stderr)
        self.assertNotIn(OTHER_REPO_PR_URL, finished.stdout)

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
