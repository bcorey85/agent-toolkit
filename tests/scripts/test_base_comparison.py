"""A base failure excuses nothing when the base run would use the branch's code or packages."""

import subprocess
import sys
import unittest

import toolkit_paths
from test_targeted_review_check import PLAN, UNITTEST_COMMAND, LivePlanCase

CLOSE_SCRIPT = toolkit_paths.REVIEW_DIR / "close_commands.py"
BROKEN_TEST = """import unittest


class AppTest(unittest.TestCase):
    def test_value(self):
        self.fail("broken on both")
"""


class GuardedBaseRunTest(LivePlanCase):
    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, env=self.env, check=True)

    def test_a_phase_failure_is_refused_when_the_base_would_import_the_checkout(self):
        self.commit_live_repo(UNITTEST_COMMAND, BROKEN_TEST)
        self.change_test_file()
        with (self.repo / ".git/info/exclude").open("a") as exclude:
            exclude.write(".venv/\n")
        site_packages = self.repo / ".venv/lib/python3/site-packages"
        site_packages.mkdir(parents=True)
        (site_packages / "__editable__.app.pth").write_text(f"{self.repo.resolve()}\n")

        completed = self.targeted()

        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("imports the checkout's code", completed.stdout)
        self.assertNotIn("tree", self.last_evidence())

    def test_a_close_failure_is_refused_when_the_branch_changed_the_lockfile(self):
        command = "python3 -m unittest test_app"
        self.commit_live_repo(command, BROKEN_TEST)
        (self.repo / PLAN).write_text(
            "# Task\n\nADR: no\n\n## Phase Status\n\n- [ ] Phase 1: Work\n\n## Phase 1: Work\n\n"
            f"#### Automated Verification:\n\n- [ ] **Test-verified**: it passes — `{command}`\n"
        )
        (self.repo / "uv.lock").write_text("version = 1\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "lockfile")
        (self.repo / "uv.lock").write_text("version = 2\n")

        completed = subprocess.run(
            [sys.executable, str(CLOSE_SCRIPT), "run", str(self.repo), "--plan", PLAN, "--base", "HEAD"],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )

        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("the branch changed `uv.lock`", completed.stdout)
        self.assertIn("a person has to decide", completed.stdout)


if __name__ == "__main__":
    unittest.main()
