"""Stray-file put-back, test-file scope, and guard-removal gate tests for review/review_core.py."""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_core_test_support import (
    BROKEN_ADD,
    GUARDED_SAVE,
    IMPORTS_APP,
    WRONG_OP,
    ReviewCoreHelpers,
    read_state,
    receipt_check_command,
    run_core,
    write_text,
)
from toolkit_paths import REVIEW_DIR

sys.path.insert(0, str(REVIEW_DIR))
import stray_guard


class ReviewCoreStrayGuardTest(ReviewCoreHelpers, unittest.TestCase):
    def test_outside_scope_edit_reverted_and_deleted_untracked_restored(self):
        root, repo = self.make_repo()
        write_text(os.path.join(repo, "app.py"), BROKEN_ADD)
        untracked = os.path.join(repo, "notes.tmp")
        write_text(untracked, "keep me\n")
        state = os.path.join(root, "state.json")
        run_core("start", "--repo", repo, "--base", "HEAD", "--state", state)
        self.record_findings(root, state, [WRONG_OP])

        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b  # ok\n")
        write_text(os.path.join(repo, "other.py"), "VALUE = 999\n")
        os.remove(untracked)

        rc, ver, _ = run_core("verify", "--state", state)
        self.assertEqual(rc, 0)
        self.assertEqual(ver["reverted_outside_scope"], ["other.py"])
        self.assertEqual(ver["restored_untracked"], ["notes.tmp"])
        self.assertEqual(ver["next"]["reason"], "stray_files")
        self.assertEqual(Path(repo, "app.py").read_text(encoding="utf-8"), BROKEN_ADD)
        self.assertEqual(Path(repo, "other.py").read_text(encoding="utf-8"), "VALUE = 1\n")
        self.assertEqual(Path(untracked).read_text(encoding="utf-8"), "keep me\n")

    def test_base_merged_during_run_is_not_put_back(self):
        root, repo = self.make_repo()
        self.git(repo, "switch", "-q", "-c", "lane")
        write_text(os.path.join(repo, "app.py"), BROKEN_ADD)
        self.git(repo, "commit", "-qam", "lane")
        self.git(repo, "switch", "-q", "-")
        write_text(os.path.join(repo, "other.py"), "VALUE = 2\n")
        self.git(repo, "commit", "-qam", "base")
        self.git(repo, "switch", "-q", "lane")
        state = os.path.join(root, "state.json")
        untracked = os.path.join(repo, "notes.tmp")
        write_text(untracked, "keep me\n")
        run_core("start", "--repo", repo, "--base", "HEAD~1", "--state", state)
        self.record_findings(root, state, [WRONG_OP])
        self.git(repo, "merge", "-q", "--no-edit", "-")
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b\n")
        os.remove(untracked)

        _, ver, _ = run_core("verify", "--state", state)

        self.assertEqual(ver["next"]["reason"], stray_guard.HEAD_MOVED)
        self.assertEqual(ver["restored_untracked"], [])
        self.assertEqual(self.git(repo, "status", "--short").stdout, " M app.py\n")

    def test_fix_pass_test_file_for_its_finding_is_kept_and_joins_the_scope(self):
        _root, repo, state, _rec = self.start_recorded(
            [WRONG_OP], extra_files={"tests/test_app.py": "def test_add():\n    pass\n"}, start_args=("--check", "true")
        )
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b\n")
        write_text(os.path.join(repo, "tests/test_new.py"), "def test_sum():\n    pass\n")
        grown = "def test_add():\n    pass\n\n\ndef test_more():\n    pass\n"
        write_text(os.path.join(repo, "tests/test_app.py"), grown)

        _, ver, _ = run_core("verify", "--state", state)

        self.assertNotEqual(ver["next"].get("reason"), "stray_files")
        self.assertEqual(ver["reverted_outside_scope"], [])
        self.assertEqual(ver["kept_grown_files"], ["tests/test_app.py", "tests/test_new.py"])
        self.assertTrue(os.path.exists(os.path.join(repo, "tests/test_new.py")))
        scope = read_state(state)["scope_files"]
        self.assertIn("tests/test_new.py", scope)
        self.assertIn("tests/test_app.py", scope)

    def test_fix_pass_that_deletes_lines_of_an_existing_test_file_is_put_back(self):
        original = "def test_add():\n    assert add(1, 1) == 2\n"
        _root, repo, state, _rec = self.start_recorded(
            [WRONG_OP], extra_files={"tests/test_app.py": original}, start_args=("--check", "true")
        )
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b\n")
        write_text(os.path.join(repo, "tests/test_app.py"), "def test_add():\n    pass\n")

        _, ver, _ = run_core("verify", "--state", state)

        self.assertEqual(ver["reverted_outside_scope"], ["tests/test_app.py"])
        self.assertEqual(Path(repo, "tests/test_app.py").read_text(encoding="utf-8"), original)
        self.assertNotIn("tests/test_app.py", read_state(state)["scope_files"])

    def test_fix_pass_that_deletes_an_empty_test_file_has_it_put_back(self):
        _root, repo, state, _rec = self.start_recorded(
            [WRONG_OP], extra_files={"tests/__init__.py": ""}, start_args=("--check", "true")
        )
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b\n")
        os.remove(os.path.join(repo, "tests/__init__.py"))

        _, ver, _ = run_core("verify", "--state", state)

        self.assertEqual(ver["reverted_outside_scope"], ["tests/__init__.py"])
        self.assertTrue(os.path.exists(os.path.join(repo, "tests/__init__.py")))

    def test_put_back_stray_takes_the_in_scope_edits_that_call_it_along(self):
        _root, repo, state, _rec = self.start_recorded([WRONG_OP], start_args=("--check", IMPORTS_APP))
        write_text(os.path.join(repo, "app.py"), "from other import plus\n\ndef add(a, b):\n    return plus(a, b)\n")
        write_text(os.path.join(repo, "other.py"), "def plus(a, b):\n    return a + b\n")
        write_text(os.path.join(repo, "moved.py"), "def plus(a, b):\n    return a + b\n")

        _, ver, _ = run_core("verify", "--state", state)

        self.assertEqual(ver["next"]["reason"], "stray_files")
        self.assertEqual(ver["reverted_outside_scope"], ["other.py"])
        self.assertEqual(Path(repo, "app.py").read_text(encoding="utf-8"), BROKEN_ADD)
        self.assertFalse(os.path.exists(os.path.join(repo, "moved.py")))
        self.assertEqual([item["status"] for item in ver["next"]["open"]], ["fix"])
        self.assertEqual(ver["put_back_pass"], ["app.py", "moved.py", "other.py"])
        undone = Path(f"{state}.round1-put-back.diff").read_text(encoding="utf-8")
        self.assertIn("b/app.py", undone)
        self.assertIn("b/other.py", undone)

    def test_stray_put_back_keeps_the_in_scope_fix_when_the_check_passes_without_it(self):
        check = f"{sys.executable} -B -c 'import app; assert app.add(1, 1) == 2'"
        _root, repo, state, _rec = self.start_recorded([WRONG_OP], start_args=("--check", check))
        fixed = "def add(a, b):\n    return b + a\n"
        write_text(os.path.join(repo, "app.py"), fixed)
        write_text(os.path.join(repo, "other.py"), "VALUE: int = 1\n")

        rc, ver, _ = run_core("verify", "--state", state)

        self.assertEqual(rc, 0)
        self.assertEqual(ver["reverted_outside_scope"], ["other.py"])
        self.assertEqual(ver["next"]["action"], "review")
        self.assertEqual(Path(repo, "app.py").read_text(encoding="utf-8"), fixed)
        self.assertEqual(Path(repo, "other.py").read_text(encoding="utf-8"), "VALUE = 1\n")
        self.assertIn("+VALUE: int = 1", Path(ver["stray_put_back_diff"]).read_text(encoding="utf-8"))

    def test_stray_put_back_takes_the_whole_pass_when_the_full_check_was_skipped(self):
        root, repo = self.make_repo()
        write_text(os.path.join(repo, "app.py"), BROKEN_ADD)
        check = receipt_check_command(root, repo, script_name="skipped_check.py", result="not run", skipped=True)
        state = os.path.join(root, "state.json")
        run_core("start", "--repo", repo, "--base", "HEAD", "--state", state, "--check", check)
        self.record_findings(root, state, [WRONG_OP])

        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b\n")
        write_text(os.path.join(repo, "other.py"), "VALUE: int = 1\n")

        _, ver, _ = run_core("verify", "--state", state)

        self.assertEqual(ver["next"]["reason"], "stray_files")
        self.assertEqual(Path(repo, "app.py").read_text(encoding="utf-8"), BROKEN_ADD)

    def verify_stray_pass_under_full_check(self, runs_tests):
        """Verifies a fix of app.py with a stray edit of other.py, under a check that writes the receipt of a passing
        full check whose one step has `runs_tests`."""
        root, repo = self.make_repo()
        write_text(os.path.join(repo, "app.py"), BROKEN_ADD)
        check = receipt_check_command(
            root, repo, script_name="passing_check.py", cmd_label="make check", step_runs_tests=runs_tests
        )
        state = os.path.join(root, "state.json")
        run_core("start", "--repo", repo, "--base", "HEAD", "--state", state, "--check", check)
        self.record_findings(root, state, [WRONG_OP])

        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b  # fix\n")
        write_text(os.path.join(repo, "other.py"), "VALUE: int = 1\n")

        _, ver, _ = run_core("verify", "--state", state)
        return repo, ver

    def test_stray_put_back_keeps_the_fix_when_the_full_check_ran_tests(self):
        repo, _ver = self.verify_stray_pass_under_full_check(runs_tests=True)

        self.assertEqual(Path(repo, "app.py").read_text(), "def add(a, b):\n    return a + b  # fix\n")
        self.assertEqual(Path(repo, "other.py").read_text(), "VALUE = 1\n")

    def test_stray_put_back_takes_the_whole_pass_when_the_full_check_ran_no_test(self):
        repo, ver = self.verify_stray_pass_under_full_check(runs_tests=False)

        self.assertEqual(ver["next"]["reason"], "stray_files")
        self.assertEqual(Path(repo, "app.py").read_text(), BROKEN_ADD)

    def test_fix_pass_that_removes_a_transaction_is_put_back_and_stops(self):
        guarded = (
            "from django.db import transaction\n\nfrom ledger import write_entry\n\n\n"
            "def save_order(order):\n    with transaction.atomic():\n        write_entry(order)\n"
        )
        finding = {
            "file": "app.py",
            "line": 7,
            "severity": "fix",
            "title": "[smell] transaction.atomic() is redundant",
            "detail": "It wraps a single INSERT.",
        }
        _root, repo, state, _rec = self.start_recorded(
            [finding], edit={"app.py": guarded}, start_args=("--check", "true")
        )
        write_text(
            os.path.join(repo, "app.py"),
            "from ledger import write_entry\n\n\ndef save_order(order):\n    write_entry(order)\n",
        )

        _, ver, _ = run_core("verify", "--state", state)

        self.assertEqual(ver["next"]["reason"], "fix_removed_guard")
        self.assertEqual(Path(repo, "app.py").read_text(encoding="utf-8"), guarded)
        self.assertEqual([item["status"] for item in ver["next"]["open"]], ["fix"])

    def test_removed_guard_beside_a_stray_puts_back_the_whole_pass_without_running_the_check(self):
        root, repo = self.make_repo()
        write_text(os.path.join(repo, "app.py"), GUARDED_SAVE)
        state = os.path.join(root, "state.json")
        check_marker = os.path.join(root, "check-ran")
        run_core("start", "--repo", repo, "--base", "HEAD", "--state", state, "--check", f"touch {check_marker}")
        self.record_findings(
            root, state, [{"file": "app.py", "line": 2, "severity": "fix", "title": "Redundant", "detail": "x"}]
        )

        write_text(os.path.join(repo, "app.py"), "def save(order):\n    put(order)\n")
        write_text(os.path.join(repo, "other.py"), "VALUE: int = 1\n")

        _, ver, _ = run_core("verify", "--state", state)

        self.assertEqual(ver["next"]["reason"], "fix_removed_guard")
        self.assertFalse(os.path.exists(check_marker))
        self.assertIn("+VALUE: int = 1", Path(f"{state}.round1-put-back.diff").read_text(encoding="utf-8"))

    def test_guard_moved_into_a_stray_file_puts_back_the_whole_pass(self):
        _root, repo, state, _rec = self.start_recorded(
            [{"file": "app.py", "line": 2, "severity": "fix", "title": "Move it", "detail": "x"}],
            edit={"app.py": GUARDED_SAVE},
            start_args=("--check", "true"),
        )
        write_text(os.path.join(repo, "app.py"), "def save(order):\n    put(order)\n")
        write_text(os.path.join(repo, "other.py"), GUARDED_SAVE)

        _, ver, _ = run_core("verify", "--state", state)

        self.assertEqual(ver["next"]["reason"], "fix_removed_guard")
        self.assertIsNone(ver["check"])
        self.assertEqual(Path(repo, "app.py").read_text(), GUARDED_SAVE)

    def test_comment_naming_the_removed_transaction_does_not_pass_the_gate(self):
        _root, repo, state, _rec = self.start_recorded(
            [{"file": "app.py", "line": 2, "severity": "fix", "title": "Redundant", "detail": "x"}],
            edit={"app.py": GUARDED_SAVE},
            start_args=("--check", "true"),
        )
        write_text(os.path.join(repo, "app.py"), "def save(order):\n    # No atomic block is needed.\n    put(order)\n")

        _, ver, _ = run_core("verify", "--state", state)

        self.assertEqual(ver["next"]["reason"], "fix_removed_guard")

    def test_fix_pass_that_rewrites_a_transaction_passes_the_gate(self):
        _root, repo, state, _rec = self.start_recorded(
            [{"file": "app.py", "line": 2, "severity": "fix", "title": "Wrong db", "detail": "x"}],
            edit={"app.py": GUARDED_SAVE},
            start_args=("--check", "true"),
        )
        rewritten = 'def save(order):\n    with transaction.atomic(using="ledger"):\n        put(order)\n'
        write_text(os.path.join(repo, "app.py"), rewritten)

        _, ver, _ = run_core("verify", "--state", state)

        self.assertNotEqual(ver["next"].get("reason"), "fix_removed_guard")
        self.assertEqual(Path(repo, "app.py").read_text(encoding="utf-8"), rewritten)

    def test_fix_pass_that_deletes_a_comment_naming_a_row_lock_passes_the_gate(self):
        _root, repo, state, _rec = self.start_recorded(
            [{"file": "app.ts", "line": 1, "severity": "fix", "title": "Stale", "detail": "x"}],
            edit={"app.ts": "// select ... for update below\nexport const rows = load();\n"},
            start_args=("--check", "true"),
        )
        write_text(os.path.join(repo, "app.ts"), "export const rows = load();\n")

        _, ver, _ = run_core("verify", "--state", state)

        self.assertNotEqual(ver["next"].get("reason"), "fix_removed_guard")

    def test_sqlalchemy_row_lock_and_go_transaction_are_guard_words(self):
        for line in ("stmt = select(User).with_for_update()", "tx, err := db.BeginTx(ctx, nil)"):
            with self.subTest(line=line):
                self.assertTrue(stray_guard.guard_words(line))

    def test_put_back_pass_unstages_a_move_the_pass_staged(self):
        _root, repo, state, _rec = self.start_recorded([WRONG_OP], start_args=("--check", "false"))
        self.git(repo, "mv", "other.py", "moved.py")
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b\n")

        _, ver, _ = run_core("verify", "--state", state)

        self.assertEqual(ver["next"]["reason"], "stray_files")
        self.assertEqual(self.git(repo, "diff", "--cached", "--name-only").stdout, "")
        self.assertTrue(os.path.exists(os.path.join(repo, "other.py")))
        self.assertFalse(os.path.exists(os.path.join(repo, "moved.py")))


if __name__ == "__main__":
    unittest.main()
