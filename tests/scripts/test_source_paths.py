import importlib.util
import sys
import unittest

import toolkit_paths

sys.path.insert(0, str(toolkit_paths.LIB_DIR))

module_spec = importlib.util.spec_from_file_location("source_paths", toolkit_paths.LIB_DIR / "source_paths.py")
source_paths = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(source_paths)


class IsCountedSourceTest(unittest.TestCase):
    def test_source_counts_and_tests_lockfiles_and_generated_files_do_not(self):
        cases = {
            "backend/src/orders.ts": True,
            "main.py": True,
            "backend/tests/orders.ts": False,
            "web/orders.spec.ts": False,
            "backend/test_orders.py": False,
            "app/tests.py": False,
            "package-lock.json": False,
            "web/yarn.lock": False,
            "web/__snapshots__/a.snap": False,
            "src/generated/api.ts": False,
            "web/dist/bundle.js": False,
            "web/app.min.js": False,
            "backend/drizzle/meta/0001_snapshot.json": False,
            "worker/drizzle/migrations/meta/_journal.json": False,
            "backend/drizzle/0001_add_orders.sql": True,
            "web/meta/config.json": True,
        }

        for path, expected in cases.items():
            with self.subTest(path=path):
                self.assertEqual(expected, source_paths.is_counted_source(path))


class IsGateCountedTest(unittest.TestCase):
    def test_code_counts_and_prose_and_data_files_do_not(self):
        cases = {
            "claude/.claude/scripts/lib/fix_churn.py": True,
            "scripts/.local/bin/herdr-worktree": True,
            "claude/.claude/settings.json": False,
            "claude/.claude/skills/_shared/lane-brief.md": False,
            "edit-watches.json": False,
            "rows.jsonl": False,
            ".github/workflows/script-tests.yml": False,
            "pyproject.toml": False,
            "tests/scripts/test_fix_churn.py": False,
        }

        for path, expected in cases.items():
            with self.subTest(path=path):
                self.assertEqual(expected, source_paths.is_gate_counted(path))


TEST_FILE_RULE_COLUMNS = ("test_file", "spec_file")
TEST_FILE_RULE_CASES = {
    "app/tests/test_models.py": (True, False),
    "app/tests.py": (True, False),
    "app/orders_test.py": (True, False),
    "app/tests/factories.py": (True, False),
    "app/tests/conftest.py": (True, False),
    "app/testing_utils.py": (False, False),
    "web/orders.spec.ts": (True, True),
    "web/orders.test.ts": (True, False),
    "web/src/__tests__/render.tsx": (True, False),
    "web/fixtures/test_helpers.ts": (True, False),
    "app/models.py": (False, False),
}


class TestFileRuleTableTest(unittest.TestCase):
    def test_each_test_file_rule_answers_each_path_once(self):
        for path, expected in TEST_FILE_RULE_CASES.items():
            actual = (source_paths.is_test_path(path), source_paths.names_spec_file(path))
            expected_rules = dict(zip(TEST_FILE_RULE_COLUMNS, expected, strict=True))
            actual_rules = dict(zip(TEST_FILE_RULE_COLUMNS, actual, strict=True))
            with self.subTest(path=path):
                self.assertEqual(expected_rules, actual_rules)

    def test_a_log_line_names_a_spec_file_only_when_one_of_its_words_is_a_spec_file_name(self):
        cases = {
            "FAIL web/orders.spec.ts:12:5 > checkout pays": True,
            "  at Object.<anonymous> (web/e2e/Login.SPEC.js:4:1)": True,
            "FAIL web/orders.test.ts": False,
            "see the spec. 1 failed": False,
        }

        for log_line, expected in cases.items():
            with self.subTest(log_line=log_line):
                self.assertEqual(expected, source_paths.names_spec_file(log_line))


class IsDocPathTest(unittest.TestCase):
    def test_markdown_and_docs_folders_are_docs_and_other_paths_are_not(self):
        cases = {
            "docs/changes/notes/x.md": True,
            "README.md": True,
            "x/docs/y.py": True,
            "a/b.py": False,
        }

        for path, expected in cases.items():
            with self.subTest(path=path):
                self.assertEqual(expected, source_paths.is_doc_path(path))


if __name__ == "__main__":
    unittest.main()
