"""Checks for review/loop_credit.py: which clean loop ends record review credit, and the round-cap coverage rule."""

import json
import os
import pathlib
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import toolkit_paths

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
sys.path.insert(0, str(toolkit_paths.REVIEW_DIR))
sys.path.insert(0, str(toolkit_paths.TOOLS_DIR))
import fake_gh
import full_check_receipt
import loop_credit
import merge_gate
import receipt_repo
import review_credit
import round_cap_coverage

LOOP_CREDIT = str(toolkit_paths.REVIEW_DIR / "loop_credit.py")
SUITE_RECEIPT = str(toolkit_paths.TOOLS_DIR / "suite_receipt.py")
SKIPPED_BY_SETTING_RESULT = "not run (skipped by the suites-on-GitHub setting)"


class LoopCreditCase(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, scratch, ignore_errors=True)
        self.root = pathlib.Path(scratch)
        self.repo = str(self.root / "repo")
        os.mkdir(self.repo)
        environment = {
            **os.environ,
            "HOME": str(self.root / "home"),
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_SYSTEM": os.devnull,
        }
        environment.pop("REVIEW_GATE_DIR", None)
        patcher = mock.patch.dict(os.environ, environment, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.com")
        self.git("config", "user.name", "Test")
        self.write("app.py", "def add(a, b):\n    return a + b\n")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "init")
        self.git("update-ref", "refs/remotes/origin/master", "HEAD")
        self.head = self.git("rev-parse", "HEAD")
        self.edit_app("-")

    def git(self, *args):
        done = subprocess.run(["git", "-C", self.repo, *args], check=True, capture_output=True, text=True)
        return done.stdout.strip()

    def write(self, name, text):
        pathlib.Path(self.repo, name).write_text(text)

    def edit_app(self, operator):
        self.write("app.py", f"def add(a, b):\n    return a {operator} b\n")

    def record(self, reason=loop_credit.NO_ACTIONABLE_FINDINGS, base="HEAD"):
        return loop_credit.record_credit(self.repo, base, reason, "loop-test")

    def record_branch_exit(self, reviewed_tree):
        argv = ["record", self.repo, "--base", self.head, "--reason", loop_credit.NO_ACTIONABLE_FINDINGS]
        review = ["--scope", "branch-exit", "--reviewers", "code-reviewer", "--reviewed-tree", reviewed_tree]
        return subprocess.run([sys.executable, LOOP_CREDIT, *argv, *review], capture_output=True, text=True)

    def plant_skipped_by_setting(self):
        run_id = full_check_receipt.write_started_row(self.repo, "make test", "make test")
        tree = full_check_receipt.current_fingerprint(self.repo)
        full_check_receipt.write_finished_row(
            self.repo,
            run_id,
            SKIPPED_BY_SETTING_RESULT,
            0,
            False,
            False,
            True,
            tree,
            "",
            skipped=True,
            skipped_by="setting",
        )


