"""Checks for lib/named_test_targets.py."""

import sys
import unittest

import toolkit_paths

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
import named_test_targets


class NamedTargetsTest(unittest.TestCase):
    def test_only_the_words_of_test_running_steps_are_targets(self):
        targets = named_test_targets.named_test_targets("pytest tests/test_b.py && cat tests/test_app.py")

        self.assertEqual(targets, ["tests/test_b.py"])


if __name__ == "__main__":
    unittest.main()
