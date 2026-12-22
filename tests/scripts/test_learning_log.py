"""Checks for tools/learning_log.py: private conceptual learning log, weekly digest, and SM-2 grading.

run: python3 tests/parallel_tests.py test_learning_log.py
"""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

from toolkit_paths import TOOLS_DIR

SCRIPT = pathlib.Path(os.environ.get("LEARNING_LOG_SCRIPT") or TOOLS_DIR / "learning_log.py")


class LearningLogTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.log = pathlib.Path(folder.name) / "cc-learning" / "log.jsonl"
        self.env = {**os.environ, "CC_LEARNING_LOG": str(self.log)}

    def run_cmd(self, *args, stdin_text=None):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            env=self.env,
            input=stdin_text,
            capture_output=True,
            text=True,
            timeout=30,
        )

    def test_add_deduplicates_and_omits_project_fields(self):
        first = self.run_cmd(
            "add",
            "--topic",
            "python/typing",
            "--question",
            "TypedDict vs dataclass?",
            "--answer",
            "TypedDict checks dict shapes statically; dataclass provides attributes.",
            "--date",
            "2026-12-20",
        )
        second = self.run_cmd(
            "add",
            "--topic",
            "python/typing",
            "--question",
            "TypedDict vs dataclass?",
            "--answer",
            "Duplicate answer ignored.",
            "--date",
            "2026-12-20",
        )

        self.assertEqual(first.returncode, 0)
        self.assertEqual(second.returncode, 0)
        self.assertTrue(second.stdout.startswith("duplicate id="))
        rows = [json.loads(line) for line in self.log.read_text().splitlines() if line.strip()]
        self.assertEqual(len(rows), 1)
        for forbidden in ("repo", "file", "line", "branch"):
            self.assertNotIn(forbidden, rows[0])
        self.assertEqual(rows[0]["srs"]["due"], "2026-12-21")

    def test_digest_groups_recent_entries_and_counts_due(self):
        self.run_cmd(
            "add",
            "--topic",
            "python/typing",
            "--question",
            "Old question",
            "--answer",
            "Old answer",
            "--date",
            "2026-12-01",
        )
        self.run_cmd(
            "add",
            "--topic",
            "sql/indexes",
            "--question",
            "Covering index?",
            "--answer",
            "Satisfies query from index without heap lookup.",
            "--date",
            "2026-12-20",
        )

        done = self.run_cmd("digest", "--days", "7", "--today", "2026-12-21")

        self.assertEqual(done.returncode, 0)
        self.assertIn("## sql/indexes", done.stdout)
        self.assertIn("Covering index?", done.stdout)
        self.assertNotIn("Old question", done.stdout)
        self.assertIn("Logged: 1 | Due for review: 2", done.stdout)

    def test_grade_updates_sm2_schedule_and_removes_from_due(self):
        added = self.run_cmd(
            "add",
            "--topic",
            "git/rebase",
            "--question",
            "What does --onto do?",
            "--answer",
            "Replays a commit range onto a different base.",
            "--date",
            "2026-12-20",
        )
        card_id = added.stdout.strip().split("=", 1)[1]

        before = self.run_cmd("due", "--today", "2026-12-21")
        graded = self.run_cmd("grade", card_id, "4", "--today", "2026-12-21")
        after = self.run_cmd("due", "--today", "2026-12-21")

        self.assertEqual(before.returncode, 0)
        self.assertIn(card_id, before.stdout)
        self.assertEqual(graded.returncode, 0)
        self.assertIn("due=2026-12-25", graded.stdout)
        self.assertEqual(after.stdout.strip(), "due: none")

    def test_quiz_saves_progress_when_quit_early(self):
        self.run_cmd(
            "add",
            "--topic",
            "python/async",
            "--question",
            "Q1",
            "--answer",
            "A1",
            "--date",
            "2026-12-20",
        )
        self.run_cmd(
            "add",
            "--topic",
            "python/async",
            "--question",
            "Q2",
            "--answer",
            "A2",
            "--date",
            "2026-12-20",
        )

        done = self.run_cmd("quiz", "--today", "2026-12-21", stdin_text="\n3\n\nq\n")

        self.assertEqual(done.returncode, 0)
        self.assertIn("Reviewed 1 of 2", done.stdout)
        remaining = self.run_cmd("due", "--today", "2026-12-21")
        self.assertEqual(remaining.returncode, 0)
        lines = remaining.stdout.strip().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertIn("\tpython/async\t", lines[0])


if __name__ == "__main__":
    unittest.main()