class RecordCreditTest(LoopCreditCase):
    def test_clean_end_records_review_credit_the_push_check_reads(self):
        receipt_repo.plant_receipt(self.repo)

        self.assertEqual(self.record(), "recorded")

        checked = review_credit.check_credit(self.repo, target=None)
        self.assertEqual(checked.status, review_credit.CREDIT_MATCHED)
        self.assertEqual(checked.record["by"], "loop-test")

    def test_a_review_measured_from_head_gives_the_merge_gate_no_branch_credit(self):
        self.edit_app("*")
        self.git("commit", "-q", "-a", "-m", "unreviewed")
        self.edit_app("-")
        receipt_repo.plant_receipt(self.repo)
        self.assertEqual(self.record(), "recorded")
        self.git("commit", "-q", "-a", "-m", "reviewed")
        head = self.git("rev-parse", "HEAD")

        credit = merge_gate.read_branch_credit(self.repo)
        checked = merge_gate.check_verify_branch(credit, head, self.repo, "origin/master", head)

        self.assertEqual(len(checked.details), 1)
        self.assertIn("does not contain", checked.details[0])

    def test_clean_end_with_no_passed_full_check_records_no_credit(self):
        self.assertNotEqual(self.record(), "recorded")

        checked = review_credit.check_credit(self.repo, target=None)
        self.assertEqual(checked.status, review_credit.CREDIT_NO_RECORD)

    def test_every_finding_skipped_is_credited_with_a_passed_check(self):
        receipt_repo.plant_receipt(self.repo)

        self.assertEqual(self.record(loop_credit.ALL_FIXES_SKIPPED), "recorded")

    def test_every_ask_rejected_is_credited_with_a_passed_check(self):
        receipt_repo.plant_receipt(self.repo)

        self.assertEqual(self.record("all_asks_rejected"), "recorded")

    def test_a_check_the_setting_skipped_is_credited_outside_branch_exit(self):
        self.plant_skipped_by_setting()

        self.assertEqual(self.record(), "recorded")

    def test_branch_exit_cannot_credit_a_setting_skip_while_ci_is_queued(self):
        self.git("checkout", "-q", "app.py")
        run = fake_gh.run_list_entry(1, status="queued", conclusion="", sha=self.head)
        run["event"] = "push"
        fake_gh.patch_path(self, stdout=json.dumps([run]))
        self.plant_skipped_by_setting()

        credit = self.record_branch_exit(self.git("rev-parse", "HEAD^{tree}"))

        self.assertEqual(credit.returncode, 1, credit.stdout + credit.stderr)

    def test_branch_exit_credits_only_the_code_the_last_review_read(self):
        self.git("commit", "-q", "-a", "-m", "reviewed")
        reviewed = self.git("rev-parse", "HEAD^{tree}")
        self.edit_app("*")
        receipt_repo.plant_receipt(self.repo)

        unreviewed = self.record_branch_exit(reviewed)

        self.assertEqual(unreviewed.returncode, 1, unreviewed.stdout + unreviewed.stderr)
        self.assertIn("app.py", unreviewed.stdout)

        self.git("checkout", "-q", "app.py")
        receipt_repo.plant_receipt(self.repo)
        credited = self.record_branch_exit(reviewed)
        self.assertEqual(credited.returncode, 0, credited.stdout + credited.stderr)

    def test_record_emits_parseable_credit_command_with_separate_reviewers(self):
        argv = [
            "record",
            self.repo,
            "--base",
            self.head,
            "--reason",
            "no_actionable_findings",
            "--scope",
            "branch-exit",
            "--reviewers",
            "code-reviewer",
            "test-reviewer",
            "--criteria-run",
        ]
        first = subprocess.run([sys.executable, LOOP_CREDIT, *argv], capture_output=True, text=True)
        self.assertEqual(first.returncode, 1, first.stderr)
        first_payload = json.loads(first.stdout)
        retry_argv = shlex.split(first_payload["credit_command"])[2:]
        self.assertEqual(retry_argv, argv)

        retried = subprocess.run([sys.executable, LOOP_CREDIT, *retry_argv], capture_output=True, text=True)

        self.assertEqual(retried.returncode, 1, retried.stderr)
        self.assertEqual(json.loads(retried.stdout)["credit_command"], first_payload["credit_command"])


class CiDeferredCreditTest(LoopCreditCase):
    def refusal_with_ci_runs(self, runs, criteria_run=True):
        """reason_refusal for a clean loop end whose full check deferred to CI, with `runs` as the gh run list."""
        receipt_repo.plant_receipt(self.repo, result="not run (CI)")
        entries = [fake_gh.run_list_entry(1, conclusion=conclusion, sha=self.head) for conclusion in runs]
        fake_gh.patch_path(self, stdout=json.dumps(entries))
        return loop_credit.reason_refusal(self.repo, loop_credit.NO_ACTIONABLE_FINDINGS, criteria_run)

    def setUp(self):
        super().setUp()
        self.git("checkout", "-q", "app.py")

    def test_a_check_deferred_to_ci_earns_no_credit_while_a_run_on_the_tree_failed(self):
        refusal = self.refusal_with_ci_runs(["failure"])
        self.assertIn("the full check defers to CI", refusal)

    def test_a_check_deferred_to_ci_earns_credit_when_the_runs_on_the_tree_are_green(self):
        self.assertIsNone(self.refusal_with_ci_runs(["success"]))

    def test_a_check_deferred_to_ci_earns_credit_without_criteria_and_is_refused_with_them(self):
        self.assertIsNone(self.refusal_with_ci_runs([], criteria_run=False))
        refusal = self.refusal_with_ci_runs([], criteria_run=True)
        self.assertIn("the full check defers to CI", refusal)


