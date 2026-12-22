"""Reviewer selection and lens-routing tests for review/review_core.py."""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_core_test_support import BROKEN_ADD, ReviewCoreHelpers, run_core, write_text
from toolkit_paths import CODE_DIR, LIB_DIR, REVIEW_DIR

sys.path.insert(0, str(CODE_DIR))
sys.path.insert(0, str(LIB_DIR))
sys.path.insert(0, str(REVIEW_DIR))
import review_core
import review_loop_plan
import review_row_vocab


class ReviewCoreReviewersTest(ReviewCoreHelpers, unittest.TestCase):
    def start_reviewers(self, root, repo):
        state = os.path.join(root, "state.json")
        _, out, _ = run_core("start", "--repo", repo, "--base", "HEAD", "--state", state)
        return out["next"]["reviewers"]

    def test_phase_scope_runs_no_reviewer_even_when_a_test_file_changed(self):
        summary = {"files": ["app.py", "tests/test_app.py"], "added_lines": 1, "new_files": []}
        reviewers = review_core.select_reviewers(summary, round_num=1, scope=review_row_vocab.SCOPE_PHASE)
        self.assertEqual(reviewers, [])

    def test_later_round_keeps_the_docs_reviewer(self):
        summary = {"files": ["app.py"], "added_lines": 1, "new_files": []}
        reviewers = review_core.select_reviewers(summary, round_num=2)
        self.assertEqual(reviewers, ["code-reviewer", "docs-reviewer", "smell-reviewer"])

    def test_small_change_goes_to_one_code_reviewer_beside_the_smell_reviewer(self):
        root, repo = self.make_repo()
        write_text(os.path.join(repo, "app.py"), BROKEN_ADD)
        self.assertEqual(self.start_reviewers(root, repo), ["code-reviewer", "docs-reviewer", "smell-reviewer"])

    def test_multi_file_change_of_enough_lines_splits_into_two_backend_lens_reviewers(self):
        root, repo = self.make_repo()
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b\n" + "# note\n" * 6)
        write_text(os.path.join(repo, "other.py"), "VALUE = 1\n" + "# note\n" * 6)
        self.assertEqual(
            self.start_reviewers(root, repo),
            ["code-reviewer@backend-state", "code-reviewer@backend-inputs", "docs-reviewer", "smell-reviewer"],
        )

    def test_multi_file_change_with_a_ui_file_splits_into_two_ui_lens_reviewers(self):
        committed = {"src/App.tsx": "export const A = 1;\n", "src/Button.tsx": "export const B = 2;\n", "README.md": ""}
        root, repo = self.make_repo(committed)
        write_text(os.path.join(repo, "src", "App.tsx"), "export const A = 1;\n" + "// note\n" * 6)
        write_text(os.path.join(repo, "src", "Button.tsx"), "export const B = 2;\n" + "// note\n" * 6)
        write_text(os.path.join(repo, "README.md"), "# Notes\n")
        self.assertEqual(
            self.start_reviewers(root, repo),
            ["code-reviewer@ui-state", "code-reviewer@ui-inputs", "docs-reviewer", "smell-reviewer"],
        )

    def test_mixed_ui_and_backend_change_gives_each_file_its_own_kind_lens(self):
        root, repo = self.make_repo({"src/App.tsx": "export const A = 1;\n"})
        write_text(os.path.join(repo, "src", "App.tsx"), "export const A = 1;\n" + "// note\n" * 6)
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b\n" + "# note\n" * 6)
        state = os.path.join(root, "state.json")
        _, out, _ = run_core("start", "--repo", repo, "--base", "HEAD", "--state", state)
        lenses = out["next"]["lenses"]
        self.assertEqual(sorted(lenses), ["code-reviewer@mixed-inputs", "code-reviewer@mixed-state"])
        state_lens = lenses["code-reviewer@mixed-state"]
        self.assertIn(f"On src/App.tsx: {review_loop_plan.LENS_A}", state_lens)
        self.assertIn(f"On every other file: {review_loop_plan.BACKEND_LENS_A}", state_lens)
        inputs_lens = lenses["code-reviewer@mixed-inputs"]
        self.assertIn(f"On src/App.tsx: {review_loop_plan.LENS_B}", inputs_lens)
        self.assertIn(f"On every other file: {review_loop_plan.BACKEND_LENS_B}", inputs_lens)

    def test_mostly_ui_mixed_change_names_the_backend_file_with_the_backend_lens(self):
        committed = {"src/App.tsx": "export const A = 1;\n", "src/Button.tsx": "export const B = 2;\n"}
        root, repo = self.make_repo(committed)
        write_text(os.path.join(repo, "src", "App.tsx"), "export const A = 1;\n" + "// note\n" * 6)
        write_text(os.path.join(repo, "src", "Button.tsx"), "export const B = 2;\n" + "// note\n" * 6)
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b\n" + "# note\n" * 6)
        state = os.path.join(root, "state.json")
        _, out, _ = run_core("start", "--repo", repo, "--base", "HEAD", "--state", state)
        lenses = out["next"]["lenses"]
        state_lens = lenses["code-reviewer@mixed-state"]
        self.assertIn(f"On app.py: {review_loop_plan.BACKEND_LENS_A}", state_lens)
        self.assertIn(f"On every other file: {review_loop_plan.LENS_A}", state_lens)
        inputs_lens = lenses["code-reviewer@mixed-inputs"]
        self.assertIn(f"On app.py: {review_loop_plan.BACKEND_LENS_B}", inputs_lens)
        self.assertIn(f"On every other file: {review_loop_plan.LENS_B}", inputs_lens)
        for ui_path in committed:
            self.assertNotIn(ui_path, state_lens + inputs_lens)

    def test_changed_test_file_adds_the_test_reviewer(self):
        root, repo = self.make_repo({"tests/test_app.py": "def test_add():\n    pass\n"})
        write_text(os.path.join(repo, "tests", "test_app.py"), "def test_add():\n    assert True\n")
        self.assertEqual(
            self.start_reviewers(root, repo), ["code-reviewer", "docs-reviewer", "test-reviewer", "smell-reviewer"]
        )


if __name__ == "__main__":
    unittest.main()
