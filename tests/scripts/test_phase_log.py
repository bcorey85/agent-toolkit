"""Checks for phase_log.py: the ways in which a second version could pass a phase stop or the close unseen.

run: python3 tests/parallel_tests.py test_phase_log.py
"""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

import toolkit_paths
from isolated_state import GIT_ENV, isolate_state_root

PHASE_LOG = pathlib.Path(os.environ.get("PHASE_LOG") or toolkit_paths.CODE_DIR / "phase_log.py")
WAITING_STOPS = toolkit_paths.TOOLS_DIR / "waiting_stops.py"
AGENT_ID = "a1817e9d1060d81ea"
COPY = "    count = 0\n    for row in rows:\n        count += row\n    return count\n"
PAGE = f"def page(rows):\n{COPY}\n\ndef footer(rows):\n{COPY}"
HALF_REPAIRED = f"def page(rows):\n    return total(rows)\n\n\ndef footer(rows):\n{COPY}"
REPAIRED = "def page(rows):\n    return total(rows)\n\n\ndef footer(rows):\n    return total(rows)\n"
STOP = "Waiting: yes work 1 low 10 0\nPhase 1 complete. Risk: low.\nTask: plan.md\n"


class PhaseLogTests(unittest.TestCase):
    def setUp(self):
        self.home = isolate_state_root(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = pathlib.Path(tmp.name).resolve()
        self.env = {**os.environ, **GIT_ENV}
        self.env.pop("CLAUDE_CONFIG_DIR", None)
        subprocess.run(["git", "init", "-q", "-b", "work"], cwd=self.repo, env=self.env, check=True)
        (self.repo / "page.py").write_text(PAGE)
        self.stop = self.repo / ".git" / "code-phase" / "stop.md"

    def _run(self, script, *args):
        command = [sys.executable, "-B", str(script), *args]
        return subprocess.run(command, cwd=self.repo, env=self.env, text=True, capture_output=True, check=False)

    def _passes(self, *args):
        finished = self._run(PHASE_LOG, *args)
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        return finished.stdout

    def _refused(self, *args):
        finished = self._run(PHASE_LOG, *args)
        self.assertNotEqual(finished.returncode, 0, finished.stdout)
        return finished.stdout + finished.stderr

    def _log_the_two_copies(self):
        self._passes("row", "--what", "adds up rows", "--keep", "total in sums.py", "page.py:2-5", "page.py:9-12")

    def _stop_passes(self, text):
        self.stop.write_text(text)
        return self._run(WAITING_STOPS, "--check", str(self.stop)).returncode == 0

    def test_a_half_repaired_row_is_not_done(self):
        self._log_the_two_copies()
        (self.repo / "page.py").write_text(HALF_REPAIRED)
        self.assertIn("page.py:9-12", self._refused("done", "1"))
        (self.repo / "page.py").write_text(REPAIRED)
        self._passes("done", "1")

    def test_a_finished_phase_waits_for_its_log_and_shows_it(self):
        self._log_the_two_copies()
        self.assertFalse(self._stop_passes(STOP))
        self._passes("leave", "1", "left", "--why", "the page may round, the footer never")
        self.assertFalse(self._stop_passes(STOP))
        self.assertTrue(self._stop_passes(STOP + self._passes("check")))

    def test_the_close_waits_for_a_reviewer_who_reported_first(self):
        self._log_the_two_copies()
        self._passes("leave", "1", "left", "--why", "the page may round, the footer never")
        self._refused("check", "--close")
        self.assertNotIn("may round", self._refused("show", "--after", AGENT_ID))
        self._refused("rule", "1", "stands", "--why", "one may round")

        reports = self.home / ".claude" / "projects" / "p" / "s" / "subagents"
        reports.mkdir(parents=True)
        (reports / f"agent-{AGENT_ID}.jsonl").write_text("")
        (reports / f"agent-{AGENT_ID}.meta.json").write_text(json.dumps({"finished": True}))
        self.assertIn("may round", self._passes("show", "--after", AGENT_ID))
        self._passes("rule", "1", "stands", "--why", "one may round")
        self._passes("check", "--close")


if __name__ == "__main__":
    unittest.main()