class RoundCapCreditTest(LoopCreditCase):
    def record_at_round_cap(self):
        return self.record(loop_credit.MAX_ROUNDS_REACHED)

    def test_a_setting_skipped_check_is_credited_only_once_a_suite_run_covers_the_tree(self):
        self.plant_skipped_by_setting()
        fake_gh.patch_path(self, stderr="no GitHub here", code=1)

        self.assertIn("loop_credit.py record", self.record_at_round_cap())

        tree = subprocess.run(
            [sys.executable, SUITE_RECEIPT, "tree", self.repo], check=True, capture_output=True, text=True
        ).stdout.strip()
        summary = self.root / "summary.json"
        summary.write_text(json.dumps({"tests": 3, "failed_files": []}))
        record_argv = ["record", self.repo, "--tree", tree, "--exit", "0", "--scope", "full", "--summary", str(summary)]
        subprocess.run([sys.executable, SUITE_RECEIPT, *record_argv], check=True, capture_output=True)

        self.assertEqual(self.record_at_round_cap(), "recorded")

    def test_credited_on_a_ci_gate_check_and_refused_on_a_check_that_found_nothing_to_run(self):
        tree = full_check_receipt.current_fingerprint(self.repo)
        cases = (
            ("not run (no check found; the coder's scoped tests stand)", False, False),
            ("not run (CI gate: https://example.test/runs/7)", True, True),
            ("passed (lint only; no test result)", False, True),
        )
        for result, ci_gate, credited in cases:
            with self.subTest(result=result):
                run_id = full_check_receipt.write_started_row(self.repo, None, None)
                full_check_receipt.write_finished_row(
                    self.repo, run_id, result, 0, False, ci_gate, True, tree, "", ci_gate=ci_gate
                )

                self.assertIs(self.record_at_round_cap() == "recorded", credited)

    def test_a_setting_skipped_check_is_credited_when_a_green_github_run_covers_head(self):
        self.plant_skipped_by_setting()
        self.git("commit", "-q", "-am", "the fix")
        head = self.git("rev-parse", "HEAD")
        listed = [
            {
                "databaseId": 42,
                "headSha": head,
                "event": "push",
                "status": "completed",
                "conclusion": "success",
                "url": "https://example.test/runs/42",
            }
        ]
        viewed = {"status": "completed", "conclusion": "success", "headSha": head}
        answers = (
            f"case \"$2\" in\n  list) echo '{json.dumps(listed)}'; exit 0 ;;\n"
            f"  view) echo '{json.dumps(viewed)}'; exit 0 ;;\n  *) exit 1 ;;\nesac\n"
        )
        fake_gh.patch_path(self, body_prefix=answers)

        self.assertEqual(self.record_at_round_cap(), "recorded")

    def test_a_passed_check_is_refused_once_the_tree_moved_past_it(self):
        receipt_repo.plant_receipt(self.repo)
        self.edit_app("*")

        self.assertIsNotNone(round_cap_coverage.round_budget_coverage_problem(self.repo))

    def coverage_problem_with_ci_runs(self, runs):
        """round_budget_coverage_problem for a check deferred to CI, with `runs` as the gh run list."""
        self.git("checkout", "-q", "app.py")
        receipt_repo.plant_receipt(self.repo, result="not run (CI)")
        entries = [fake_gh.run_list_entry(1, conclusion=conclusion, sha=self.head) for conclusion in runs]
        fake_gh.patch_path(self, stdout=json.dumps(entries))
        return round_cap_coverage.round_budget_coverage_problem(self.repo)

    def test_a_check_deferred_to_ci_is_refused_while_a_run_on_the_tree_failed(self):
        problem = self.coverage_problem_with_ci_runs(["failure"])
        self.assertEqual(problem, round_cap_coverage.NO_PASSED_CHECK)

    def test_a_check_deferred_to_ci_is_covered_when_the_runs_on_the_tree_are_green(self):
        self.assertIsNone(self.coverage_problem_with_ci_runs(["success"]))


if __name__ == "__main__":
    unittest.main()
