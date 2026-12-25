"""lib/code_fork_runs.py: the plan path a code launch names."""

import os
import sys
import unittest

import toolkit_paths

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
import code_fork_runs


class PlanPathTest(unittest.TestCase):
    def test_parse_launch_args_reads_the_first_word_after_resume_and_plus_words(self):
        home = os.path.expanduser("~")
        cases = (
            ("absolute", "/p/a.md", "/p/a.md"),
            ("relative", "p.md", "/work/p.md"),
            ("tilde", "~/p.md", os.path.realpath(home + "/p.md")),
            ("resume", "resume p.md go on", "/work/p.md"),
            ("plus word", "+fast p.md", "/work/p.md"),
            ("resume then plus", "resume +fast p.md", "/work/p.md"),
            ("trailing words", "p.md 2 notes", "/work/p.md"),
            ("trailing period", "p.md. Notes", "/work/p.md"),
        )
        for label, args, expected in cases:
            with self.subTest(label):
                self.assertEqual(code_fork_runs.parse_launch_args(args, "/work"), expected)

    def test_parse_launch_args_is_none_for_anything_else(self):
        cases = (
            ("None", None, "/work"),
            ("a list", ["p.md"], "/work"),
            ("empty", "", "/work"),
            ("resume only", "resume", "/work"),
            ("resume twice", "resume resume p.md", "/work"),
            ("free text", "fix docs/x.md", "/work"),
            ("a directory", "docs/", "/work"),
            ("relative with no cwd", "p.md", None),
            ("relative with empty cwd", "p.md", ""),
        )
        for label, args, cwd in cases:
            with self.subTest(label):
                self.assertIsNone(code_fork_runs.parse_launch_args(args, cwd))


if __name__ == "__main__":
    unittest.main()
