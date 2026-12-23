"""When a base failure excuses a failure: the same failed tests, and a base run that uses the base's code."""

import os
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
SUM_TEST = """def total(items):
    return sum(items)


def test_sums_the_items():
    assert total([1, 2]) == 4
"""
SUM_REPORT = """<testsuites><testsuite><testcase classname="test_app" name="test_sums_the_items">
<failure message="assert">test_app.py:{line}: in test_sums_the_items
    assert total([1, 2]) == 4
E   assert {received} == 4</failure>
</testcase></testsuite></testsuites>
"""
STAND_IN_PYTEST = """import os
import pathlib
import shlex

for word in shlex.split(os.environ.get("PYTEST_ADDOPTS", "")):
    if word.startswith("--junitxml="):
        pathlib.Path(word.removeprefix("--junitxml=")).write_text(pathlib.Path("report.xml").read_text())
print("=== 1 failed in 0.01s ===")
raise SystemExit(1)
"""


class CloseRunCase(LivePlanCase):
    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, env=self.env, check=True)

    def commit_close_plan(self, command):
        (self.repo / PLAN).write_text(
            "# Task\n\nADR: no\n\n## Phase Status\n\n- [ ] Phase 1: Work\n\n## Phase 1: Work\n\n"
            f"#### Automated Verification:\n\n- [ ] **Test-verified**: it passes — `{command}`\n"
        )
        self.git("add", "-A")
        self.git("commit", "-qm", "close plan")

    def close_run(self):
        return subprocess.run(
            [sys.executable, str(CLOSE_SCRIPT), "run", str(self.repo), "--plan", PLAN, "--base", "HEAD"],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )


class GuardedBaseRunTest(CloseRunCase):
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
        (self.repo / "uv.lock").write_text("version = 1\n")
        self.commit_close_plan(command)
        (self.repo / "uv.lock").write_text("version = 2\n")

        completed = self.close_run()

        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("the branch changed `uv.lock`", completed.stdout)
        self.assertIn("a person has to decide", completed.stdout)


class PytestReportCloseTest(CloseRunCase):
    """A stand-in `pytest` on PATH writes the report each side committed."""

    def setUp(self):
        super().setUp()
        programs = self.home / "bin"
        programs.mkdir()
        stand_in = programs / "pytest"
        stand_in.write_text(f"#!{sys.executable}\n{STAND_IN_PYTEST}")
        stand_in.chmod(0o755)
        self.env["PATH"] = f"{programs}{os.pathsep}{self.env['PATH']}"
        self.commit_live_repo("pytest test_app.py", SUM_TEST)
        (self.repo / "report.xml").write_text(SUM_REPORT.format(line=6, received=3))
        self.commit_close_plan("pytest test_app.py")

    def move_the_test_down(self, received):
        (self.repo / "test_app.py").write_text("# added on the branch\n" + SUM_TEST)
        (self.repo / "report.xml").write_text(SUM_REPORT.format(line=7, received=received))

    def test_the_same_failure_on_a_moved_line_passes_and_is_named(self):
        self.move_the_test_down(received=3)

        completed = self.close_run()

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertIn("failed as on the base", completed.stdout)
        self.assertIn("test_app::test_sums_the_items", completed.stdout)

    def test_another_received_value_stays_red_and_the_test_is_named(self):
        self.move_the_test_down(received=5)

        completed = self.close_run()

        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("fails differently on the base: test_app::test_sums_the_items", completed.stdout)


if __name__ == "__main__":
    unittest.main()
