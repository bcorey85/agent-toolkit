"""Runs `waiting_stops.py --check` on a phase stop, as /code does at each stop, and reads the copies it keeps."""

import pathlib
import subprocess
import tempfile
import unittest

import toolkit_paths

WAITING_STOPS = toolkit_paths.TOOLS_DIR / "waiting_stops.py"


class ChecksAStopTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.repo = pathlib.Path(scratch.name).resolve()
        subprocess.run(["git", "init", "-q", "-b", "feature", str(self.repo)], check=True)
        self.stop = self.repo / ".git/code-phase/stop.md"
        self.stop.parent.mkdir()

    def check(self, text):
        self.stop.write_text(text)
        command = ["python3", str(WAITING_STOPS), "--check", str(self.stop)]
        return subprocess.run(command, cwd=self.repo, capture_output=True, text=True).stdout.strip()

    def test_a_stop_from_before_with_its_mark_on_line_1_still_counts(self):
        self.assertEqual(self.check("Waiting: yes feature 1 low 10 0\nTask: loans\n\n# First\n"), "waiting")

    def test_a_mark_in_the_middle_of_the_text_is_refused(self):
        self.assertEqual(self.check("# First\nWaiting: yes feature 1 low 10 0\n\nMore\nTask: loans\n"), "")

    def test_a_later_stop_and_the_reply_leave_one_copy_of_each_stop(self):
        first = "# First\n\nWaiting: {} feature 1 low 10 0\nTask: loans\n"
        self.assertEqual(self.check(first.format("yes")), "waiting")
        self.assertEqual(self.check(first.format("yes")), "waiting")
        self.assertEqual(self.check(first.format("no")), "not waiting")
        self.assertEqual(self.check("# Second\n\nWaiting: yes feature 2 low 10 0\nTask: loans\n"), "waiting")

        kept = {path.name.partition("phase")[2]: path.read_text() for path in (self.stop.parent / "stops").iterdir()}
        self.assertEqual(sorted(kept), ["-1.md", "-2.md"])
        self.assertIn("# First", kept["-1.md"])


if __name__ == "__main__":
    unittest.main()
