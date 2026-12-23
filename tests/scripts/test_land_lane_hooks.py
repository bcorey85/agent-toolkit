"""Tests for land_lane.py pull forms, check_pass hook and GitHub test source."""

import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from gh_stub import FAILED, GREEN, GhStub, listing, run_entry
from land_lane_test_support import LandLaneFixture
from toolkit_paths import LIB_DIR, TOOLS_DIR

if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
import full_check_receipt
import github_run
import land_lane


class PullFormTest(unittest.TestCase):
    def test_the_main_pull_is_fast_forward_only_and_the_lane_pull_keeps_no_stash(self):
        recorded = []
        commit = "a" * 40
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        fetch_head = pathlib.Path(temporary.name) / "FETCH_HEAD"

        def record(args, **_options):
            recorded.append(list(args))
            output = ""
            if args[3:] == ["fetch"]:
                fetch_head.write_text(f"{commit}\t\tbranch 'master' of origin\n")
            elif args[-1] == "FETCH_HEAD":
                output = f"{fetch_head}\n"
            return subprocess.CompletedProcess(args, 0, output, "")

        with unittest.mock.patch.object(land_lane.subprocess, "run", side_effect=record):
            land_lane.pull_main("/m")
            self.assertEqual(
                [args for args in recorded if not (args[3] == "rev-parse" and args[-1] in {"@{u}", "FETCH_HEAD"})],
                [
                    ["git", "-C", "/m", "fetch"],
                    ["git", "-C", "/m", "merge", "--ff-only", "--no-autostash", "--no-overwrite-ignore", commit],
                ],
            )
            land_lane.pull_checkout("/l")
            self.assertEqual(recorded[-1], ["git", "-C", "/l", "pull", "--rebase=merges", "--no-autostash"])


