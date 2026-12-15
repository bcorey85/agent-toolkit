"""Base-commit resolution tests for review/review_driver.py."""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_driver_test_support import (
    ReviewDriverHelpers,
    driver_module,
    write_text,
)
from toolkit_paths import LIB_DIR

sys.path.insert(0, str(LIB_DIR))
import receipt_repo
import review_credit


class ReviewDriverBaseTest(ReviewDriverHelpers, unittest.TestCase):
    def test_base_flag_reviews_the_commits_since_that_ref(self):
        root, repo = self.make_repo()
        self.commit_file(repo, "second.py", "VALUE = 2\n", "second")
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a - b\n")
        env = self.scripted_env(root, FAKE_FINDINGS="[]")

        self.run_driver(root, repo, env, "--base", "HEAD~1")

        state = self.read_state(root)
        rev_parse = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD~1"], capture_output=True, text=True)
        parent = rev_parse.stdout.strip()
        self.assertEqual(state["base_commit"], parent)
        self.assertIn("second.py", state["diff"]["files"])

    def test_no_base_on_a_clean_tree_reviews_the_whole_branch_from_its_merge_base_with_the_default_branch(self):
        root, repo = self.make_repo()
        reviewed_base = self.git(repo, "rev-parse", "HEAD")
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a - b\n")
        env = self.scripted_env(root, FAKE_FINDINGS="[]")
        receipt_repo.plant_receipt(repo)
        first = json.loads(self.run_driver(root, repo, env).stdout)
        self.assertEqual(first["credit"], "recorded")
        self.commit_file(repo, "second.py", "VALUE = 2\n", "second")
        head = self.git(repo, "rev-parse", "HEAD")

        self.run_driver(root, repo, env, "--state", os.path.join(root, "second-state.json"))

        state = self.read_state(root, "second-state.json")
        self.assertNotEqual(state["base_commit"], head)
        self.assertEqual(state["base_commit"], reviewed_base)
        self.assertIn("second.py", state["diff"]["files"])

    def test_after_a_conflicted_merge_of_master_the_default_base_is_the_branch_merge_base(self):
        root, repo = self.make_repo()
        git = ["git", "-C", repo]
        first = self.git(repo, "rev-parse", "HEAD")
        self.git(repo, "checkout", "-q", "-b", "feature")
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a * b\n")
        self.git(repo, "commit", "-q", "-a", "-m", "feature change")
        env = self.scripted_env(root, FAKE_FINDINGS="[]")
        with mock.patch.dict(os.environ, {"HOME": env["HOME"]}):
            self.assertIsNotNone(review_credit.write_credit(repo, target="HEAD"))
            subprocess.run([*git, "checkout", "-q", "-b", "upstream", first], check=True)
            write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a - b\n")
            self.git(repo, "commit", "-q", "-a", "-m", "master change")
            self.git(repo, "update-ref", "refs/remotes/origin/master", "HEAD")
            self.git(repo, "checkout", "-q", "feature")
            merged = subprocess.run([*git, "merge", "-q", "--no-edit", "origin/master"], capture_output=True)
            self.assertNotEqual(merged.returncode, 0)
            write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a % b\n")
            self.git(repo, "commit", "-q", "-a", "-m", "resolve the conflict")
            merge_base = subprocess.run(
                [*git, "merge-base", "origin/master", "HEAD"], check=True, capture_output=True, text=True
            ).stdout.strip()
            driver = driver_module()
            self.assertEqual(review_credit.check_credit(repo).status, review_credit.CREDIT_CHANGED)
            resolved = driver.resolved_base(repo, merge_base).used

        proc = self.run_driver(root, repo, env)

        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("cannot be folded", proc.stderr)
        with open(os.path.join(root, "state.json"), encoding="utf-8") as handle:
            started = json.load(handle)["base_commit"]

        # The fold writes a new commit on each call, so its sha varies with the commit time. Compare what the
        # review measures from: the base tree and the files that differ from HEAD.
        def tree_of(commit):
            return subprocess.run(
                [*git, "rev-parse", f"{commit}^{{tree}}"], check=True, capture_output=True, text=True
            ).stdout

        def changed_since(commit):
            return subprocess.run(
                [*git, "diff", "--name-only", commit], check=True, capture_output=True, text=True
            ).stdout

        self.assertEqual(tree_of(started), tree_of(resolved))
        self.assertEqual(changed_since(started), changed_since(resolved))

    def test_no_base_on_a_branch_with_no_credit_reviews_its_commits_and_the_uncommitted_work(self):
        root, repo = self.make_repo()
        first = self.git(repo, "rev-parse", "HEAD")
        self.commit_file(repo, "second.py", "VALUE = 2\n", "second")
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a - b\n")
        env = self.scripted_env(root, FAKE_FINDINGS="[]")

        proc = self.run_driver(root, repo, env)

        state = self.read_state(root)
        self.assertEqual(state["base_commit"], first)
        self.assertIn("second.py", state["diff"]["files"])
        self.assertIn("app.py", state["diff"]["files"])
        self.assertNotEqual(json.loads(proc.stdout)["reason"], "empty_diff")

    def test_no_base_after_a_clean_merge_of_master_leaves_the_merged_and_reviewed_files_out_of_the_diff(self):
        root, repo = self.make_repo()
        first = self.git(repo, "rev-parse", "HEAD")
        env = self.scripted_env(root, FAKE_FINDINGS="[]")
        self.git(repo, "checkout", "-q", "-b", "feature")
        self.credited_run_then_commit(root, repo, env, "app.py", "def add(a, b):\n    return a - b\n", "reviewed")
        self.git(repo, "checkout", "-q", "-b", "upstream", first)
        self.commit_file(repo, "master_only.py", "VALUE = 9\n", "master change")
        self.git(repo, "update-ref", "refs/remotes/origin/master", "HEAD")
        self.git(repo, "checkout", "-q", "feature")
        self.git(repo, "merge", "-q", "--no-edit", "origin/master")
        self.commit_file(repo, "after.py", "VALUE = 4\n", "after the merge")

        state = self.state_of_run(root, repo, env, "merged-state.json")

        self.assertEqual(state["diff"]["files"], ["after.py"])

    def test_no_base_after_a_credited_review_reviews_only_the_commits_since_the_reviewed_commit(self):
        root, repo, env = self.credited_subtract_run()
        self.git(repo, "commit", "-q", "-a", "-m", "reviewed")
        reviewed = self.git(repo, "rev-parse", "HEAD")
        self.commit_file(repo, "second.py", "VALUE = 2\n", "second")
        receipt_repo.plant_receipt(repo)

        proc = self.run_driver(root, repo, env, "--state", os.path.join(root, "second-state.json"))

        self.assertEqual(json.loads(proc.stdout)["credit"], "recorded")
        state = self.read_state(root, "second-state.json")
        self.assertEqual(state["base_commit"], reviewed)
        self.assertEqual(state["diff"]["files"], ["second.py"])

        self.assert_merge_gate_gives_no_branch_credit(repo, env)
        with mock.patch.dict(os.environ, {"HOME": env["HOME"]}):
            self.assertEqual(review_credit.check_credit(repo).status, review_credit.CREDIT_MATCHED)

    def test_no_base_after_two_credited_reviews_measures_from_the_newest_reviewed_commit(self):
        root, repo = self.make_repo()
        env = self.scripted_env(root, FAKE_FINDINGS="[]")
        self.credited_run_then_commit(root, repo, env, "app.py", "def add(a, b):\n    return a - b\n", "first")
        second = self.credited_run_then_commit(root, repo, env, "second.py", "VALUE = 2\n", "second")
        self.commit_file(repo, "third.py", "VALUE = 3\n", "third")

        state = self.state_of_run(root, repo, env, "third-state.json")

        self.assertEqual(state["base_commit"], second)
        self.assertEqual(state["diff"]["files"], ["third.py"])

    def test_no_base_on_committed_work_records_credit_measured_from_the_branch_merge_base(self):
        root, repo = self.make_repo()
        first = self.git(repo, "rev-parse", "HEAD")
        self.commit_file(repo, "second.py", "VALUE = 2\n", "second")
        env = self.scripted_env(root, FAKE_FINDINGS="[]")
        receipt_repo.plant_receipt(repo)

        proc = self.run_driver(root, repo, env)

        self.assertEqual(json.loads(proc.stdout)["credit"], "recorded")
        with mock.patch.dict(os.environ, {"HOME": env["HOME"]}):
            rows = review_credit.credit_rows(repo)
        self.assertEqual([row["merge_base"] for row in rows], [first])


if __name__ == "__main__":
    unittest.main()
