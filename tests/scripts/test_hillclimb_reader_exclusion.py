"""Tests for excluding a hillclimb run's own reader subagents and post-cutoff subagents."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

from hillclimb_reads_test_support import (
    LONG_LINE,
    PERSISTED,
    SCRIPT,
    SESSION,
    SESSION_ENV,
    assistant_row,
    result_row,
    stamp_at,
    user_row,
)


class HillclimbReaderExclusionCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = pathlib.Path(self.tmp.name)
        self.config = root / "config"
        self.state = root / "state"
        self.project = self.config / "projects" / "-proj"
        self.project.mkdir(parents=True)
        self.env = {**os.environ, "CLAUDE_CONFIG_DIR": str(self.config), "XDG_CACHE_HOME": str(self.state)}
        self.env.pop(SESSION_ENV, None)

    def write(self, name, rows):
        file = self.project / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        return file

    def run_script(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            env=self.env,
            capture_output=True,
            text=True,
            timeout=60,
            start_new_session=True,
        )

    def save_done(self, run):
        saved = self.run_script("moments", run, "t1", "--done")
        self.assertEqual(saved.returncode, 0, saved.stderr)

    def test_check_excludes_readers_with_pre_until_attachment_and_keeps_in_window_subagents(self):
        self.write(f"{SESSION}.jsonl", [user_row("hello", stamp_at(0)), assistant_row(LONG_LINE, stamp_at(1))])
        listed = self.run_script("list", SESSION, "--until", stamp_at(5))
        self.assertEqual(listed.returncode, 0, listed.stderr)
        run = listed.stdout.split()[1]
        self.run_script("next", run, "t1")
        self.run_script("next", run, "t1", "--quote", LONG_LINE)
        self.save_done(run)
        queued = {
            "type": "attachment",
            "timestamp": stamp_at(3),
            "attachment": {"type": "queued_command", "command": "/hillclimb"},
        }
        reader_rows = [
            queued,
            user_row(f"Read reader-brief.md and follow it for run {run} group t1.", stamp_at(20)),
            assistant_row("reading page 1", stamp_at(21)),
        ]
        self.write(f"{SESSION}/subagents/agent-reader.jsonl", reader_rows)
        late_name = "post-cutoff.txt"
        post_cutoff_rows = [
            queued,
            user_row("post-cutoff work", stamp_at(20)),
            result_row(PERSISTED.format(name=late_name), stamp_at(21)),
        ]
        self.write(f"{SESSION}/subagents/agent-post-cutoff.jsonl", post_cutoff_rows)
        stored = self.project / SESSION / "tool-results" / late_name
        stored.parent.mkdir(parents=True)
        stored.write_text(LONG_LINE + "\n")
        checked = self.run_script("check", run)
        self.assertEqual(checked.returncode, 0, checked.stdout)
        self.assertNotIn("agent-reader.jsonl", checked.stdout)
        self.assertNotIn("agent-post-cutoff.jsonl", checked.stdout)
        relisted = self.run_script("list", "--run", run)
        self.assertEqual(relisted.returncode, 0, relisted.stderr)
        self.assertIn("transcripts: 1\n", relisted.stdout)
        self.assertNotIn("agent-reader.jsonl", relisted.stdout)
        self.assertNotIn("agent-post-cutoff.jsonl", relisted.stdout)
        self.assertNotIn(late_name, relisted.stdout)
        self.write(f"{SESSION}/subagents/agent-real.jsonl", [queued, user_row("in-window work", stamp_at(4))])
        with_real = self.run_script("check", run)
        self.assertEqual(with_real.returncode, 1, with_real.stdout)
        self.assertIn("agent-real.jsonl", with_real.stdout)
        self.assertNotIn("agent-reader.jsonl", with_real.stdout)
        relisted_real = self.run_script("list", "--run", run)
        self.assertEqual(relisted_real.returncode, 0, relisted_real.stderr)
        self.assertIn("transcripts: 2\n", relisted_real.stdout)
        self.assertIn("agent-real.jsonl", relisted_real.stdout)
        self.assertNotIn("agent-reader.jsonl", relisted_real.stdout)
        self.assertNotIn("agent-post-cutoff.jsonl", relisted_real.stdout)

    def test_check_excludes_own_reader_in_open_window_explicit_id_run(self):
        self.write(f"{SESSION}.jsonl", [user_row("hello"), assistant_row(LONG_LINE)])
        listed = self.run_script("list", SESSION)
        self.assertEqual(listed.returncode, 0, listed.stderr)
        run = listed.stdout.split()[1]
        printed = self.run_script("next", run, "t1")
        self.assertEqual(printed.returncode, 0, printed.stderr)
        self.run_script("next", run, "t1", "--quote", LONG_LINE)
        self.save_done(run)
        reader_rows = [
            user_row(f"Read reader-brief.md and follow it for run {run} group t1.", stamp_at(20)),
            result_row(printed.stdout, stamp_at(21)),
        ]
        self.write(f"{SESSION}/subagents/agent-reader.jsonl", reader_rows)
        checked = self.run_script("check", run)
        self.assertEqual(checked.returncode, 0, checked.stdout)
        self.assertNotIn("agent-reader.jsonl", checked.stdout)
        relisted = self.run_script("list", "--run", run)
        self.assertEqual(relisted.returncode, 0, relisted.stderr)
        self.assertIn("transcripts: 1\n", relisted.stdout)
        self.assertNotIn("agent-reader.jsonl", relisted.stdout)


if __name__ == "__main__":
    unittest.main()