class HookAndSourceTest(LandLaneFixture):
    """The check_pass hook point and the test source, with the script as the tree holds it (GitHub source)."""

    def setUp(self):
        super().setUp()
        self.gh = GhStub(self.tmp / "gh")
        environment = {**self.gh.environment(), "MERGE_GATE_RUN_TIMEOUT": "0"}
        patcher = unittest.mock.patch.dict(os.environ, environment)
        patcher.start()
        self.addCleanup(patcher.stop)

    def land_in_process(self, check_pass):
        return land_lane.land(
            str(self.lane), str(self.main), "origin", "master", check_pass=check_pass, test_source=land_lane.LOCAL_SUITE
        )

    def test_check_pass_runs_once_per_pass_with_the_lane_state(self):
        self.lane_commit("lane.txt", "lane\n")
        calls = []

        def check_pass(lane, remote_base, vouched, _repo):
            calls.append((lane, remote_base, vouched))

        landed = self.land_in_process(check_pass)
        self.assertEqual(len(calls), 1)
        lane, remote_base, vouched = calls[0]
        self.assertEqual((lane, remote_base), (str(self.lane), "origin/master"))
        self.assertEqual(vouched, land_lane.LaneState(head=self.git(self.lane, "rev-parse", "HEAD"), branch="lane"))
        self.assertEqual(landed.commit, vouched.head)
        self.assertTrue(self.marker.exists())

    def test_check_pass_runs_again_after_a_rejected_push(self):
        self.lane_commit("lane.txt", "lane\n")
        calls = []

        def check_pass(lane, remote_base, vouched, _repo):
            calls.append(vouched.head)
            if len(calls) == 1:
                self.push_from_elsewhere("elsewhere.txt", "e\n")

        landed = self.land_in_process(check_pass)
        self.assertEqual(len(calls), 2)
        self.assertNotEqual(calls[0], calls[1])
        self.assertEqual(self.origin_master(), landed.commit)

    def test_a_land_error_from_check_pass_stops_before_the_suite_and_the_push(self):
        self.lane_commit("lane.txt", "lane\n")
        before = self.origin_master()

        def check_pass(lane, remote_base, vouched, _repo):
            raise land_lane.LandError("a check failed")

        with self.assertRaises(land_lane.LandError):
            self.land_in_process(check_pass)
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.origin_master(), before)

    def test_a_green_run_lands_with_no_suite_and_the_lane_branch_goes_first(self):
        self.lane_commit("lane.txt", "lane\n")
        self.gh.set_state(list=[listing(run_entry(5, GREEN))])
        finished = self.land()
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        head = self.git(self.lane, "rev-parse", "HEAD")
        self.assertIn(
            f"land_lane: no merge, script-tests.yml green on {head[:7]}; "
            f"script-tests.yml green on master {head[:7]}; pushed {head[:7]}",
            finished.stdout,
        )
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.git(self.remote, "rev-parse", "lane"), head)
        self.assertEqual(self.origin_master(), head)

    def test_a_run_list_failure_with_a_5xx_is_tried_again_and_the_lane_lands(self):
        self.lane_commit("lane.txt", "lane\n")
        bad_gateway = {"runs": [], "exit": 1, "stderr": "HTTP 502: Bad Gateway"}
        self.gh.set_state(list=[bad_gateway, listing(run_entry(5, GREEN))])
        no_wait = unittest.mock.patch.object(github_run, "GH_RETRY_SECONDS", (0, 0, 0))
        with no_wait, unittest.mock.patch.dict(os.environ, {"MERGE_GATE_RUN_TIMEOUT": "60"}):
            land_lane.land(str(self.lane), str(self.main), "origin", "master")
        self.assertEqual(self.origin_master(), self.git(self.lane, "rev-parse", "HEAD"))

    def test_a_red_run_stops_before_the_push(self):
        self.lane_commit("lane.txt", "lane\n")
        before = self.origin_master()
        self.gh.set_state(list=[listing(run_entry(5, FAILED))])
        finished = self.land()
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("failure", finished.stdout)
        self.assertIn("rerun: ", finished.stdout)
        self.assertEqual(self.origin_master(), before)

    def test_a_green_suite_receipt_does_not_land_without_a_run(self):
        self.lane_commit("lane.txt", "lane\n")
        self.record_green_receipt()
        before = self.origin_master()
        self.gh.set_state(list=[listing()], after_dispatch=[listing()])
        finished = self.land()
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("no script-tests.yml run appeared", finished.stdout)
        self.assertNotIn("receipt", finished.stdout)
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.origin_master(), before)

    def record_full_check(self, ci=False, skipped=False):
        """A passed full-check run for the lane tree as it stands, written through full_check_receipt."""
        lane = str(self.lane)
        run_id = full_check_receipt.write_started_row(lane, "tests/run.sh", "tests/run.sh")
        tree = full_check_receipt.current_fingerprint(lane)
        full_check_receipt.write_finished_row(lane, run_id, "passed", 0, False, ci, True, tree, "", skipped=skipped)

    def test_neither_a_ci_gate_nor_a_skipped_full_check_lands_without_a_run(self):
        self.lane_commit("lane.txt", "lane\n")
        before = self.origin_master()
        cases = {"ci": {"ci": True}, "skipped": {"skipped": True}}
        for label, options in cases.items():
            with self.subTest(label=label):
                self.record_full_check(**options)
                self.gh.set_state(list=[listing()], after_dispatch=[listing()])
                finished = self.land()
                self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
                self.assertIn("no script-tests.yml run appeared", finished.stdout)
                self.assertNotIn("receipt", finished.stdout)
                self.assertEqual(self.origin_master(), before)

    def test_a_refused_dispatch_stops_land_lane_with_the_run_text_and_a_rerun_line(self):
        self.lane_commit("lane.txt", "lane\n")
        before = self.origin_master()
        self.gh.set_state(list=[listing()], dispatch_exit=1, dispatch_stderr="no workflow_dispatch")
        finished = self.land()
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("cannot be started", finished.stdout)
        self.assertIn("rerun: ", finished.stdout)
        self.assertEqual(self.origin_master(), before)

    def test_a_merge_conflict_stops_before_any_run_is_read(self):
        self.write(self.lane, "shared.txt", "lane\n")
        self.git(self.lane, "commit", "-qam", "lane edit")
        self.push_from_elsewhere("shared.txt", "elsewhere\n")
        before = self.origin_master()
        finished = self.land()
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("merge left in progress", finished.stdout)
        self.assertEqual(self.gh.calls(), [])
        self.assertEqual(self.origin_master(), before)

    def test_a_lane_that_moves_during_the_run_wait_stops_before_the_push(self):
        self.lane_commit("lane.txt", "lane\n")
        before = self.origin_master()
        move = f"git -C {self.lane} commit --allow-empty -qm untested"
        self.gh.set_state(list=[listing(run_entry(5, GREEN))], hooks={"1": move})
        finished = self.land()
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("moved during the suite or the GitHub run", finished.stdout)
        self.assertIn("nothing was pushed to the base branch", finished.stdout)
        self.assertEqual(self.origin_master(), before)

    def test_a_rejected_push_goes_round_again_with_the_github_source(self):
        self.lane_commit("lane.txt", "lane\n")
        other = self.tmp / "mover-clone"
        mover = (
            f"git clone -q {self.remote} {other} && cd {other} && echo x > moved.txt && git add moved.txt && "
            "git commit -qm moved && git push -q origin HEAD:master"
        )
        self.gh.set_state(list=[listing(run_entry(5, GREEN))], hooks={"1": mover})
        finished = self.land()
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertEqual(self.origin_master(), self.git(self.lane, "rev-parse", "HEAD"))
        self.assertIn("moved.txt", self.git(self.remote, "ls-tree", "--name-only", "master").split())

    def test_the_other_stops_behave_as_before_with_the_github_source(self):
        self.lane_commit("lane.txt", "lane\n")
        self.write(self.lane, "dirty.txt", "x\n")
        finished = self.land()
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("uncommitted changes", finished.stdout)
        self.assertEqual(self.gh.calls(), [])
        (self.lane / "dirty.txt").unlink()
        self.git(self.main, "checkout", "-q", "--detach")
        finished = self.land()
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("detached", finished.stdout)
        self.assertEqual(self.gh.calls(), [])

    def test_a_local_edit_in_main_to_a_lane_file_stops_before_any_run_is_read(self):
        self.write(self.lane, "shared.txt", "lane\n")
        self.git(self.lane, "commit", "-qam", "lane edit")
        self.write(self.main, "shared.txt", "dirty\n")
        before = self.origin_master()
        finished = self.land()
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("shared.txt", finished.stdout)
        self.assertEqual(self.gh.calls(), [])
        self.assertEqual(self.origin_master(), before)

    def test_main_on_another_branch_stops_before_any_run_is_read(self):
        self.lane_commit("lane.txt", "lane\n")
        before = self.origin_master()
        self.git(self.main, "checkout", "-q", "-b", "side")
        finished = self.land()
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("side", finished.stdout)
        self.assertIn("master", finished.stdout)
        self.assertEqual(self.gh.calls(), [])
        self.assertEqual(self.origin_master(), before)

    def test_branch_tracking_docs_plans_stops_before_push_with_rm_cached_command(self):
        (self.lane / "docs/plans/old").mkdir(parents=True, exist_ok=True)
        self.lane_commit("docs/plans/old/plan.md", "# old plan\n")
        before = self.origin_master()
        finished = self.land()
        self.assertEqual(finished.returncode, 1, finished.stdout + finished.stderr)
        self.assertIn("docs/plans", finished.stdout)
        self.assertIn("rm -r --cached docs/plans", finished.stdout)
        self.assertEqual(self.gh.calls(), [])
        self.assertEqual(self.origin_master(), before)


if __name__ == "__main__":
    unittest.main()
