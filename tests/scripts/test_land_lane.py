"""Tests for tools/land_lane.py: a lane branch lands on master in one run."""

import pathlib
import shutil
import subprocess
import sys
import unittest
import unittest.mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from gh_stub import GhStub
from land_lane_test_support import LandLaneFixture
from toolkit_paths import LIB_DIR, TOOLS_DIR

if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
import land_lane
import suite_receipts


class LandLaneTest(LandLaneFixture):
    """The local-suite behavior: every land in this class passes --local-tests."""

    def land(self, suite=None, extra_env=None, extra_arguments=()):
        return super().land(suite, extra_env, (*extra_arguments, "--local-tests"))

    def prepare_linked_pr(self, repo, **api):
        self.lane_commit("lane.txt", "lane\n")
        tested = self.git(self.lane, "rev-parse", "HEAD")
        stub = GhStub(self.tmp / "github")
        real_git = shutil.which("git")
        git_shim = stub.bin / "git"
        git_shim.write_text(
            f"#!{sys.executable}\nimport os, sys\n"
            "if sys.argv[1:3] == ['remote', 'get-url']:\n"
            f"    print('https://github.com/{repo}.git')\n"
            "else:\n"
            f"    os.execv({real_git!r}, [{real_git!r}, *sys.argv[1:]])\n"
        )
        git_shim.chmod(0o755)
        url = f"https://github.com/{repo}/pull/1"
        pr = {
            "url": url,
            "state": "OPEN",
            "isDraft": False,
            "isCrossRepository": False,
            "baseRefName": "master",
            "body": "Tracks example/queue#1.",
            "headRefOid": tested,
        }
        issue = {
            "state": "OPEN",
            "labels": [{"name": "in-progress"}, {"name": "hotfix"}],
            "comments": [{"id": "claim-1", "body": f"**Claimed (today)**.\nPull request: {url}"}],
        }
        answers = [[pr], [pr], [{**pr, "state": "MERGED"}]]
        stub.set_state(
            default_branch="master", visibility="PRIVATE", viewed_issue=issue, pull_requests=answers, api=api
        )
        return tested, url, stub

    def test_publishes_the_tested_pr_head_and_cleans_up_after_github_confirms_merge(self):
        tested, url, stub = self.prepare_linked_pr("bcorey85/agent-evals")
        finished = self.land(extra_env={**stub.environment(), "GIT_ALLOW_PROTOCOL": "file"})

        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertTrue(self.marker.exists())
        self.assertIn(url, finished.stdout)
        self.assertEqual(self.origin_master(), tested)
        self.assertEqual(self.git(self.remote, "branch", "--list", "lane"), "")

    def test_polls_pr_state_until_github_marks_indirect_publish_merged(self):
        tested, url, stub = self.prepare_linked_pr("bcorey85/agent-evals")
        pr = {
            "url": url,
            "state": "OPEN",
            "isDraft": False,
            "isCrossRepository": False,
            "baseRefName": "master",
            "body": "Tracks example/queue#1.",
            "headRefOid": tested,
        }
        issue = {
            "state": "OPEN",
            "labels": [{"name": "in-progress"}, {"name": "hotfix"}],
            "comments": [{"id": "claim-1", "body": f"**Claimed (today)**.\nPull request: {url}"}],
        }
        answers = [[pr], [pr], [pr], [{**pr, "state": "MERGED"}]]
        stub.set_state(default_branch="master", visibility="PRIVATE", viewed_issue=issue, pull_requests=answers)
        finished = self.land(
            extra_env={**stub.environment(), "GIT_ALLOW_PROTOCOL": "file", "LAND_LANE_MERGE_POLL_SECONDS": "0"}
        )

        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertIn(url, finished.stdout)
        self.assertEqual(self.origin_master(), tested)

    def strict_pr_api(self, repo):
        rules = [
            {"type": "pull_request", "ruleset_id": 4, "parameters": {"allowed_merge_methods": ["merge"]}},
            {"type": "non_fast_forward", "ruleset_id": 4},
            {
                "type": "required_status_checks",
                "ruleset_id": 4,
                "parameters": {
                    "strict_required_status_checks_policy": True,
                    "required_status_checks": [{"context": "suite"}],
                },
            },
        ]
        return {
            f"repos/{repo}/rules/branches/master": rules,
            f"repos/{repo}/rulesets/4": {"bypass_actors": []},
            f"repos/{repo}/pulls/1/merge": {"merged": True, "sha": "a" * 40},
        }

    def test_protected_github_lane_merges_through_pr_api_without_a_base_push(self):
        repo = "example/project"
        base_before = self.origin_master()
        api = self.strict_pr_api(repo)
        tested, _, stub = self.prepare_linked_pr(repo, **api)
        finished = self.land(extra_env={**stub.environment(), "GIT_ALLOW_PROTOCOL": "file"})
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        request = f"--method PUT repos/{repo}/pulls/1/merge -f sha={tested}"
        self.assertTrue(any(request in call for call in stub.calls()))
        self.assertEqual(self.origin_master(), base_before)

    def test_native_landing_recovers_when_github_merges_but_the_response_is_lost(self):
        repo = "example/project"
        api = self.strict_pr_api(repo)
        api[f"repos/{repo}/pulls/1/merge"] = {"stub_error": "connection lost"}
        api[f"repos/{repo}/pulls/1"] = {
            "merged": True,
            "html_url": f"https://github.com/{repo}/pull/1",
            "head": {"sha": "@HEAD"},
            "base": {"ref": "master"},
            "merge_commit_sha": "b" * 40,
        }
        _, _, stub = self.prepare_linked_pr(repo, **api)
        finished = self.land(extra_env={**stub.environment(), "GIT_ALLOW_PROTOCOL": "file"})
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertIn("bbbbbbb", finished.stdout)

    def test_unprotected_github_lane_cannot_use_the_private_queue_exception(self):
        repo = "example/project"
        base_before = self.origin_master()
        _, _, stub = self.prepare_linked_pr(repo, **{f"repos/{repo}/rules/branches/master": []})
        finished = self.land(extra_env={**stub.environment(), "GIT_ALLOW_PROTOCOL": "file"})
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertEqual(self.origin_master(), base_before)

    def test_origin_ahead_lands_in_one_run(self):
        self.lane_commit("lane.txt", "lane\n")
        self.push_from_elsewhere("elsewhere.txt", "e\n")
        finished = self.land()
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertEqual(self.origin_master(), self.git(self.lane, "rev-parse", "HEAD"))
        self.assertTrue(self.marker.exists())
        self.assertTrue((self.main / "lane.txt").exists())
        short_hash = self.git(self.lane, "rev-parse", "--short", "HEAD")
        summary = finished.stdout.splitlines()[0]
        self.assertTrue(summary.startswith("land_lane: merged, suite ran; master CI watch skipped ("), summary)
        self.assertTrue(summary.endswith(f"; pushed {short_hash} to origin/master"), summary)

    def test_merge_leaving_the_tree_unchanged_runs_the_suite_without_a_receipt(self):
        self.lane_commit("lane.txt", "lane\n")
        # The same change reaches master by another commit, so the merge adds nothing to the lane tree.
        self.push_from_elsewhere("lane.txt", "lane\n")
        finished = self.land()
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertTrue(self.marker.exists())
        self.assertIn("merged, suite ran", finished.stdout)
        self.assertEqual(self.origin_master(), self.git(self.lane, "rev-parse", "HEAD"))

    def test_main_changes_to_lane_files_stop_before_the_push(self):
        self.write(self.lane, "shared.txt", "lane\n")
        (self.lane / "other.txt").unlink()
        self.git(self.lane, "add", "-A")
        self.git(self.lane, "commit", "-qm", "lane edits")
        before = self.origin_master()
        self.git(self.main, "rm", "-q", "other.txt")
        self.write(self.main, "shared.txt", "dirty\n")
        finished = self.land()
        self.assertEqual(finished.returncode, 1)
        self.assertIn("other.txt", finished.stdout)
        self.assertIn("shared.txt", finished.stdout)
        self.assertEqual(self.origin_master(), before)

    def test_staged_deletion_and_dirty_built_page_print_the_fix_and_start_no_merge(self):
        built_page = "docs/changes/changelog.md"
        (self.main / "docs" / "changes").mkdir(parents=True)
        self.write(self.main, built_page, "built\n")
        self.git(self.main, "add", "-A")
        self.git(self.main, "commit", "-qm", "built page")
        self.git(self.main, "push", "-q", "origin", "HEAD:master")
        self.git(self.lane, "merge", "-q", "--no-edit", "master")
        self.write(self.lane, built_page, "built by the lane\n")
        (self.lane / "other.txt").unlink()
        self.git(self.lane, "add", "-A")
        self.git(self.lane, "commit", "-qm", "lane edits")
        # Origin is one commit ahead of the lane, so a merge would start if the preflight let the run through.
        self.push_from_elsewhere("elsewhere.txt", "e\n")
        self.git(self.main, "rm", "-q", "other.txt")
        self.write(self.main, built_page, "dirty built page\n")
        lane_head = self.git(self.lane, "rev-parse", "HEAD")
        before = self.origin_master()
        finished = self.land()
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("other.txt", finished.stdout)
        self.assertIn(built_page, finished.stdout)
        self.assertIn("commit them or set them aside", finished.stdout + finished.stderr)
        self.assertEqual(self.git(self.lane, "rev-parse", "HEAD"), lane_head)
        # A lane is a worktree, so its MERGE_HEAD lives at the path git names, not under a .git folder.
        merge_head_path = self.git(self.lane, "rev-parse", "--path-format=absolute", "--git-path", "MERGE_HEAD")
        self.assertFalse(pathlib.Path(merge_head_path).exists())
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.origin_master(), before)

    def test_origin_ahead_on_a_file_main_holds_dirty_stops_before_any_push(self):
        self.lane_commit("lane.txt", "lane\n")
        self.push_from_elsewhere("other.txt", "elsewhere\n")
        # The lane never touches other.txt, but the pull into main brings in origin's change to it.
        self.write(self.main, "other.txt", "dirty\n")
        before = self.origin_master()
        finished = self.land()
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("other.txt", finished.stdout)
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.origin_master(), before)

    def test_main_switching_branch_during_the_suite_stops_before_the_push(self):
        self.lane_commit("lane.txt", "lane\n")
        before = self.origin_master()
        finished = self.land(suite=f"git -C {self.main} checkout -q -b side")
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("side", finished.stdout)
        self.assertEqual(self.origin_master(), before)

    def test_unrelated_dirty_file_in_main_does_not_stop(self):
        self.lane_commit("lane.txt", "lane\n")
        self.write(self.main, "unrelated.txt", "x\n")
        finished = self.land()
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertEqual(self.origin_master(), self.git(self.lane, "rev-parse", "HEAD"))

    def test_merge_conflict_is_left_in_progress_and_names_the_file(self):
        self.write(self.lane, "shared.txt", "lane\n")
        self.git(self.lane, "commit", "-qam", "lane edit")
        self.push_from_elsewhere("shared.txt", "elsewhere\n")
        before = self.origin_master()
        lane_head = self.git(self.lane, "rev-parse", "HEAD")
        finished = self.land()
        self.assertEqual(finished.returncode, 1)
        self.assertIn("shared.txt", finished.stdout)
        self.assertIn("merge left in progress", finished.stdout)
        self.assertIn("rerun: ", finished.stdout)
        self.assertEqual(self.git(self.lane, "rev-parse", "HEAD"), lane_head)
        merge_head_path = self.git(self.lane, "rev-parse", "--path-format=absolute", "--git-path", "MERGE_HEAD")
        self.assertTrue(pathlib.Path(merge_head_path).exists())
        self.assertEqual(self.origin_master(), before)

    def test_a_left_conflict_resolved_and_committed_in_the_lane_lands_on_rerun(self):
        self.write(self.lane, "shared.txt", "lane\n")
        self.git(self.lane, "commit", "-qam", "lane edit")
        self.push_from_elsewhere("shared.txt", "elsewhere\n")
        before = self.origin_master()
        finished = self.land()
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("merge left in progress", finished.stdout)
        # A rerun while the conflict is unresolved stops on the merge, before any test or push.
        finished = self.land()
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("unresolved conflicts (shared.txt)", finished.stdout)
        self.assertEqual(self.origin_master(), before)
        # Resolved and staged but not committed: the stop names the commit step.
        self.write(self.lane, "shared.txt", "resolved\n")
        self.git(self.lane, "add", "shared.txt")
        finished = self.land()
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("commit the resolved merge", finished.stdout)
        self.assertEqual(self.origin_master(), before)
        # The lane commits the merge; the rerun retests the resolved tree and lands it.
        self.git(self.lane, "commit", "-qm", "merge master, resolved")
        finished = self.land()
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertTrue(self.marker.exists())
        self.assertEqual(self.origin_master(), self.git(self.lane, "rev-parse", "HEAD"))

    def test_failing_suite_stops_before_the_push(self):
        self.lane_commit("lane.txt", "lane\n")
        self.push_from_elsewhere("elsewhere.txt", "e\n")
        before = self.origin_master()
        finished = self.land(suite="echo suite-broke; exit 3")
        self.assertEqual(finished.returncode, 1)
        self.assertIn("suite-broke", finished.stdout)
        self.assertIn("nothing was pushed", finished.stdout)
        self.assertEqual(self.origin_master(), before)

    def test_staged_rename_in_main_of_a_lane_file_stops(self):
        self.write(self.lane, "shared.txt", "lane\n")
        self.git(self.lane, "commit", "-qam", "lane edit")
        self.git(self.main, "mv", "shared.txt", "moved.txt")
        finished = self.land()
        self.assertEqual(finished.returncode, 1)
        self.assertIn("shared.txt", finished.stdout)

    def test_lane_rename_old_name_dirty_in_main_stops_and_names_both(self):
        self.git(self.lane, "mv", "shared.txt", "moved.txt")
        self.git(self.lane, "commit", "-qm", "lane rename")
        self.write(self.main, "shared.txt", "dirty\n")
        finished = self.land()
        self.assertEqual(finished.returncode, 1)
        self.assertIn("shared.txt", finished.stdout)

    def test_file_names_with_spaces_are_matched_whole(self):
        self.write(self.lane, "a b.txt", "lane\n")
        self.git(self.lane, "add", "a b.txt")
        self.git(self.lane, "commit", "-qm", "spaced")
        self.write(self.main, "a b.txt", "dirty\n")
        finished = self.land()
        self.assertEqual(finished.returncode, 1)
        self.assertIn("a b.txt", finished.stdout)

    def test_merge_failing_without_a_conflict_is_reported_as_itself(self):
        self.lane_commit("lane.txt", "lane\n")
        self.push_from_elsewhere("elsewhere.txt", "e\n")
        # An empty committer name makes the merge commit fail with no conflicted path.
        finished = self.land(extra_env={"GIT_COMMITTER_NAME": ""})
        self.assertEqual(finished.returncode, 1)
        self.assertIn("without a conflict", finished.stdout)
        self.assertNotIn("merge aborted", finished.stdout)
        self.assertIn("rerun: ", finished.stdout)

    def test_dirty_lane_stops_before_anything_else(self):
        self.lane_commit("lane.txt", "lane\n")
        self.write(self.lane, "shared.txt", "uncommitted\n")
        before = self.origin_master()
        finished = self.land()
        self.assertEqual(finished.returncode, 1)
        self.assertIn("uncommitted changes", finished.stdout)
        self.assertEqual(self.origin_master(), before)

    def test_untracked_file_in_the_lane_stops_before_anything_else(self):
        self.lane_commit("lane.txt", "lane\n")
        self.write(self.lane, "forgotten.py", "x = 1\n")
        before = self.origin_master()
        finished = self.land()
        self.assertEqual(finished.returncode, 1)
        self.assertIn("uncommitted changes", finished.stdout)
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.origin_master(), before)

    def test_git_failure_stops_with_inspect_hint_and_no_traceback(self):
        self.lane_commit("lane.txt", "lane\n")
        self.git(self.lane, "remote", "add", "gone", str(self.tmp / "no-such-repo"))
        finished = self.land(extra_arguments=("--remote", "gone"))
        self.assertEqual(finished.returncode, 1)
        self.assertIn("inspect with", finished.stdout)
        self.assertIn("rerun: ", finished.stdout)
        self.assertNotIn("Traceback", finished.stderr)

    def test_a_lane_plan_lands_beside_the_plans_the_base_tracks(self):
        other = self.clone("plans")
        (other / "docs/plans/other").mkdir(parents=True)
        self.write(other, "docs/plans/other/plan.md", "# other plan\n")
        self.git(other, "add", "-A")
        self.git(other, "commit", "-qm", "other plan")
        self.git(other, "push", "-q", "origin", "HEAD:master")
        (self.lane / "docs/plans/mine").mkdir(parents=True)
        self.lane_commit("docs/plans/mine/plan.md", "# my plan\n")
        finished = self.land()
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        landed_plans = self.git(self.remote, "ls-tree", "-r", "--name-only", "master", "--", "docs/plans")
        self.assertEqual(landed_plans.splitlines(), ["docs/plans/mine/plan.md", "docs/plans/other/plan.md"])

    def test_a_scenario_the_lane_strands_stops_before_the_push_and_one_stranded_at_the_base_is_printed(self):
        agent_evals = self.tmp / "agent-evals"
        (agent_evals / "bin").mkdir(parents=True)
        # TC01 is stranded in every tree; TC02 only in a tree that holds the lane's new skill.
        self.write(
            agent_evals / "bin",
            "rule_meter.py",
            "import json, pathlib, sys\n"
            "skill = pathlib.Path(sys.argv[-1]) / 'claude/.claude/skills/x/SKILL.md'\n"
            "stranded = ['TC01', 'TC02'] if skill.exists() else ['TC01']\n"
            "print(json.dumps([{'id': name, 'reason': 'lost the rule text'} for name in stranded]))\n"
            "sys.exit(1)\n",
        )
        for folder in (self.main, self.lane):
            (folder / "claude/.claude/skills/x").mkdir(parents=True)
        self.write(self.main, "claude/.claude/README.txt", "runtime\n")
        self.git(self.main, "add", "claude")
        self.git(self.main, "commit", "-qm", "runtime tree")
        self.git(self.main, "push", "-q", "origin", "HEAD:master")
        self.lane_commit("claude/.claude/skills/x/SKILL.md", "# Skill\n")
        before = self.origin_master()
        finished = self.land(extra_env={"AGENT_EVALS_DIR": str(agent_evals)})
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertEqual(self.origin_master(), before)
        self.assertIn("land_lane: TC02: lost the rule text", finished.stdout)
        self.assertRegex(finished.stdout, r"already stranded at \S+: TC01")
        self.assertNotIn("land_lane: TC01:", finished.stdout)

    def test_rejected_push_retries_and_lands_both_commits(self):
        self.lane_commit("lane.txt", "lane\n")
        self.push_from_elsewhere("first.txt", "1\n")
        # The suite moves origin once, after the fetch, so the first push is rejected.
        mover = self.tmp / "mover.sh"
        flag = self.tmp / "moved"
        other = self.tmp / "mover-clone"
        mover.write_text(
            f"[ -e {flag} ] && exit 0\ntouch {flag}\n"
            f"git clone -q {self.remote} {other} && cd {other} && echo x > moved.txt && git add moved.txt && "
            "git commit -qm moved && git push -q origin HEAD:master\n"
        )
        finished = self.land(suite=f"bash {mover}")
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertEqual(self.origin_master(), self.git(self.lane, "rev-parse", "HEAD"))
        files = self.git(self.remote, "ls-tree", "--name-only", "master").split()
        self.assertIn("moved.txt", files)
        self.assertIn("lane.txt", files)

    def test_push_rejected_every_attempt_stops(self):
        self.lane_commit("lane.txt", "lane\n")
        self.push_from_elsewhere("first.txt", "1\n")
        hook = self.remote / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\necho '! [remote rejected] non-fast-forward' >&2\nexit 1\n")
        hook.chmod(0o755)
        before = self.origin_master()
        finished = self.land()
        self.assertEqual(finished.returncode, 1)
        self.assertIn("rerun: ", finished.stdout)
        self.assertIn("moved during all 3 attempts", finished.stdout)
        self.assertEqual(self.origin_master(), before)

    def test_push_failing_for_another_reason_stops_at_once(self):
        self.lane_commit("lane.txt", "lane\n")
        hook = self.remote / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\necho 'denied by policy' >&2\nexit 1\n")
        hook.chmod(0o755)
        before = self.origin_master()
        finished = self.land()
        self.assertEqual(finished.returncode, 1)
        self.assertIn("the push of", finished.stdout)
        self.assertIn("rerun: ", finished.stdout)
        self.assertNotIn("moved during all", finished.stdout)
        self.assertEqual(self.origin_master(), before)

    def test_suite_log_is_removed_when_green_and_kept_when_failing(self):
        log_folder = self.tmp / "suite-logs"
        log_folder.mkdir()
        self.lane_commit("lane.txt", "lane\n")
        passed = self.land(extra_env={"TMPDIR": str(log_folder)})
        self.assertEqual(passed.returncode, 0, passed.stdout + passed.stderr)
        self.assertEqual(list(log_folder.glob("land-lane-suite-*.log")), [])
        self.git(self.lane, "reset", "-q", "--hard", "HEAD~1")
        self.lane_commit("second.txt", "2\n")
        failed = self.land(suite="exit 3", extra_env={"TMPDIR": str(log_folder)})
        self.assertEqual(failed.returncode, 1)
        self.assertEqual(len(list(log_folder.glob("land-lane-suite-*.log"))), 1)

    def test_unreadable_suite_receipt_stops_before_the_push(self):
        self.lane_commit("lane.txt", "lane\n")
        common_dir = self.git(self.lane, "rev-parse", "--path-format=absolute", "--git-common-dir")
        (pathlib.Path(common_dir) / suite_receipts.RECEIPTS_FILE).write_text("not json\n")
        before = self.origin_master()
        finished = self.land()
        self.assertEqual(finished.returncode, 1)
        self.assertIn("is not a JSON receipt row", finished.stdout)
        self.assertIn("; repair or remove that row", finished.stdout)
        self.assertNotIn("inspect with", finished.stdout)
        self.assertIn("rerun: ", finished.stdout)
        self.assertNotIn("Traceback", finished.stderr)
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.origin_master(), before)

    def test_receipt_row_that_is_not_a_complete_object_stops_before_the_push(self):
        self.lane_commit("lane.txt", "lane\n")
        common_dir = self.git(self.lane, "rev-parse", "--path-format=absolute", "--git-common-dir")
        receipts_file = pathlib.Path(common_dir) / suite_receipts.RECEIPTS_FILE
        before = self.origin_master()
        for row_text in ("[]", '{"tree": "abc"}'):
            with self.subTest(row=row_text):
                receipts_file.write_text(row_text + "\n")
                finished = self.land()
                self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
                self.assertIn("; repair or remove that row", finished.stdout)
                self.assertNotIn("Traceback", finished.stderr)
                self.assertFalse(self.marker.exists())
                self.assertEqual(self.origin_master(), before)

    def test_a_lane_outside_any_repository_stops_with_no_main_checkout(self):
        not_a_repo = self.tmp / "plain-folder"
        not_a_repo.mkdir()
        finished = subprocess.run(
            [sys.executable, str(self.land_script()), str(not_a_repo)], capture_output=True, text=True
        )
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertNotIn("detached", finished.stdout)
        self.assertIn("main checkout", finished.stdout)
        self.assertNotIn("Traceback", finished.stderr)

    def test_main_changed_during_the_suite_stops_before_the_push(self):
        self.write(self.lane, "shared.txt", "lane\n")
        self.git(self.lane, "commit", "-qam", "lane edit")
        self.push_from_elsewhere("elsewhere.txt", "e\n")
        before = self.origin_master()
        finished = self.land(suite=f"echo x > {self.main}/shared.txt")
        self.assertEqual(finished.returncode, 1)
        self.assertIn("shared.txt", finished.stdout)
        self.assertEqual(self.origin_master(), before)

    def test_suite_that_commits_in_the_lane_stops_before_the_push(self):
        self.lane_commit("lane.txt", "lane\n")
        before = self.origin_master()
        finished = self.land(suite="git commit --allow-empty -qm untested")
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("moved during the suite", finished.stdout)
        self.assertIn("rerun: ", finished.stdout)
        self.assertEqual(self.origin_master(), before)

    def test_suite_that_dirties_the_lane_stops_before_the_push(self):
        self.lane_commit("lane.txt", "lane\n")
        before = self.origin_master()
        finished = self.land(suite="echo x > untested.txt")
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("uncommitted changes", finished.stdout)
        self.assertEqual(self.origin_master(), before)

    def test_main_on_another_branch_stops_before_any_merge_or_push(self):
        self.lane_commit("lane.txt", "lane\n")
        self.push_from_elsewhere("elsewhere.txt", "e\n")
        before = self.origin_master()
        lane_head = self.git(self.lane, "rev-parse", "HEAD")
        self.git(self.main, "checkout", "-q", "-b", "side")
        finished = self.land()
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("side", finished.stdout)
        self.assertIn("master", finished.stdout)
        self.assertEqual(self.git(self.lane, "rev-parse", "HEAD"), lane_head)
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.origin_master(), before)

    def test_main_with_a_detached_head_stops(self):
        self.lane_commit("lane.txt", "lane\n")
        before = self.origin_master()
        self.git(self.main, "checkout", "-q", "--detach")
        finished = self.land()
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("detached", finished.stdout)
        self.assertEqual(self.origin_master(), before)

    def test_rerun_line_uses_resolved_paths_and_the_given_options(self):
        self.lane_commit("lane.txt", "lane\n")
        self.write_suite("exit 3")
        finished = subprocess.run(
            [sys.executable, str(self.land_script()), "lane", "--remote", "origin"],
            capture_output=True,
            text=True,
            cwd=self.tmp,
        )
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        rerun_line = next(line for line in finished.stdout.splitlines() if line.startswith("rerun: "))
        self.assertIn(str(self.lane), rerun_line)
        self.assertNotIn("--main", rerun_line)
        self.assertIn("--base master", rerun_line)
        self.assertIn("--remote origin", rerun_line)

    def test_git_failure_reading_the_receipt_is_a_git_step_not_a_row_repair(self):
        failure = suite_receipts.ReceiptError("git rev-parse failed in lane: boom")
        patched_check = unittest.mock.patch.object(land_lane.suite_receipt, "check", side_effect=failure)
        with patched_check, self.assertRaises(land_lane.GitStepError) as raised:
            land_lane.suite_receipt_covers_tree("lane", "origin/master")
        self.assertNotIn("repair or remove", str(raised.exception))

    def test_lane_already_up_to_date_with_no_proof_runs_the_suite(self):
        self.lane_commit("lane.txt", "lane\n")
        finished = self.land()
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertTrue(self.marker.exists())
        self.assertIn("no merge, suite ran", finished.stdout)
        self.assertEqual(self.origin_master(), self.git(self.lane, "rev-parse", "HEAD"))

    def test_green_receipt_skips_the_suite_with_no_merge(self):
        self.lane_commit("lane.txt", "lane\n")
        self.record_green_receipt()
        finished = self.land()
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertFalse(self.marker.exists())
        self.assertIn("suite skipped on receipt", finished.stdout)

    def test_green_receipt_for_the_merged_tree_skips_the_suite(self):
        self.lane_commit("lane.txt", "lane\n")
        self.push_from_elsewhere("elsewhere.txt", "e\n")
        self.git(self.lane, "fetch", "-q", "origin")
        self.git(self.lane, "merge", "-q", "--no-edit", "origin/master")
        self.record_green_receipt()
        # The lane already holds the merge, so the receipt on its tree is the proof.
        finished = self.land()
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertFalse(self.marker.exists())
        self.assertIn("suite skipped on receipt", finished.stdout)

    def test_exit_code_comes_from_the_pull_into_main(self):
        self.lane_commit("lane.txt", "lane\n")
        self.push_from_elsewhere("other.txt", "elsewhere\n")
        # main holds a local commit on other.txt, not a dirty edit, so the preflight passes
        # but the fast-forward-only pull refuses the diverged main.
        self.write(self.main, "other.txt", "dirty\n")
        self.git(self.main, "commit", "-qam", "local other")
        local_head = self.git(self.main, "rev-parse", "HEAD")
        finished = self.land()
        self.assertEqual(self.origin_master(), self.git(self.lane, "rev-parse", "HEAD"))
        output = finished.stdout + finished.stderr
        self.assertNotEqual(finished.returncode, 0, output)
        self.assertEqual((self.main / "other.txt").read_text(), "dirty\n")
        self.assertEqual(self.git(self.main, "rev-parse", "HEAD"), local_head)
        self.assertEqual(self.git(self.main, "stash", "list"), "")

    def test_help_exits_zero_and_bad_arguments_exit_two(self):
        helped = subprocess.run([sys.executable, str(self.land_script()), "--help"], capture_output=True, text=True)
        self.assertEqual(helped.returncode, 0)
        self.assertIn("Usage:", helped.stdout)
        bad = subprocess.run([sys.executable, str(self.land_script()), "--bogus"], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 2)


if __name__ == "__main__":
    unittest.main()
