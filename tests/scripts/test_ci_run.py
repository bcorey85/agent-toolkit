"""Checks for lib/ci_run.py: a gh call that prints JSON. A fake gh is the GitHub."""

import pathlib
import subprocess
import sys
import tempfile
import unittest

import fake_gh
import toolkit_paths

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
import ci_run


class CiRunTestCase(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.repo = pathlib.Path(scratch.name)
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)

    def use_gh(self, **options):
        fake_gh.patch_path(self, **options)


class ReadGhJsonTest(CiRunTestCase):
    def read(self, timeout=5):
        return ci_run.read_gh_json(self.repo, ["run", "list", "--branch", "b"], timeout)

    def test_the_parsed_value_comes_back_with_no_reason(self):
        self.use_gh(stdout='[{"a": 1}]')
        self.assertEqual(self.read(), ([{"a": 1}], ""))

    def test_each_failure_is_a_reason_named_for_the_command_up_to_its_first_option(self):
        cases = {
            "non-zero exit": ({"stderr": "boom", "code": 2}, "gh run list exited 2: boom"),
            "bad JSON": ({"stdout": "no"}, "gh run list printed no JSON"),
            "past the limit": ({"sleep": 5}, "gh run list ran past 0.3 seconds"),
        }
        for name, (options, expected) in cases.items():
            with self.subTest(name):
                self.use_gh(**options)
                value, why = self.read(timeout=0.3)
                self.assertIsNone(value)
                self.assertIn(expected, why)

    def test_a_missing_gh_gives_a_reason_and_no_value(self):
        fake_gh.patch_path_without_gh(self)
        value, why = self.read()
        self.assertIsNone(value)
        self.assertIn("gh could not start", why)


if __name__ == "__main__":
    unittest.main()
