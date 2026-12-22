"""Review credit and round-cap coverage tests for review/review_driver.py."""

import json
import os
import shlex
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_driver_test_support import (
    CORE,
    SCRIPT,
    SCRIPTED_CLAUDE,
    ReviewDriverHelpers,
    driver_module,
    graded,
    write_executable,
    write_text,
)
from toolkit_paths import LIB_DIR, REVIEW_DIR

sys.path.insert(0, str(LIB_DIR))
import fake_gh
import full_check_receipt
import receipt_repo
import review_credit

sys.path.insert(0, str(REVIEW_DIR))
import round_cap_coverage


class ReviewDriverCreditTest(ReviewDriverHelpers, unittest.TestCase):
    def test_clean_end_records_review_credit_the_push_check_reads(self):
        root, repo, env = self.subtract_repo()
        receipt_repo.plant_receipt(repo)

        proc = self.run_driver(root, repo, env)

        self.assertEqual(json.loads(proc.stdout)["credit"], "recorded")
        with mock.patch.dict(os.environ, {"HOME": env["HOME"]}):
            checked = review_credit.check_credit(repo, target=None)
        self.assertEqual(checked.status, review_credit.CREDIT_MATCHED)
        self.assertEqual(checked.record["by"], "driver-test")

    def test_a_review_measured_from_head_gives_the_merge_gate_no_branch_credit(self):
        root, repo = self.make_repo()
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a * b\n")
        self.git(repo, "commit", "-q", "-a", "-m", "unreviewed")
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a - b\n")
        env = self.scripted_env(root, FAKE_FINDINGS="[]")
        receipt_repo.plant_receipt(repo)
        self.assertEqual(json.loads(self.run_driver(root, repo, env, "--base", "HEAD").stdout)["credit"], "recorded")
        self.git(repo, "commit", "-q", "-a", "-m", "reviewed")

        self.assert_merge_gate_gives_no_branch_credit(repo, env)

    def test_clean_end_with_no_passed_full_check_records_no_credit(self):
        root, repo, env = self.subtract_repo()

        proc = self.run_driver(root, repo, env)

        result = json.loads(proc.stdout)
        self.assertEqual(result["reason"], "no_actionable_findings")
        self.assertNotEqual(result["credit"], "recorded")
        with mock.patch.dict(os.environ, {"HOME": env["HOME"]}):
            checked = review_credit.check_credit(repo, target=None)
        self.assertEqual(checked.status, review_credit.CREDIT_NO_RECORD)

    def test_an_agy_review_with_no_session_id_records_credit_by_the_driver(self):
        root, repo = self.make_repo()
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a - b\n")
        env = self.scripted_env(root, FAKE_FINDINGS="[]", REVIEW_GATE_DIR=os.path.join(root, "gate"))
        env.pop("CLAUDE_CODE_SESSION_ID")
        agy = os.path.join(root, "bin", "agy")
        write_executable(agy, SCRIPTED_CLAUDE)
        receipt_repo.plant_receipt(repo)

        proc = subprocess.run(
            [
                sys.executable,
                SCRIPT,
                "--harness",
                "agy",
                "--repo",
                repo,
                "--state",
                os.path.join(root, "state.json"),
                "--agents-dir",
                os.path.join(root, "agents"),
            ],
            capture_output=True,
            text=True,
            env=env,
        )

        self.assertEqual(json.loads(proc.stdout)["credit"], "recorded")
        with open(os.path.join(root, "gate", "credits.json"), encoding="utf-8") as handle:
            rows = [row for group in json.load(handle).values() for row in group]
        self.assertEqual([row["by"] for row in rows], ["review-driver/agy"])

    def credit_refusal_with_ci_runs(self, runs, criteria_run=True):
        """credit_refusal for a clean loop end whose full check deferred to CI, with `runs` as the gh run list."""
        _, repo = self.make_repo()
        receipt_repo.plant_receipt(repo, result="not run (CI)")
        head = self.git(repo, "rev-parse", "HEAD")
        entries = [fake_gh.run_list_entry(1, conclusion=conclusion, sha=head) for conclusion in runs]
        fake_gh.patch_path(self, stdout=json.dumps(entries))
        action = {"action": "done", "blocker": None, "open": [], "reason": "no_actionable_findings"}
        return driver_module().credit_refusal(action, repo, criteria_run)

    def test_a_check_deferred_to_ci_earns_no_credit_while_a_run_on_the_tree_failed(self):
        refusal = self.credit_refusal_with_ci_runs(["failure"])
        self.assertIn("the full check defers to CI", refusal)

    def test_a_check_deferred_to_ci_earns_credit_when_the_runs_on_the_tree_are_green(self):
        self.assertIsNone(self.credit_refusal_with_ci_runs(["success"]))

    def test_a_check_deferred_to_ci_earns_credit_without_criteria_and_is_refused_with_them(self):
        self.assertIsNone(self.credit_refusal_with_ci_runs([], criteria_run=False))
        refusal = self.credit_refusal_with_ci_runs([], criteria_run=True)
        self.assertIn("the full check defers to CI", refusal)

    def test_a_phase_review_deferred_to_ci_is_blocked_with_the_steps_to_a_ci_run(self):
        _, repo = self.make_repo()
        plan = os.path.join(repo, "spec.md")
        write_text(plan, "# Plan\n")
        base = self.git(repo, "rev-parse", "HEAD")
        log = os.path.join(repo, ".git", "targeted.log")
        run_id = full_check_receipt.start_targeted_evidence(repo, base, "spec.md", "1")
        tree = full_check_receipt.current_tree(repo, log)
        full_check_receipt.write_targeted_evidence(
            repo, run_id, log, tree, base, "spec.md", "1", False, deferred_to_ci=True
        )
        fake_gh.patch_path(self, stdout="[]")
        driver = driver_module()
        payload = {"reason": "no_actionable_findings"}
        target = driver.ReviewTarget(base, "spec.md", "1", "phase")

        driver.require_phase_evidence(payload, repo, target, base)

        self.assertIn("push the branch", payload["blocker"])

    def test_zero_findings_end_runs_the_check_and_records_credit_without_a_planted_receipt(self):
        root, repo, env = self.subtract_repo()

        proc = self.run_driver(root, repo, env, "--check", self.fake_full_check(root, repo))

        result = json.loads(proc.stdout)
        self.assertEqual(result["reason"], "no_actionable_findings")
        self.assertEqual(result["credit"], "recorded")

    def test_zero_findings_end_records_credit_when_the_setting_skipped_the_check(self):
        root, repo, env = self.subtract_repo()
        check = self.fake_full_check(root, repo, skipped_by_setting=True)

        proc = self.run_driver(root, repo, env, "--check", check)

        self.assertEqual(json.loads(proc.stdout)["credit"], "recorded")

    def test_branch_exit_cannot_credit_a_setting_skip_while_ci_is_queued(self):
        root, repo = self.make_repo()
        head = self.git(repo, "rev-parse", "HEAD")
        run = fake_gh.run_list_entry(1, status="queued", conclusion="", sha=head)
        run["event"] = "push"
        fake_gh.patch_path(self, stdout=json.dumps([run]))
        check = self.fake_full_check(root, repo, skipped_by_setting=True)
        subprocess.run(shlex.split(check), check=True)
        credit = subprocess.run(
            [
                sys.executable,
                str(REVIEW_DIR / "loop_credit.py"),
                "record",
                repo,
                "--base",
                head,
                "--reason",
                "no_actionable_findings",
                "--scope",
                "branch-exit",
                "--reviewers",
                "code-reviewer",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(credit.returncode, 1, credit.stdout + credit.stderr)

    def test_record_emits_parseable_credit_command_with_separate_reviewers(self):
        _, repo = self.make_repo()
        head = self.git(repo, "rev-parse", "HEAD")
        first = subprocess.run(
            [
                sys.executable,
                str(REVIEW_DIR / "loop_credit.py"),
                "record",
                repo,
                "--base",
                head,
                "--reason",
                "no_actionable_findings",
                "--scope",
                "branch-exit",
                "--reviewers",
                "code-reviewer",
                "test-reviewer",
                "--criteria-run",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(first.returncode, 1, first.stderr)
        first_payload = json.loads(first.stdout)
        retry_argv = shlex.split(first_payload["credit_command"])[2:]
        self.assertEqual(
            retry_argv,
            [
                "record",
                repo,
                "--base",
                head,
                "--reason",
                "no_actionable_findings",
                "--scope",
                "branch-exit",
                "--reviewers",
                "code-reviewer",
                "test-reviewer",
                "--criteria-run",
            ],
        )
        retried = subprocess.run(
            [sys.executable, str(REVIEW_DIR / "loop_credit.py"), *retry_argv],
            capture_output=True,
            text=True,
        )
        self.assertEqual(retried.returncode, 1, retried.stderr)
        self.assertEqual(json.loads(retried.stdout)["credit_command"], first_payload["credit_command"])

    def round_capped_setting_skipped_repo(self):
        """(root, repo) of a loop that hit its round cap on a check the suites-on-GitHub setting skipped."""
        root, repo = self.make_repo()
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a - b\n")
        state = os.path.join(root, "state.json")
        subprocess.run(
            [
                sys.executable,
                str(CORE),
                "start",
                "--repo",
                repo,
                "--base",
                "HEAD",
                "--state",
                state,
                "--max-rounds",
                "1",
            ],
            check=True,
            capture_output=True,
        )
        findings = os.path.join(root, "findings.json")
        finding = graded({"file": "app.py", "line": 2, "severity": "fix", "title": "Wrong op", "detail": "+"})
        write_text(findings, json.dumps({"findings": [finding]}))
        subprocess.run(
            [sys.executable, str(CORE), "record", "--state", state, "--in", findings], check=True, capture_output=True
        )
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b  # ok\n")
        subprocess.run([sys.executable, str(CORE), "verify", "--state", state], check=True, capture_output=True)
        run_id = full_check_receipt.write_started_row(repo, "make test", "make test")
        tree = full_check_receipt.current_tree(repo)
        full_check_receipt.write_finished_row(
            repo,
            run_id,
            "not run (skipped by the suites-on-GitHub setting)",
            0,
            False,
            False,
            True,
            tree,
            "",
            skipped=True,
            skipped_by="setting",
        )
        return root, repo

    def test_round_cap_on_a_setting_skipped_check_is_credited_only_once_a_suite_run_covers_the_tree(self):
        root, repo = self.round_capped_setting_skipped_repo()
        env = self.scripted_env(root)
        write_executable(os.path.join(root, "bin", "gh"), "#!/bin/sh\necho 'no GitHub here' >&2\nexit 1\n")

        refused = json.loads(self.run_driver(root, repo, env, "--resume").stdout)

        self.assertEqual(refused["reason"], "max_rounds_reached")
        self.assertIn("--resume", refused["credit"])
        suite_receipt = str(Path(SCRIPT).resolve().parents[1] / "tools" / "suite_receipt.py")
        suite_tree = subprocess.run(
            [sys.executable, suite_receipt, "tree", repo], check=True, capture_output=True, text=True
        ).stdout.strip()
        summary = os.path.join(root, "summary.json")
        write_text(summary, json.dumps({"tests": 3, "failed_files": []}))
        subprocess.run(
            [
                sys.executable,
                suite_receipt,
                "record",
                repo,
                "--tree",
                suite_tree,
                "--exit",
                "0",
                "--scope",
                "full",
                "--summary",
                summary,
            ],
            check=True,
            capture_output=True,
        )

        credited = json.loads(self.run_driver(root, repo, env, "--resume").stdout)

        self.assertEqual(credited["credit"], "recorded")
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a * b\n")

        moved = self.run_driver(root, repo, env, "--resume")

        self.assertEqual(moved.returncode, 0, moved.stderr)
        self.assertIn("starting a new run", moved.stderr)

    def test_round_cap_is_credited_on_a_ci_gate_check_and_refused_on_a_check_that_found_nothing_to_run(self):
        root, repo = self.round_capped_setting_skipped_repo()
        env = self.scripted_env(root)
        tree = full_check_receipt.current_tree(repo)
        cases = (
            ("not run (no check found; the coder's scoped tests stand)", False, False),
            ("not run (CI gate: https://example.test/runs/7)", True, True),
        )
        for result, ci_gate, credited in cases:
            with self.subTest(result=result):
                run_id = full_check_receipt.write_started_row(repo, None, None)
                full_check_receipt.write_finished_row(
                    repo, run_id, result, 0, False, ci_gate, True, tree, "", ci_gate=ci_gate
                )

                ended = json.loads(self.run_driver(root, repo, env, "--resume").stdout)

                self.assertEqual(ended["reason"], "max_rounds_reached")
                self.assertIs(ended["credit"] == "recorded", credited)

    def test_round_cap_on_a_setting_skipped_check_is_credited_when_a_green_github_run_covers_head(self):
        root, repo = self.round_capped_setting_skipped_repo()
        subprocess.run(
            ["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qam", "the fix"],
            check=True,
            capture_output=True,
        )
        head = self.git(repo, "rev-parse", "HEAD")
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
        env = self.scripted_env(root)
        write_executable(
            os.path.join(root, "bin", "gh"),
            f"#!/bin/sh\ncase \"$2\" in\n  list) echo '{json.dumps(listed)}' ;;\n"
            f"  view) echo '{json.dumps(viewed)}' ;;\n  *) exit 1 ;;\nesac\n",
        )

        credited = json.loads(self.run_driver(root, repo, env, "--resume").stdout)

        self.assertEqual(credited["credit"], "recorded")

    def test_round_cap_on_a_passed_check_is_refused_once_the_tree_moved_past_it(self):
        _, repo = self.make_repo()
        receipt_repo.plant_receipt(repo)
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a * b\n")

        self.assertIsNotNone(round_cap_coverage.round_cap_coverage_problem(repo))

    def round_cap_problem_with_ci_runs(self, runs):
        """round_cap_coverage_problem for a check deferred to CI, with `runs` as the gh run list."""
        _, repo = self.make_repo()
        receipt_repo.plant_receipt(repo, result="not run (CI)")
        head = self.git(repo, "rev-parse", "HEAD")
        entries = [fake_gh.run_list_entry(1, conclusion=conclusion, sha=head) for conclusion in runs]
        fake_gh.patch_path(self, stdout=json.dumps(entries))
        return round_cap_coverage.round_cap_coverage_problem(repo)

    def test_round_cap_on_a_check_deferred_to_ci_is_refused_while_a_run_on_the_tree_failed(self):
        problem = self.round_cap_problem_with_ci_runs(["failure"])
        self.assertEqual(problem, round_cap_coverage.NO_PASSED_CHECK)

    def test_round_cap_on_a_check_deferred_to_ci_is_covered_when_the_runs_on_the_tree_are_green(self):
        self.assertIsNone(self.round_cap_problem_with_ci_runs(["success"]))

    def test_coder_skipping_every_finding_ends_credited_with_a_passed_check(self):
        root, repo = self.make_repo()
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a - b\n")
        finding = graded({"file": "app.py", "line": 2, "severity": "fix", "title": "Wrong op", "detail": "?"})
        env = self.scripted_env(root, FAKE_FINDINGS=json.dumps([finding]), FAKE_CODER_REPLY="SKIPPED 1: false positive")
        receipt_repo.plant_receipt(repo)

        result = json.loads(self.run_driver(root, repo, env).stdout)

        self.assertEqual(result["reason"], "all_fixes_skipped")
        self.assertEqual(len(result["skipped"]), 1)
        self.assertEqual(result["credit"], "recorded")


if __name__ == "__main__":
    unittest.main()
