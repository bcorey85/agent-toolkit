"""A waiting criterion, through the `record` command and the credit and cleanup commands."""

import contextlib
import io
import json
import subprocess
import sys
import unittest

import toolkit_paths

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
import verifier_rows
from test_close_commands import PASSING
from test_verifier_rows import CLOSE_PASS_DONE_ROW, CLOSE_PASS_SPEC
from verifier_rows_fixture import RowsBase, done_row


class WaitingRowTest(RowsBase):
    def record(self, *extra):
        rows = self.covering_rows(self.inputs(), *extra)
        reply = self.reply(rows)
        # Outside the repo, so the full check still covers its tree.
        report = self.temp_root / "report.json"
        report.write_text(json.dumps(reply))
        argv = ["record", "--repo", str(self.repo), "--base", self.base]
        argv += ["--criteria", "docs/plans/LED-9-thing", "--report", str(report)]
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            code = verifier_rows.main(argv)
        self.assertEqual(0, code, printed.getvalue())
        return json.loads(printed.getvalue())

    def run_script(self, script, *args):
        argv = [sys.executable, str(script), *args]
        env = {**self.env, "PYTHONDONTWRITEBYTECODE": "1"}
        return subprocess.run(argv, cwd=self.repo, env=env, capture_output=True, text=True, timeout=120)

    def credit_and_cleanup(self):
        tree = self.git("rev-parse", "HEAD^{tree}").strip()
        credit = self.run_script(
            toolkit_paths.REVIEW_DIR / "loop_credit.py",
            *("record", str(self.repo), "--base", self.base, "--reason", "no_actionable_findings"),
            *("--scope", "branch-exit", "--reviewers", "code-reviewer", "--reviewed-tree", tree),
            *("--plan", "docs/plans/LED-9-thing/spec.md", "--criteria-run"),
        )
        cleanup = self.run_script(
            toolkit_paths.LIB_DIR / "close_state.py",
            *("prepare-cleanup", str(self.repo), "--task-dir", "docs/plans/LED-9-thing", "--reviewed-tree", tree),
        )
        return credit, cleanup

    def assert_refused_for_the_waiting_criterion(self):
        for refused in self.credit_and_cleanup():
            self.assertEqual(1, refused.returncode, refused.stdout + refused.stderr)
            self.assertIn("still waiting for their proof: AC1", refused.stdout)

    def test_a_waiting_criterion_blocks_until_a_later_report_proves_it(self):
        self.write("CLAUDE.md", "Quality check: `python3 -m unittest discover`\n")
        self.write("test_app.py", PASSING)
        self.task_dir()
        log = str(self.temp_root / "full.log")
        full = self.run_script(toolkit_paths.REVIEW_DIR / "full_check.py", str(self.repo), "--log", log)
        self.assertEqual(0, full.returncode, full.stdout + full.stderr)

        waiting = self.record({**done_row("AC1"), "verdict": "waiting"})

        self.assertEqual(0, waiting["gaps"])
        self.assertEqual(["AC1: item"], [row["item"] for row in waiting["waiting"]])
        self.assert_refused_for_the_waiting_criterion()

        self.record({**done_row("AC1"), "verdict": "needs-manual"})
        self.assert_refused_for_the_waiting_criterion()

        self.record(done_row("AC1"))
        for allowed in self.credit_and_cleanup():
            self.assertEqual(0, allowed.returncode, allowed.stdout + allowed.stderr)

    def test_a_done_row_for_the_open_close_pass_settles_its_waiting_item(self):
        self.task_dir(spec=CLOSE_PASS_SPEC)
        self.record({**CLOSE_PASS_DONE_ROW, "verdict": "waiting"})

        settled = self.record(CLOSE_PASS_DONE_ROW)

        self.assertEqual(1, settled["deferred"])
        self.assertEqual([], settled["waiting"])


if __name__ == "__main__":
    unittest.main()
