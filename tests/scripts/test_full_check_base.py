"""Tests for full_check_base.py: whether a repo's CLAUDE.md leaves its full suite to CI."""

import pathlib
import sys
import tempfile
import unittest

import toolkit_paths

sys.path.insert(0, str(toolkit_paths.REVIEW_DIR))
sys.path.insert(0, str(toolkit_paths.LIB_DIR))
import full_check_base


class CiMarkerTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = folder.name

    def runs_in_ci(self, claude_md):
        pathlib.Path(self.repo, "CLAUDE.md").write_text(claude_md)
        return full_check_base.full_suite_runs_in_ci(self.repo)

    def test_the_full_suite_in_ci_marker_is_read_in_each_markdown_form_and_case(self):
        check = "Quality check: `true`\n"
        forms = (
            "Full suite: CI",
            "- Full suite: CI",
            "* Full suite: CI",
            "## Full suite: CI",
            "**Full suite: CI**",
            "**Full suite:** CI",
            "**Full suite**: CI",
            "`Full suite`: CI",
            "`Full suite: CI`",
            "full suite: ci",
            "FULL SUITE: CI",
            "### **Full suite: CI**",
        )
        for form in forms:
            with self.subTest(form=form):
                self.assertTrue(self.runs_in_ci(f"# Repo\n\n{form}\n\n{check}"))

    def test_text_that_only_mentions_the_marker_does_not_declare_it(self):
        check = "Quality check: `true`\n"
        lines = ("The full suite: CI is slow", "Full-suite: CI", "Full suite: CI runs nightly", "Full suite: local")
        for line in lines:
            with self.subTest(line=line):
                self.assertFalse(self.runs_in_ci(f"{line}\n{check}"))
