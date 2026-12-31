"""Runs `waiting_stops.py --check` on a phase stop, as /code does at each stop, and reads the copies it keeps."""

import pathlib
import subprocess
import tempfile
import unittest

import toolkit_paths

WAITING_STOPS = toolkit_paths.TOOLS_DIR / "waiting_stops.py"


class KeepsEarlierStopsTest(unittest.TestCase):
    def test_a_later_stop_and_the_reply_leave_one_copy_of_each_stop(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        repo = pathlib.Path(scratch.name).resolve()
        subprocess.run(["git", "init", "-q", "-b", "feature", str(repo)], check=True)
        stop = repo / ".git/code-phase/stop.md"
        stop.parent.mkdir()

        def check(mark, phase, body):
            stop.write_text(f"Waiting: {mark} feature {phase} low 10 0\nTask: loans\n\n{body}\n")
            subprocess.run(["python3", str(WAITING_STOPS), "--check", str(stop)], cwd=repo, check=True)

        check("yes", 1, "# First")
        check("yes", 1, "# First")
        check("no", 1, "# First")
        check("yes", 2, "# Second")

        kept = {path.name.partition("phase")[2]: path.read_text() for path in (stop.parent / "stops").iterdir()}
        self.assertEqual(sorted(kept), ["-1.md", "-2.md"])
        self.assertIn("# First", kept["-1.md"])


if __name__ == "__main__":
    unittest.main()
