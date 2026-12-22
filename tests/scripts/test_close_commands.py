"""CLI checks for review/close_commands.py and the credit and done guards that read its results."""

import json
import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import time
import unittest

import toolkit_paths

SCRIPT = pathlib.Path(os.environ.get("CLOSE_COMMANDS_SCRIPT") or toolkit_paths.REVIEW_DIR / "close_commands.py")
GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_SYSTEM": "/dev/null",
}
PLAN = "docs/plans/task/spec.md"
PASSING = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_ok(self):\n        pass\n"


class CloseCommandsTest(unittest.TestCase):
    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.tmp = pathlib.Path(temp_dir.name).resolve()
        home = self.tmp / "home"
        home.mkdir()
        self.env = {**os.environ, **GIT_ENV, "HOME": str(home), "PYTHONDONTWRITEBYTECODE": "1"}
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")

    def git(self, *args):
        done = subprocess.run(["git", *args], cwd=self.repo, env=self.env, check=True, capture_output=True, text=True)
        return done.stdout.strip()

    def commit(self, files):
        for name, body in files.items():
            target = self.repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "change")

    def plan(self, command):
        return (
            "# Task\n\nADR: no\n\n## Phase Status\n\n- [ ] Phase 1: Work\n\n## Phase 1: Work\n\n"
            f"#### Automated Verification:\n\n- [ ] **Test-verified**: it passes — `{command}`\n"
        )

    def run_script(self, script, *args):
        argv = [sys.executable, str(script), *args]
        return subprocess.run(argv, cwd=self.repo, env=self.env, capture_output=True, text=True, timeout=120)

    def close_run(self):
        return self.run_script(SCRIPT, "run", str(self.repo), "--plan", PLAN, "--base", "main")

    def start_branch(self):
        self.git("checkout", "-q", "-b", "feature/task")

    def test_credit_and_cleanup_wait_for_every_plan_test_command(self):
        command = "python3 -m unittest test_app"
        self.commit(
            {
                "test_app.py": PASSING,
                "test_other.py": PASSING,
                "CLAUDE.md": "Quality check: `python3 -m unittest discover`\n",
            }
        )
        self.start_branch()
        self.commit({PLAN: self.plan(command), "app.py": "x = 1\n"})
        log = str(self.tmp / "full.log")
        full = self.run_script(toolkit_paths.REVIEW_DIR / "full_check.py", str(self.repo), "--log", log)
        self.assertEqual(full.returncode, 0, full.stdout + full.stderr)

        def credit():
            return self.run_script(
                toolkit_paths.REVIEW_DIR / "loop_credit.py",
                *("record", str(self.repo), "--base", "main", "--reason", "no_actionable_findings"),
                *("--scope", "branch-exit", "--reviewers", "none", "--plan", PLAN),
            )

        def cleanup():
            tree = self.git("rev-parse", "HEAD^{tree}")
            return self.run_script(
                toolkit_paths.LIB_DIR / "close_state.py",
                *("prepare-cleanup", str(self.repo), "--task-dir", "docs/plans/task", "--reviewed-tree", tree),
            )

        for refused in (credit(), cleanup()):
            self.assertEqual(refused.returncode, 1, refused.stdout)
            self.assertIn(command, refused.stdout)

        ran = self.close_run()
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        for allowed in (credit(), cleanup()):
            self.assertEqual(allowed.returncode, 0, allowed.stdout + allowed.stderr)

    def test_a_run_killed_during_the_base_run_keeps_the_branch_result(self):
        branch_runs = self.tmp / "branch-runs"
        in_base = self.tmp / "in-base"
        body = (
            "import os\nimport time\nimport unittest\n\n\nclass T(unittest.TestCase):\n"
            "    def test_broken(self):\n"
            f"        if os.getcwd() == {str(self.repo)!r}:\n"
            f"            open({str(branch_runs)!r}, 'a').write('run\\n')\n"
            f"        elif not os.path.exists({str(in_base)!r}):\n"
            f"            open({str(in_base)!r}, 'w').close()\n"
            "            time.sleep(90)\n"
            "        self.fail('broken on both')\n"
        )
        self.commit({"test_app.py": body})
        self.start_branch()
        self.commit({PLAN: self.plan("python3 -m unittest test_app")})

        argv = [sys.executable, str(SCRIPT), "run", str(self.repo), "--plan", PLAN, "--base", "main"]
        with subprocess.Popen(argv, cwd=self.repo, env=self.env, stdout=subprocess.PIPE, text=True) as caller:
            deadline = time.monotonic() + 60
            while not in_base.exists():
                self.assertLess(time.monotonic(), deadline, "the base run never started")
                time.sleep(0.1)
            state = json.loads((self.repo / ".git/full-check/close-run.json").read_text())
            os.kill(state["command_pid"], signal.SIGTERM)
            output, _ = caller.communicate(timeout=60)
        self.assertEqual(caller.returncode, 3, output)

        again = self.close_run()
        self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
        self.assertEqual(branch_runs.read_text().splitlines(), ["run"])

    def test_a_missing_ignored_folder_is_settled_and_a_regression_still_fails(self):
        needs_folder = (
            "import os\nimport unittest\n\n\nclass T(unittest.TestCase):\n"
            "    def test_data(self):\n        open(os.path.abspath('_data/x')).close()\n"
        )
        value = "import unittest\n\nimport app\n\n\nclass T(unittest.TestCase):\n"
        value += "    def test_value(self):\n        self.assertEqual(app.VALUE, 1)\n"
        self.commit(
            {".gitignore": "_data/\n", "test_data.py": needs_folder, "test_value.py": value, "app.py": "VALUE = 1\n"}
        )
        self.start_branch()
        self.commit({PLAN: self.plan("python3 -m unittest test_data")})

        settled = self.close_run()
        self.assertEqual(settled.returncode, 0, settled.stdout + settled.stderr)
        self.assertIn("settled by rerun", settled.stdout)

        self.commit({PLAN: self.plan("python3 -m unittest test_data test_value"), "app.py": "VALUE = 2\n"})
        failed = self.close_run()
        self.assertEqual(failed.returncode, 1, failed.stdout + failed.stderr)
        verdict = failed.stdout.strip().splitlines()[-1]
        self.assertIn("test_value", verdict)
        self.assertNotIn("test_data (", verdict)

    def test_files_the_command_deletes_or_rewrites_come_back(self):
        body = (
            "import os\nimport unittest\n\n\nclass T(unittest.TestCase):\n    def test_writes(self):\n"
            "        os.remove('gone.txt')\n        open('edited.txt', 'w').write('by the test')\n"
        )
        self.commit({"test_app.py": body, "gone.txt": "tracked", "edited.txt": "committed"})
        self.start_branch()
        self.commit({PLAN: self.plan("python3 -m unittest test_app")})
        (self.repo / "edited.txt").write_text("uncommitted edit")

        ran = self.close_run()

        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        self.assertEqual((self.repo / "gone.txt").read_text(), "tracked")
        self.assertEqual((self.repo / "edited.txt").read_text(), "uncommitted edit")
        self.assertIn("may include an edit", ran.stdout)
        # A person's edit made during the run looks the same, so what was undone is kept.
        undone = list((self.repo / ".git/full-check/edit-backup").glob("*-undone/**/edited.txt"))
        self.assertEqual([copy.read_text() for copy in undone], ["by the test"])

    def test_a_failure_is_not_matched_to_a_base_that_imports_the_checkout(self):
        body = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_broken(self):\n        self.fail()\n"
        self.commit({".gitignore": ".venv/\n", "test_app.py": body})
        self.start_branch()
        self.commit({PLAN: self.plan("python3 -m unittest test_app")})
        site_packages = self.repo / ".venv/lib/python3/site-packages"
        site_packages.mkdir(parents=True)
        (site_packages / "__editable__.app.pth").write_text(f"{self.repo}\n")

        ran = self.close_run()

        self.assertEqual(ran.returncode, 1, ran.stdout + ran.stderr)
        self.assertIn("not comparable", ran.stdout)

        (site_packages / "__editable__.app.pth").unlink()
        self.env["PYTHONPATH"] = str(self.repo)
        self.commit({"app.py": "x = 1\n"})
        self.assertIn("PYTHONPATH entry", self.close_run().stdout)

    def test_a_second_test_command_in_one_item_is_not_dropped(self):
        self.commit({"test_app.py": PASSING, "test_more.py": PASSING})
        self.start_branch()
        two = self.plan("python3 -m unittest test_app").rstrip() + " and `python3 -m unittest test_more`\n"
        self.commit({PLAN: two + "- [ ] **Built**: it verifies — `python3 -m this`\n"})

        ran = self.close_run()

        self.assertEqual(ran.returncode, 1, ran.stdout + ran.stderr)
        self.assertIn("test_more", ran.stdout)
        self.assertIn("not run here: `python3 -m this`", ran.stdout)


if __name__ == "__main__":
    unittest.main()
