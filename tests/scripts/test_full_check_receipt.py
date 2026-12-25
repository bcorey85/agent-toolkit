"""Checks for the full-check receipt: the store and its validity rules (lib/full_check_receipt), the rows that
holds, and the readers that ask the receipt instead of reading command text."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import receipt_repo
import toolkit_paths

sys.path.insert(0, str(toolkit_paths.REVIEW_DIR))
sys.path.insert(0, str(toolkit_paths.LIB_DIR))
import check_scan
import full_check_base
import full_check_receipt
import reviewed_tree
import script_utils

PASSING_SUITE = "echo '3 passed in 0.1s'"


class ReceiptTestCase(unittest.TestCase):
    def setUp(self):
        self.repo = receipt_repo.make_repo(self)
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.log = os.path.join(scratch.name, "review-gate.log")

    def edit(self, text="x = 2\n"):
        pathlib.Path(self.repo, "app.py").write_text(text)

    def rows(self):
        return script_utils.read_jsonl(full_check_receipt.receipts_path(self.repo))

    def rows_of(self, kind):
        return [row for row in self.rows() if row["kind"] == kind]

    def receipt_problem(self, **options):
        return full_check_receipt.check_latest_receipt(self.repo, **options)[0]

    def finish_satisfied_run(self, command):
        """Write the rows of a run of `command` that ended passed and satisfied."""
        run_id = full_check_receipt.write_started_row(self.repo, command, command)
        receipt_repo.write_step_rows(self.repo, run_id, command)
        tree = full_check_receipt.current_fingerprint(self.repo)
        full_check_receipt.write_finished_row(self.repo, run_id, "passed", 0, False, False, True, tree, "")


class ReceiptValidityTest(ReceiptTestCase):
    def test_a_work_tree_with_no_run_has_no_receipt(self):
        self.assertEqual(self.receipt_problem(), "no full check has run in this work tree")

    def test_a_finished_satisfied_whole_run_on_this_tree_is_valid(self):
        run_id = receipt_repo.plant_receipt(self.repo)

        problem, receipt = full_check_receipt.check_latest_receipt(self.repo)

        self.assertIsNone(problem)
        self.assertEqual(receipt["run_id"], run_id)

    def test_a_started_run_with_no_finished_row_is_not_valid(self):
        receipt_repo.plant_receipt(self.repo, finish=False)

        self.assertIn("never finished", self.receipt_problem())

    def test_a_satisfied_run_whose_command_text_cannot_be_read_is_not_valid(self):
        receipt_repo.plant_receipt(self.repo, steps=("pytest tests/a.py; ls *(.)",))

        self.assertEqual(self.receipt_problem(), full_check_receipt.UNREADABLE_COMMAND_PROBLEM)

    def test_a_killed_later_run_voids_an_older_receipt(self):
        receipt_repo.plant_receipt(self.repo)
        self.assertIsNone(self.receipt_problem())

        receipt_repo.plant_receipt(self.repo, finish=False)

        self.assertIsNotNone(self.receipt_problem())

    def test_a_run_that_verified_nothing_is_not_valid_and_says_its_result(self):
        for result_line in ("failed (exit 0, summary reports failures)", "setup fault (exit 127)"):
            with self.subTest(result_line=result_line):
                receipt_repo.plant_receipt(self.repo, result=result_line, satisfied=False)

                problem = self.receipt_problem()

                self.assertIn("did not verify the tree", problem)
                self.assertIn(result_line, problem)

    def commit_all(self, message):
        git = ["git", "-C", self.repo, "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run([*git, "add", "-A"], check=True)
        subprocess.run([*git, "commit", "-q", "-m", message], check=True)

    def test_a_commit_that_changes_code_after_the_run_voids_the_receipt(self):
        self.commit_all("one")
        receipt_repo.plant_receipt(self.repo)
        self.assertIsNone(self.receipt_problem())

        self.edit()
        self.commit_all("two")

        self.assertEqual(self.receipt_problem(), "HEAD moved after the latest full check run")

    def test_a_commit_or_edit_of_notes_paths_only_after_the_run_keeps_the_receipt(self):
        self.commit_all("one")
        receipt_repo.plant_receipt(self.repo)

        docs = pathlib.Path(self.repo, "docs")
        docs.mkdir()
        docs.joinpath("plan.md").write_text("# Plan\n")
        self.assertIsNone(self.receipt_problem(), "an uncommitted notes edit")

        self.commit_all("plan")
        self.assertIsNone(self.receipt_problem(), "a committed notes edit")

        docs.joinpath("plan.md").write_text("# Plan, revised\n")
        self.commit_all("plan again")
        self.assertIsNone(self.receipt_problem(), "a second notes commit")

    def test_a_receipt_from_before_the_first_commit_survives_a_commit_of_the_same_tree(self):
        receipt_repo.plant_receipt(self.repo)

        self.commit_all("one")

        self.assertIsNone(self.receipt_problem())

    def test_a_finished_row_without_a_notes_free_tree_still_needs_the_same_head(self):
        self.commit_all("one")
        receipt_repo.plant_receipt(self.repo)
        path = full_check_receipt.receipts_path(self.repo)
        rows = [
            {key: value for key, value in row.items() if key not in ("notes_tree", "notes_base")}
            for row in script_utils.read_jsonl(path)
        ]
        pathlib.Path(path).write_text("".join(json.dumps(row) + "\n" for row in rows))

        pathlib.Path(self.repo, "docs").mkdir()
        pathlib.Path(self.repo, "docs", "plan.md").write_text("# Plan\n")
        self.commit_all("plan")

        self.assertEqual(self.receipt_problem(), "HEAD moved after the latest full check run")

    def test_a_relative_log_is_stored_as_an_absolute_path(self):
        run_id = full_check_receipt.write_started_row(self.repo, "npm test", "npm test")
        tree = full_check_receipt.current_fingerprint(self.repo)

        full_check_receipt.write_finished_row(self.repo, run_id, "passed", 0, False, False, True, tree, "rel.log")

        [finished] = self.rows_of("finished")
        self.assertEqual(finished["log"], str(pathlib.Path("rel.log").resolve()))

    def test_a_run_with_a_scoped_or_excluding_test_step_is_not_valid_and_names_the_step(self):
        cases = {
            "pytest tests/test_a.py && npm run build": "pytest tests/test_a.py",
            "pytest --ignore=tests/test_slow.py && npm run build": "pytest --ignore=tests/test_slow.py",
            "pytest -k 'not slow' && npm run build": "pytest -k 'not slow'",
            "pytest --deselect tests/test_a.py::test_x && npm run build": "pytest --deselect tests/test_a.py::test_x",
            "npm run build && pytest tests/test_a.py": "pytest tests/test_a.py",
            "npm run lint; pytest tests/a.py": "npm run lint; pytest tests/a.py",
            "npm run lint || pytest -k x": "npm run lint || pytest -k x",
            "pytest -kfoo": "pytest -kfoo",
            "uv run pytest -kfoo": "uv run pytest -kfoo",
            "npm test -- --testNamePattern=foo": "npm test -- --testNamePattern=foo",
            "pytest --lf": "pytest --lf",
            "python -m unittest tests.test_a": "python -m unittest tests.test_a",
            "python3 -m unittest tests.test_a && npm run build": "python3 -m unittest tests.test_a",
        }
        for command, named_step in cases.items():
            with self.subTest(command=command):
                self.finish_satisfied_run(command)

                problem = self.receipt_problem()

                self.assertEqual(problem, f"the latest full check run was scoped: `{named_step}`")

    def test_an_overriding_run_with_a_targeted_test_step_is_valid_and_an_ordinary_one_is_not(self):
        command = "pytest tests/test_a.py"
        for source, expects_valid in (("overridden", True), ("discovered", False), (None, False)):
            with self.subTest(source=source):
                run_id = full_check_receipt.write_started_row(self.repo, command, command, source=source)
                receipt_repo.write_step_rows(self.repo, run_id, command)
                tree = full_check_receipt.current_fingerprint(self.repo)
                full_check_receipt.write_finished_row(self.repo, run_id, "passed", 0, False, False, True, tree, "")

                problem = self.receipt_problem()

                self.assertIs(expects_valid, problem is None, problem)

    def test_a_run_of_the_repos_test_root_folder_is_valid_and_a_subfolder_voids_it(self):
        pathlib.Path(self.repo, "tests", "unit").mkdir(parents=True)
        for command in ("pytest tests/", "pytest tests", "npm run build && pytest tests/"):
            with self.subTest(command=command):
                self.finish_satisfied_run(command)

                self.assertIsNone(self.receipt_problem())

        self.finish_satisfied_run("pytest tests/unit")

        self.assertEqual(
            self.receipt_problem(),
            "the latest full check run was scoped: `pytest tests/unit`",
        )

    def test_a_test_step_after_a_cd_piece_is_judged_in_the_directory_it_moved_to(self):
        pathlib.Path(self.repo, "backend", "tests").mkdir(parents=True)
        cases = {
            "cd backend; pytest tests": "whole",
            "cd backend || pytest tests/test_a.py": "targeted",
            "cd backend || \\\npytest tests/test_a.py": "targeted",
            "{ ruff check .; pytest tests/test_a.py; }": "targeted",
            "if true; then ruff check .; pytest tests/test_a.py; fi": "targeted",
            "{ ruff check . || pytest tests/test_a.py; }": "targeted",
        }
        for step, expected in cases.items():
            with self.subTest(step=step):
                self.assertEqual(expected, check_scan.step_check_scope(step, pathlib.Path(self.repo)))

    def test_a_subshell_step_with_an_and_inside_gets_one_step_row_with_the_scope_of_its_real_part(self):
        pathlib.Path(self.repo, "frontend").mkdir()
        subshell = "(cd frontend && npm exec -- vitest run)"
        run_id = full_check_receipt.write_started_row(self.repo, subshell, subshell)

        receipt_repo.write_step_rows(self.repo, run_id, subshell)

        [row] = self.rows_of("step")
        self.assertEqual((subshell, "whole"), (row["step"], row["scope"]))

    def test_a_declared_whole_check_of_any_stack_is_a_receipt(self):
        pathlib.Path(self.repo, "Cargo.toml").write_text("[package]\nname = 'x'\n")
        pathlib.Path(self.repo, "go.mod").write_text("module x\n")
        pathlib.Path(self.repo, "Makefile").write_text("test:\n\tpytest\n")
        pathlib.Path(self.repo, "sub").mkdir()
        pathlib.Path(self.repo, "sub", "Makefile").write_text("test:\n\tpytest\n")
        for command in (
            "cargo test",
            "cargo nextest run",
            "go test ./...",
            "cd sub && make test",
            "npm test",
            "pytest -q",
            "make test",
            "ruff check src; pytest",
            "ruff check src && pytest -q",
            "mypy app.py && pytest",
        ):
            with self.subTest(command=command):
                self.finish_satisfied_run(command)

                self.assertIsNone(self.receipt_problem())

    def test_a_test_step_whose_scope_cannot_be_read_is_a_receipt(self):
        pathlib.Path(self.repo, "Makefile").write_text("test:\n\tpytest $(TESTS)\n")
        for command in ("make test PY=python3", "make test TESTS=tests/a.py", "CI=1 make test", "make -C nowhere test"):
            with self.subTest(command=command):
                self.finish_satisfied_run(command)

                self.assertEqual(self.rows_of("step")[-1]["scope"], "unresolved")
                self.assertIsNone(self.receipt_problem())

    def test_a_make_target_under_a_cd_is_judged_in_the_directory_it_runs_in(self):
        pathlib.Path(self.repo, "Makefile").write_text("test:\n\tpytest\n")
        pathlib.Path(self.repo, "sub").mkdir()
        pathlib.Path(self.repo, "sub", "Makefile").write_text("test:\n\tpytest tests/a.py\n")

        self.finish_satisfied_run("cd sub && make test")

        self.assertEqual(self.receipt_problem(), "the latest full check run was scoped: `make test`")

    def test_a_tree_that_cannot_be_fingerprinted_leaves_no_receipt(self):
        for error in (reviewed_tree.TreeFingerprintError, OSError):
            fingerprint = mock.patch.object(
                full_check_receipt.reviewed_tree, "work_tree_fingerprint", side_effect=error
            )
            with self.subTest(error=error.__name__), fingerprint:
                receipt_repo.plant_receipt(self.repo)

                self.assertEqual(
                    self.receipt_problem(),
                    "the latest full check run recorded no tree fingerprint",
                )

    def test_a_tree_that_cannot_be_fingerprinted_at_read_time_reads_as_a_changed_tree(self):
        receipt_repo.plant_receipt(self.repo)

        with mock.patch.object(full_check_receipt.reviewed_tree, "work_tree_fingerprint", side_effect=OSError):
            self.assertEqual(
                self.receipt_problem(),
                "the work tree changed after the latest full check run",
            )

    def test_a_run_that_started_after_another_started_leaves_the_earlier_one_unfinished_for_the_gate(self):
        first = full_check_receipt.write_started_row(self.repo, "npm test", "npm test")
        full_check_receipt.write_started_row(self.repo, "npm test", "npm test")
        full_check_receipt.write_step_row(self.repo, first, 0, "npm test", True, "whole")
        tree = full_check_receipt.current_fingerprint(self.repo)
        full_check_receipt.write_finished_row(self.repo, first, "passed", 0, False, False, True, tree, self.log)

        self.assertIn("never finished", self.receipt_problem())

    def test_an_edit_after_the_run_voids_the_receipt_and_undoing_it_restores_it(self):
        receipt_repo.plant_receipt(self.repo)

        self.edit()
        self.assertEqual(
            self.receipt_problem(),
            "the work tree changed after the latest full check run",
        )

        self.edit("x = 1\n")
        self.assertIsNone(self.receipt_problem())

    def test_a_new_untracked_file_after_the_run_voids_the_receipt(self):
        receipt_repo.plant_receipt(self.repo)

        pathlib.Path(self.repo, "new.py").write_text("y = 1\n")

        self.assertIsNotNone(self.receipt_problem())

    def test_each_work_tree_keeps_its_own_receipts(self):
        git = ["git", "-C", self.repo, "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run([*git, "add", "app.py"], check=True)
        subprocess.run([*git, "commit", "-q", "-m", "one"], check=True)
        linked = tempfile.TemporaryDirectory()
        self.addCleanup(linked.cleanup)
        other = os.path.join(linked.name, "other")
        subprocess.run([*git, "worktree", "add", "-q", "--detach", other], check=True)

        receipt_repo.plant_receipt(self.repo)

        self.assertIsNone(self.receipt_problem())
        self.assertEqual(full_check_receipt.check_latest_receipt(other)[0], "no full check has run in this work tree")

    def test_a_directory_outside_git_keeps_no_receipts_and_writes_none(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)

        self.assertIsNone(full_check_receipt.receipts_path(outside.name))
        full_check_receipt.append(outside.name, {"kind": "started", "run_id": "r1"})
        self.assertEqual(os.listdir(outside.name), [])
        self.assertEqual(
            full_check_receipt.check_latest_receipt(outside.name)[0], "no full check has run in this work tree"
        )


class CiMarkerTest(ReceiptTestCase):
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


class CallerSkippedReceiptTest(ReceiptTestCase):
    def run_skipped(self):
        receipt_repo.plant_skipped_run(self.repo)

    def test_a_reader_without_accepts_skipped_treats_a_skipped_run_as_not_run(self):
        self.run_skipped()

        self.assertEqual(self.receipt_problem(), "the caller skipped the full check")

    def test_a_reader_with_accepts_skipped_accepts_a_skipped_run(self):
        self.run_skipped()

        reason = self.receipt_problem(accepts_skipped=True)

        self.assertIsNone(reason)

    def test_a_reader_with_accepts_skipped_rejects_a_skipped_run_when_the_tree_changed_after_it(self):
        self.run_skipped()
        self.edit("x = 3\n")

        reason = self.receipt_problem(accepts_skipped=True)

        self.assertEqual(reason, "the work tree changed after the latest full check run")

    def test_a_reader_with_accepts_skipped_still_asks_for_a_receipt_when_none_exists(self):
        reason = self.receipt_problem(accepts_skipped=True)

        self.assertEqual(reason, "no full check has run in this work tree")


class SettingSkippedReceiptTest(ReceiptTestCase):
    SETTING_PROBLEM = "the suites-on-GitHub setting skipped the full check"

    def setUp(self):
        super().setUp()
        receipt_repo.plant_skipped_run(self.repo, "setting")

    def test_a_reader_without_accepts_skipped_refuses_it_with_its_own_text(self):
        self.assertEqual(self.receipt_problem(), self.SETTING_PROBLEM)

    def test_a_reader_with_accepts_skipped_accepts_it(self):
        reason = self.receipt_problem(accepts_skipped=True)

        self.assertIsNone(reason)


if __name__ == "__main__":
    unittest.main()
