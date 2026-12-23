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

import fake_gh
import suites_setting_file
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
# `manage.py test` as Django loads it: a directory label is discovered, another is loaded by name, a test runs once.
MANAGE = """import os
import sys
import unittest

arguments = sys.argv[2:]
with open(RUNS, "a") as runs:
    runs.write(" ".join(sys.argv[1:]) + chr(10))
verbosity = 1
if "-v" in arguments:
    at = arguments.index("-v")
    verbosity = int(arguments[at + 1])
    del arguments[at : at + 2]

sys.path.insert(0, os.getcwd())
loader = unittest.TestLoader()
found = {}


def add(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            add(test)
        else:
            found[test.id()] = test


for label in arguments or ["."]:
    if os.path.isdir(label):
        add(loader.discover(label, top_level_dir="."))
    else:
        add(loader.loadTestsFromName(label))
result = unittest.TextTestRunner(verbosity=verbosity).run(unittest.TestSuite(found.values()))
sys.exit(not result.wasSuccessful())
"""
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

    def triage(self):
        stated = self.run_script(SCRIPT, "triage", str(self.repo), "--plan", PLAN, "--none")
        self.assertEqual(stated.returncode, 0, stated.stdout + stated.stderr)

    def close_run(self):
        self.triage()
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
        self.triage()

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

    def test_a_new_failure_that_shows_only_with_an_ignored_file_is_not_settled_by_rerun(self):
        body = (
            "import pathlib\nimport unittest\n\nimport app\n\n\nclass T(unittest.TestCase):\n    def test_data(self):\n"
            "        fixture = pathlib.Path('fixture.txt')\n        if not fixture.exists():\n"
            "            self.skipTest('no fixture')\n        self.assertEqual(fixture.read_text(), app.VALUE)\n"
        )
        self.commit({".gitignore": "fixture.txt\n", "test_data.py": body, "app.py": "VALUE = 'picture'\n"})
        self.start_branch()
        self.commit({PLAN: self.plan("python3 -m unittest test_data"), "app.py": "VALUE = 'other'\n"})
        (self.repo / "fixture.txt").write_text("picture")

        ran = self.close_run()

        self.assertEqual(ran.returncode, 1, ran.stdout + ran.stderr)
        self.assertNotIn("settled by rerun", ran.stdout)

    def test_a_new_failure_hidden_by_a_generated_ignored_file_is_not_settled_by_rerun(self):
        body = (
            "import pathlib\nimport unittest\n\n\nclass T(unittest.TestCase):\n    def test_data(self):\n"
            "        self.assertEqual(pathlib.Path('built.txt').read_text(), 'old')\n"
        )
        self.commit({".gitignore": "built.txt\n", "test_data.py": body})
        self.start_branch()
        self.commit({PLAN: self.plan("python3 -m unittest test_data")})
        # As a build step leaves it after the branch changed its source.
        (self.repo / "built.txt").write_text("new")

        ran = self.close_run()

        self.assertEqual(ran.returncode, 1, ran.stdout + ran.stderr)
        self.assertNotIn("settled by rerun", ran.stdout)

    def commit_submodule(self, content):
        folder = self.repo / "vendor"
        folder.mkdir(exist_ok=True)
        (folder / "a.txt").write_text(content)
        for args in (("init", "-q"), ("add", "-A"), ("commit", "-qm", content)):
            subprocess.run(["git", *args], cwd=folder, env=self.env, check=True, capture_output=True)

    def commit_submodule_test(self):
        body = (
            "import pathlib\nimport unittest\n\nimport app\n\n\nclass T(unittest.TestCase):\n    def test_data(self):\n"
            "        found = [p for p in pathlib.Path('vendor').glob('*.txt') if p.read_text() == app.VALUE]\n"
            "        self.assertEqual(len(found), 1)\n"
        )
        self.commit_submodule("picture")
        self.commit({"test_data.py": body, "app.py": "VALUE = 'picture'\n"})
        self.start_branch()

    def test_a_new_failure_that_needs_a_submodule_is_not_excused(self):
        self.commit_submodule_test()
        self.commit({PLAN: self.plan("python3 -m unittest test_data"), "app.py": "VALUE = 'other'\n"})

        ran = self.close_run()

        self.assertEqual(ran.returncode, 1, ran.stdout + ran.stderr)
        self.assertIn("not comparable: `python3 -m unittest test_data`", ran.stdout)
        self.assertIn("has the submodule `vendor`", ran.stdout)
        self.assertEqual((self.repo / "vendor/a.txt").read_text(), "picture")

    def test_a_failure_the_branch_causes_by_changing_a_submodule_is_not_excused(self):
        self.commit_submodule_test()
        self.commit_submodule("broken")
        self.commit({PLAN: self.plan("python3 -m unittest test_data")})

        ran = self.close_run()

        self.assertEqual(ran.returncode, 1, ran.stdout + ran.stderr)
        self.assertIn("has the submodule `vendor`", ran.stdout)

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

    def test_a_file_deleted_before_the_run_and_written_by_it_is_removed_again(self):
        body = (
            "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_writes(self):\n"
            "        open('gone.txt', 'w').write('by the test')\n"
        )
        self.commit({"test_app.py": body, "gone.txt": "tracked"})
        self.start_branch()
        self.commit({PLAN: self.plan("python3 -m unittest test_app")})
        (self.repo / "gone.txt").unlink()

        ran = self.close_run()

        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        self.assertFalse((self.repo / "gone.txt").exists())

    def django_project(self, *packages):
        runs = self.tmp / "runs"
        files = {"manage.py": MANAGE.replace("RUNS", repr(str(runs)))}
        for package in packages:
            files[f"{package}/__init__.py"] = ""
        return runs, files

    def test_a_covered_command_is_not_run_and_counts_only_while_its_cover_is_green(self):
        runs, files = self.django_project("stock")
        wide, narrow = "python3 manage.py test", "python3 manage.py test stock"
        shared = "python3 manage.py test stock ."
        files["stock/test_code.py"] = (
            "import pathlib\nimport unittest\n\n\nclass T(unittest.TestCase):\n    def test_code(self):\n"
            "        self.assertEqual(pathlib.Path('code.txt').read_text(), '0')\n"
        )
        # A test only the no-label command names, so the shared run shows what that command loads itself.
        self.commit({**files, "code.txt": "0", "test_top.py": PASSING})
        self.start_branch()
        item = f"- [ ] **Test-verified**: it passes — `{wide}`\n"
        self.commit({PLAN: self.plan(narrow) + item})

        green = self.close_run()

        self.assertEqual(green.returncode, 0, green.stdout + green.stderr)
        self.assertEqual(runs.read_text().splitlines(), ["test -v 2 stock ."])
        self.assertIn(f"covered: `{narrow}` (green in `{shared}`)", green.stdout)

        self.commit({"code.txt": "1"})
        problem = self.run_script(SCRIPT, "problem", str(self.repo), "--plan", PLAN)
        self.assertEqual(problem.returncode, 1, problem.stdout)
        red = self.close_run()
        self.assertEqual(red.returncode, 1, red.stdout + red.stderr)
        self.assertNotIn("test stock", runs.read_text())
        self.assertIn(f"fix `{shared}`", red.stdout)

        # With the base on the same commit, the same failure is the base's.
        self.git("branch", "-f", "main", "HEAD")
        excused = self.close_run()

        self.assertEqual(excused.returncode, 0, excused.stdout + excused.stderr)
        covered = f"covered: `{narrow}` (green in `{shared}`, settled by rerun: FAIL: test_code"
        self.assertIn(covered, excused.stdout)

    def test_overlapping_commands_run_once_and_an_answer_for_that_run_counts_for_each(self):
        runs, files = self.django_project("order", "stock", "audit")
        for package in ("order", "stock", "audit"):
            files[f"{package}/test_one.py"] = PASSING
        # The run ends with no summary, so there is nothing to compare.
        files["audit/test_one.py"] = PASSING.replace("pass\n", "__import__('os')._exit(0)\n")
        self.commit(files)
        self.start_branch()
        first, second = "python3 manage.py test order stock", "python3 manage.py test order audit"
        item = f"- [ ] **Test-verified**: it passes — `{second}`\n"
        self.commit({PLAN: self.plan(first) + item})
        merged = "python3 manage.py test order stock audit"

        ran = self.close_run()

        self.assertEqual(ran.returncode, 1, ran.stdout + ran.stderr)
        self.assertEqual(runs.read_text().splitlines(), ["test -v 2 order stock audit"])
        self.assertIn(f"answer or fix `{merged}`", ran.stdout)
        answered = self.run_script(
            SCRIPT,
            *("answer", str(self.repo), "--plan", PLAN, "--command", merged, "--reason", "seen", "--by", "a person"),
        )
        self.assertEqual(answered.returncode, 0, answered.stdout + answered.stderr)
        problem = self.run_script(SCRIPT, "problem", str(self.repo), "--plan", PLAN)
        self.assertEqual(problem.returncode, 0, problem.stdout)

    def test_a_wide_label_gets_no_credit_for_tests_a_narrower_label_loaded(self):
        _runs, files = self.django_project("stock")
        self.commit(files)
        self.start_branch()
        # No __init__.py in stock/tests, so discovery of `stock` never reaches the module.
        two_tests = PASSING + "\n    def test_more(self):\n        pass\n"
        item = "- [ ] **Test-verified**: it passes — `python3 manage.py test stock.tests.test_new`\n"
        self.commit({"stock/tests/test_new.py": two_tests, PLAN: self.plan("python3 manage.py test stock") + item})

        ran = self.close_run()

        self.assertEqual(ran.returncode, 1, ran.stdout + ran.stderr)

    def test_a_label_for_an_absent_class_is_not_proven_by_a_wider_command(self):
        _runs, files = self.django_project("stock")
        self.commit(files)
        self.start_branch()
        item = "- [ ] **Test-verified**: it passes — `python3 manage.py test stock.test_one.Missing`\n"
        self.commit({"stock/test_one.py": PASSING, PLAN: self.plan("python3 manage.py test stock") + item})

        ran = self.close_run()

        self.assertEqual(ran.returncode, 1, ran.stdout + ran.stderr)

    def test_a_command_left_to_ci_counts_only_once_ci_is_green_on_head(self):
        self.commit({"test_one.py": PASSING, ".github/workflows/script-tests.yml": "name: tests\n"})
        self.commit({"CLAUDE.md": "Full suite: CI\n"})
        self.start_branch()
        self.commit({PLAN: self.plan("python3 -m unittest discover")})
        head = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/remotes/origin/feature/task", head)
        source = suites_setting_file.setting_source(self, "on\n")
        worker = self.tmp / "worker.py"
        worker.write_text(
            f"import sys\nsys.path.insert(0, {str(SCRIPT.parent)!r})\nimport close_commands\n"
            f"import suites_on_github\nsuites_on_github.DEFAULT_SOURCE = suites_on_github.Source(*{tuple(source)!r})\n"
            "close_commands.WAIT_SECONDS, close_commands.CI_POLL_SECONDS, close_commands.CI_GRACE_SECONDS = 1, 0.1, 0\n"
            "raise SystemExit(close_commands.main(sys.argv[1:]))\n"
        )
        self.env.pop("SUITES_ON_GITHUB_OFF", None)
        run = ("run", str(self.repo), "--plan", PLAN, "--base", "main", "--worker")
        answer = ("answer", str(self.repo), "--plan", PLAN, "--command", "python3 -m unittest discover")

        def entry(workflow, status="completed", conclusion="success"):
            run_row = fake_gh.run_list_entry(1, workflow, status, conclusion, head)
            return {**run_row, "event": "push"}

        def github_says(status, conclusion, suite=True):
            rows = [entry("tests", status, conclusion)] if suite else [entry("lint")]
            # Only the query that names the suite's workflow leaves the other runs out.
            of_suite = json.dumps(rows if suite else [])
            prefix = f"case \"$*\" in *--workflow*) printf '%s' '{of_suite}'; exit 0;; esac\n"
            fake_gh.patch_path(self, stdout=json.dumps(rows), body_prefix=prefix)
            self.env["PATH"] = os.environ["PATH"]

        github_says("completed", "success", suite=False)
        lint_only = self.run_script(worker, *run)
        self.assertEqual(lint_only.returncode, 1, lint_only.stdout + lint_only.stderr)
        self.assertIn("cannot run here", lint_only.stdout)

        github_says("in_progress", "")
        pending = self.run_script(worker, *run)
        self.assertEqual(pending.returncode, 4, pending.stdout + pending.stderr)
        self.assertEqual(self.run_script(SCRIPT, "problem", str(self.repo), "--plan", PLAN).returncode, 1)

        github_says("completed", "failure")
        refused = self.run_script(SCRIPT, *answer, "--reason", "local run", "--by", "me")
        self.assertEqual(refused.returncode, 1, refused.stdout)

        github_says("completed", "success")
        plan_file = self.repo / PLAN
        plan_file.write_text(plan_file.read_text().replace("- [ ] Phase 1", "- [x] Phase 1"))
        problem = self.run_script(SCRIPT, "problem", str(self.repo), "--plan", PLAN)
        self.assertEqual(problem.returncode, 0, problem.stdout)
        self.assertIn(f"deferred to CI, green on {head}", problem.stdout)
        self.assertNotIn("passed:", problem.stdout)

    def test_a_stopped_command_gets_its_deleted_file_back(self):
        waiting = self.tmp / "waiting"
        body = (
            "import os\nimport time\nimport unittest\n\n\nclass T(unittest.TestCase):\n    def test_waits(self):\n"
            f"        os.remove('gone.txt')\n        open({str(waiting)!r}, 'w').close()\n        time.sleep(90)\n"
        )
        self.commit({"test_one.py": PASSING, "test_two.py": body, "gone.txt": "tracked"})
        self.start_branch()
        plan = self.plan("python3 -m unittest test_one")
        self.commit({PLAN: plan + "- [ ] **Waits**: it passes — `python3 -m unittest test_two`\n"})
        self.triage()

        argv = [sys.executable, str(SCRIPT), "run", str(self.repo), "--plan", PLAN, "--base", "main"]
        with subprocess.Popen(argv, cwd=self.repo, env=self.env, stdout=subprocess.PIPE, text=True) as caller:
            deadline = time.monotonic() + 60
            while not waiting.exists():
                self.assertLess(time.monotonic(), deadline, "the second command never started")
                time.sleep(0.1)
            state = json.loads((self.repo / ".git/full-check/close-run.json").read_text())
            os.kill(state["command_pid"], signal.SIGTERM)
            output, _ = caller.communicate(timeout=60)
        self.assertEqual(caller.returncode, 3, output)
        self.assertEqual((self.repo / "gone.txt").read_text(), "tracked")

        problem = self.run_script(SCRIPT, "problem", str(self.repo), "--plan", PLAN)
        self.assertIn("passed: `python3 -m unittest test_one`", problem.stdout)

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

        answered = self.run_script(
            SCRIPT,
            *("answer", str(self.repo), "--plan", PLAN, "--command", "python3 -m unittest test_app"),
            *("--reason", "checked by hand", "--by", "me"),
        )
        self.assertEqual(answered.returncode, 0, answered.stdout)
        problem = self.run_script(SCRIPT, "problem", str(self.repo), "--plan", PLAN)
        for after in (self.close_run(), problem):
            self.assertEqual(after.returncode, 0, after.stdout)
            self.assertIn("answered by a person", after.stdout)
            self.assertNotIn("passed:", after.stdout)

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
        self.assertIn("the long tests do not start", ran.stdout)

    def test_one_search_listed_twice_is_judged_by_each_item(self):
        self.commit({"app.py": "needle = 1\n"})
        self.start_branch()
        search = "rg needle app.py"
        gone = f"- [ ] **Verified**: the name is gone, no match — `{search}`\n"
        present = self.plan(search).replace("**Test-verified**: it passes", "**Verified**: the name is present")
        self.commit({PLAN: present + gone})

        ran = self.run_script(SCRIPT, "run", str(self.repo), "--plan", PLAN, "--base", "main", "--quick")

        self.assertEqual(ran.returncode, 1, ran.stdout + ran.stderr)
        self.assertEqual(ran.stdout.count(f"running `{search}`"), 1, ran.stdout)
        self.assertIn(f"passed: `{search}`", ran.stdout)
        self.assertIn(f"failed: `{search}`", ran.stdout)

    def test_the_long_tests_start_only_on_a_triage_statement_of_this_tree(self):
        self.commit({"test_app.py": PASSING, "CLAUDE.md": "Quality check: `python3 -m unittest test_app`\n"})
        self.start_branch()
        self.commit({PLAN: self.plan("python3 -m unittest test_app")})

        def full_check():
            log = str(self.tmp / "full.log")
            script = toolkit_paths.REVIEW_DIR / "full_check.py"
            return self.run_script(script, str(self.repo), "--log", log, "--close", "--plan", PLAN)

        self.triage()
        started = full_check()
        self.assertEqual(started.returncode, 0, started.stdout + started.stderr)

        self.commit({"app.py": "x = 1\n"})
        run = self.run_script(SCRIPT, "run", str(self.repo), "--plan", PLAN, "--base", "main")
        for refused in (full_check(), run):
            self.assertEqual(refused.returncode, 1, refused.stdout)
            self.assertIn("made on another tree", refused.stdout)

    def test_a_command_waiting_for_its_shared_run_does_not_stop_the_long_run(self):
        _runs, files = self.django_project("stock")
        narrow = "python3 manage.py test stock"
        item = "- [ ] **Test-verified**: it passes — `python3 manage.py test`\n"
        files["stock/test_one.py"] = PASSING
        self.commit({**files, "test_top.py": PASSING})
        self.start_branch()
        self.commit({PLAN: self.plan(narrow) + item})

        dry = self.run_script(toolkit_paths.TOOLS_DIR / "criteria_dry_run.py", PLAN, "--scoped-only")

        self.assertNotIn("FLAG", dry.stdout, dry.stdout + dry.stderr)
        ran = self.close_run()
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        self.assertIn(f"covered: `{narrow}`", ran.stdout)

    def test_a_run_that_only_skips_its_test_is_no_pass(self):
        skipped = PASSING.replace("    def test_ok", "    @unittest.skip('later')\n    def test_ok")
        self.commit({"test_app.py": skipped})
        self.start_branch()
        self.commit({PLAN: self.plan("python3 -m unittest test_app")})

        ran = self.close_run()

        self.assertEqual(ran.returncode, 1, ran.stdout + ran.stderr)
        self.assertIn("ran no test", ran.stdout)


if __name__ == "__main__":
    unittest.main()
