import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

import toolkit_paths

CODE_DIR = pathlib.Path(os.environ.get("CODE_SCRIPT_DIR") or toolkit_paths.CODE_DIR)
PHASE_RULINGS = CODE_DIR / "phase_rulings.py"
PHASE_START = CODE_DIR / "phase_start.py"

GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_SYSTEM": "/dev/null",
}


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
        started = self._run(PHASE_START, "--new-run")
        self.assertEqual(started.returncode, 0, started.stderr)

        rec = self._run(
            PHASE_RULINGS,
            "record",
            str(self.root),
            "--by",
            "user",
            "--scope",
            "dependency:httpx",
            "--ruling",
            "approved adding httpx",
        )
        self.assertEqual(rec.returncode, 0, rec.stderr)
        entry = json.loads(rec.stdout)

        listed = self._run(PHASE_RULINGS, "list", str(self.root), "--by", "user")
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertEqual([item["id"] for item in json.loads(listed.stdout)], [entry["id"]])

        verified = self._run(PHASE_RULINGS, "verify", str(self.root), "--by", "user", "--id", entry["id"])
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertEqual(json.loads(verified.stdout)["scope"], "dependency:httpx")

    def test_session_ruling_does_not_verify_as_user_approval(self):
        started = self._run(PHASE_START, "--new-run")
        self.assertEqual(started.returncode, 0, started.stderr)

        rec = self._run(
            PHASE_RULINGS,
            "record",
            str(self.root),
            "--by",
            "session",
            "--scope",
            "dependency:httpx",
            "--ruling",
            "orchestrator prefers httpx",
        )
        self.assertEqual(rec.returncode, 0, rec.stderr)
        entry = json.loads(rec.stdout)

        verified = self._run(PHASE_RULINGS, "verify", str(self.root), "--by", "user", "--id", entry["id"])
        self.assertEqual(verified.returncode, 1)

    def test_new_run_and_stale_run_id_do_not_carry_prior_approvals(self):
        self.assertEqual(self._run(PHASE_START, "--new-run").returncode, 0)
        rec = self._run(
            PHASE_RULINGS,
            "record",
            str(self.root),
            "--by",
            "user",
            "--scope",
            "dependency:httpx",
            "--ruling",
            "approved",
        )
        self.assertEqual(rec.returncode, 0, rec.stderr)
        prior_row = rec.stdout

        self.assertEqual(self._run(PHASE_START, "--new-run").returncode, 0)
        self.assertEqual(self._run(PHASE_RULINGS, "verify", str(self.root), "--by", "user").returncode, 1)

        # Even if a prior run's row is present in rulings.jsonl, mismatched run_id is filtered out.
        rulings_path = self.root / ".git" / "code-phase" / "rulings.jsonl"
        rulings_path.write_text(prior_row, encoding="utf-8")
        listed = self._run(PHASE_RULINGS, "list", str(self.root), "--by", "user")
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertEqual(json.loads(listed.stdout), [])

        # Missing start.json fails closed; malformed start.json fails loudly (exit 2).
        start_path = self.root / ".git" / "code-phase" / "start.json"
        start_path.unlink()
        missing = self._run(PHASE_RULINGS, "list", str(self.root), "--by", "user")
        self.assertEqual(missing.returncode, 0, missing.stderr)
        self.assertEqual(json.loads(missing.stdout), [])

        start_path.write_text("{corrupt\n", encoding="utf-8")
        corrupt = self._run(PHASE_RULINGS, "list", str(self.root), "--by", "user")
        self.assertEqual(corrupt.returncode, 2)

    def test_malformed_rulings_file_fails_loudly(self):
        self.assertEqual(self._run(PHASE_START, "--new-run").returncode, 0)
        rulings_path = self.root / ".git" / "code-phase" / "rulings.jsonl"
        rulings_path.write_text("{not valid json\n", encoding="utf-8")

        result = self._run(PHASE_RULINGS, "verify", str(self.root), "--by", "user")
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
