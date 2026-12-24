"""Checks for review/loop_credit.py: the review credit the push check and the merge gate read."""

import os
import pathlib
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
import loop_credit
import merge_gate
import review_credit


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

    def record(self, base="HEAD"):
        return loop_credit.record_credit(self.repo, base, "loop-test")


class RecordCreditTest(LoopCreditCase):
    def test_clean_end_records_review_credit_the_push_check_reads(self):
        self.assertEqual(self.record(), "recorded")

        checked = review_credit.check_credit(self.repo, target=None)
        self.assertEqual(checked.status, review_credit.CREDIT_MATCHED)
        self.assertEqual(checked.record["by"], "loop-test")

    def test_a_review_measured_from_head_gives_the_merge_gate_no_branch_credit(self):
        self.edit_app("*")
        self.git("commit", "-q", "-a", "-m", "unreviewed")
        self.edit_app("-")
        self.assertEqual(self.record(), "recorded")
        self.git("commit", "-q", "-a", "-m", "reviewed")
        head = self.git("rev-parse", "HEAD")

        credit = merge_gate.read_branch_credit(self.repo)
        checked = merge_gate.check_verify_branch(credit, head, self.repo, "origin/master", head)

        self.assertEqual(len(checked.details), 1)
        self.assertIn("does not contain", checked.details[0])


if __name__ == "__main__":
    unittest.main()
