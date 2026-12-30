import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

import toolkit_paths
from isolated_state import GIT_ENV

CODE_DIR = pathlib.Path(os.environ.get("CODE_SCRIPT_DIR") or toolkit_paths.CODE_DIR)
PHASE_RULINGS = CODE_DIR / "phase_rulings.py"
WRITE_STOP = CODE_DIR / "write_stop.py"
CLOSE_STATE = toolkit_paths.LIB_DIR / "close_state.py"


class PhaseRulingsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name) / "repo"
        self.root.mkdir()
        self.home = pathlib.Path(tmp.name) / "home"
        self.home.mkdir()
        self.env = {**os.environ, **GIT_ENV, "HOME": str(self.home)}
        subprocess.run(["git", "init", "-q"], cwd=self.root, env=self.env, check=True)
        (self.root / "README.md").write_text("hi\n", encoding="utf-8")
        subprocess.run(["git", "add", "README.md"], cwd=self.root, env=self.env, check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=self.root, env=self.env, check=True)

    def _run(self, script, *args):
        return subprocess.run(
            [sys.executable, str(script), *args],
            cwd=self.root,
            env=self.env,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_record_list_and_verify_user_ruling_for_current_run(self):
        rec = self._run(
            PHASE_RULINGS,
            "record",
            str(self.root),
            "--task",
            "DEMO-1",
            "--by",
            "user",
            "--scope",
            "dependency:httpx",
            "--ruling",
            "approved adding httpx",
        )
        self.assertEqual(rec.returncode, 0, rec.stderr)
        entry = json.loads(rec.stdout)

        listed = self._run(PHASE_RULINGS, "list", str(self.root), "--task", "DEMO-1", "--by", "user")
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertEqual([item["id"] for item in json.loads(listed.stdout)], [entry["id"]])

        verified = self._run(
            PHASE_RULINGS, "verify", str(self.root), "--task", "DEMO-1", "--by", "user", "--id", entry["id"]
        )
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertEqual(json.loads(verified.stdout)["scope"], "dependency:httpx")

    def test_session_ruling_does_not_verify_as_user_approval(self):
        rec = self._run(
            PHASE_RULINGS,
            "record",
            str(self.root),
            "--task",
            "DEMO-1",
            "--by",
            "session",
            "--scope",
            "dependency:httpx",
            "--ruling",
            "orchestrator prefers httpx",
        )
        self.assertEqual(rec.returncode, 0, rec.stderr)
        entry = json.loads(rec.stdout)

        verified = self._run(
            PHASE_RULINGS, "verify", str(self.root), "--task", "DEMO-1", "--by", "user", "--id", entry["id"]
        )
        self.assertEqual(verified.returncode, 1)

    def _record_user_ruling(self, task):
        rec = self._run(
            PHASE_RULINGS,
            "record",
            str(self.root),
            "--task",
            task,
            "--by",
            "user",
            "--scope",
            "ask",
            "--ruling",
            "fix it",
        )
        self.assertEqual(rec.returncode, 0, rec.stderr)

    def _verify_user_ruling(self, task):
        return self._run(PHASE_RULINGS, "verify", str(self.root), "--task", task, "--by", "user").returncode

    def test_a_ruling_of_one_task_does_not_count_for_the_next(self):
        for name in ("a", "b"):
            plan = self.root / "docs/plans" / name / "plan.md"
            plan.parent.mkdir(parents=True)
            plan.write_text("# Plan\n", encoding="utf-8")
        self._record_user_ruling("docs/plans/a/plan.md")

        for next_task in ("docs/plans/b/plan.md", "DEMO-2"):
            with self.subTest(next_task=next_task):
                self.assertEqual(self._verify_user_ruling(next_task), 1)

    def test_a_ruling_of_the_build_counts_in_a_review_and_in_the_close(self):
        plan = self.root / "docs/plans/a/plan.md"
        plan.parent.mkdir(parents=True)
        plan.write_text("# Plan\n", encoding="utf-8")
        self._record_user_ruling(str(plan))

        review = self._run(WRITE_STOP, "--start", "review-run-loop.md", "review-stop.md")
        self.assertEqual(review.returncode, 0, review.stderr)
        close = self._run(CLOSE_STATE, "preflight", ".", "--base", "HEAD")
        self.assertEqual(close.returncode, 0, close.stderr)
        self.assertEqual(self._verify_user_ruling("docs/plans/a"), 0)

    def test_a_list_with_no_task_holds_the_rulings_of_the_checked_out_branch(self):
        for branch in ("feature/a", "feature/b"):
            subprocess.run(["git", "switch", "-qc", branch], cwd=self.root, env=self.env, check=True)
            self._record_user_ruling(f"ticket of {branch}")

        listed = self._run(PHASE_RULINGS, "list", str(self.root), "--by", "user")

        self.assertEqual([row["task"] for row in json.loads(listed.stdout)], ["ticket of feature/b"], listed.stderr)

    def test_malformed_rulings_file_fails_loudly(self):
        rulings_path = self.root / ".git" / "code-phase" / "rulings.jsonl"
        rulings_path.parent.mkdir()
        rulings_path.write_text("{not valid json\n", encoding="utf-8")

        result = self._run(PHASE_RULINGS, "verify", str(self.root), "--task", "DEMO-1", "--by", "user")
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
