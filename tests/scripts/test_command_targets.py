"""Checks for command_targets.py: the target words of a check command."""

import pathlib
import sys
import tempfile
import unittest

import toolkit_paths

sys.path.insert(0, str(toolkit_paths.LIB_DIR))

import command_targets


class WithoutFilesTest(unittest.TestCase):
    def test_cutting_a_file_keeps_the_arguments_around_it_apart(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = pathlib.Path(folder).resolve()
            (repo / "keep.py").write_text("")
            deleted = {repo / "gone.py"}
            cases = {
                "pytest keep.py --maxfail 2 gone.py>out": "pytest keep.py --maxfail 2 >out",
                "pytest keep.py -k smoke\\  gone.py -q": "pytest keep.py -k smoke\\  -q",
            }
            for command, expected in cases.items():
                with self.subTest(command=command):
                    self.assertEqual(expected, command_targets.without_files(command, repo, deleted))


if __name__ == "__main__":
    unittest.main()
