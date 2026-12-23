"""When a base failure excuses a failure: the same failed tests, and a base run that uses the base's code."""

import json
import os
import subprocess
import sys
import unittest

import toolkit_paths
from test_targeted_review_check import PLAN, SCRIPT, UNITTEST_COMMAND, LivePlanCase

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
import full_check_receipt

CLOSE_SCRIPT = toolkit_paths.REVIEW_DIR / "close_commands.py"
BROKEN_TEST = """import unittest


class AppTest(unittest.TestCase):
    def test_value(self):
        self.fail("broken on both")
"""
VALUE_TEST = """import unittest

import app


class Old(unittest.TestCase):
    def test_old(self):
        self.assertEqual(app.VALUE, 0)
"""
DATA_TEST = """import pathlib
import unittest


class DataTest(unittest.TestCase):
    def test_data(self):
        self.assertEqual(pathlib.Path("data.txt").read_text(), "expected")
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
import sys

for word in sys.argv[1:]:
    if word.endswith(".py") and not pathlib.Path(word).is_file():
        print(f"ERROR: file or directory not found: {word}")
        raise SystemExit(4)
for word in shlex.split(os.environ.get("PYTEST_ADDOPTS", "")):
    if word.startswith("--junitxml="):
        report = pathlib.Path("report.xml").read_text()
        # The committed report is the failure without this file.
        if pathlib.Path("fixture.txt").is_file():
            report = report.replace("assert 3 == 4", "assert 7 == 99")
        pathlib.Path(word.removeprefix("--junitxml=")).write_text(report)
if pathlib.Path("needs_sibling.txt").is_file() and not pathlib.Path("../node_modules/sibling.txt").is_file():
    print("E   FileNotFoundError: [Errno 2] No such file or directory: '../node_modules/sibling.txt'")
# A test that passes only when a file under `data/` holds the wanted value.
wanted = pathlib.Path("wanted.txt")
if wanted.is_file() and any(path.read_text() == wanted.read_text() for path in pathlib.Path("data").glob("*.txt")):
    print("=== 1 passed in 0.01s ===")
    raise SystemExit(0)
if pathlib.Path("interrupted.txt").is_file():
    print(pathlib.Path("interrupted.txt").read_text())
print("=== 1 failed in 0.01s ===")
raise SystemExit(1)
"""


# Writes the committed report where the added flags ask for it, with the workspace package's value filled in.
STAND_IN_NPM = """import os
import pathlib
import sys

for word in sys.argv[1:]:
    if word.startswith(("--outputFile=", "--outputFile.junit=")):
        report = pathlib.Path("report.txt").read_text().replace("<root>", os.getcwd())
        if "<value>" in report:
            value = pathlib.Path("node_modules/@acme/lib/value.txt").read_text().strip()
            report = report.replace("<value>", value)
        pathlib.Path(word.partition("=")[2]).write_text(report)
print(pathlib.Path("summary.txt").read_text())
raise SystemExit(1)
"""
VITEST_REPORT = """<testsuites><testsuite><testcase classname="src/cart.test.js" name="cart &gt; sums the items">
<failure>AssertionError: expected {{ Object (count) }} to deeply equal {{ Object (count) }}

- Expected
+ Received

  {{
-   "count": 5,
+   "count": {received},
  }}

 \u276f src/cart.test.js:1:1</failure>
</testcase></testsuite></testsuites>
"""
VITEST_SUMMARY = " Test Files  1 failed (1)\n      Tests  1 failed | 1 passed (2)\n"
JEST_MESSAGE = """Error: expect(received).toBe(expected)

Expected: 5
Received: {received}
    at Object.toBe (<root>/src/cart.test.js:1:1)
    at new Promise (<anonymous>)"""
JEST_SUMMARY = "Tests:       1 failed, 1 passed, 2 total\n"


def jest_report(received):
    failed_test = {
        "ancestorTitles": ["cart"],
        "title": "sums the items",
        "status": "failed",
        "failureMessages": [JEST_MESSAGE.format(received=received)],
    }
    suite = {"name": "<root>/src/cart.test.js", "status": "failed", "assertionResults": [failed_test]}
    return json.dumps({"numRuntimeErrorTestSuites": 0, "testResults": [suite]})


class CloseRunCase(LivePlanCase):
    def stand_in(self, name, source, folder="bin"):
        programs = self.home / folder
        programs.mkdir()
        program = programs / name
        program.write_text(f"#!{sys.executable}\n{source}")
        program.chmod(0o755)
        self.env["PATH"] = f"{programs}{os.pathsep}{self.env['PATH']}"

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, env=self.env, check=True, capture_output=True, text=True)

    def commit_close_plan(self, command):
        (self.repo / PLAN).write_text(
            "# Task\n\nADR: no\n\n## Phase Status\n\n- [ ] Phase 1: Work\n\n## Phase 1: Work\n\n"
            f"#### Automated Verification:\n\n- [ ] **Test-verified**: it passes — `{command}`\n"
        )
        self.git("add", "-A")
        self.git("commit", "-qm", "close plan")

    def close_run(self):
        self.close_script("triage", "--none")
        return self.close_script("run", "--base", "HEAD")

    def close_script(self, verb, *options):
        return subprocess.run(
            [sys.executable, str(CLOSE_SCRIPT), verb, str(self.repo), "--plan", PLAN, *options],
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

    def test_a_close_failure_is_refused_when_a_script_in_the_checkout_hides_no_editable_install(self):
        # The folder above `./manage.py` holds the checkout, so it must not pass for an environment.
        command = "./manage.py test test_app"
        self.commit_live_repo(command, BROKEN_TEST)
        manage = self.repo / "manage.py"
        manage.write_text(f"#!{sys.executable}\nimport sys, unittest\nunittest.main(None, argv=sys.argv[1:])\n")
        manage.chmod(0o755)
        with (self.repo / ".git/info/exclude").open("a") as exclude:
            exclude.write(".venv/\n")
        self.commit_close_plan(command)
        site_packages = self.repo / ".venv/lib/python3/site-packages"
        site_packages.mkdir(parents=True)
        (site_packages / "__editable__.app.pth").write_text(f"{self.repo.resolve()}\n")

        completed = self.close_run()

        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("imports the checkout's code", completed.stdout)

    def test_a_close_failure_is_refused_when_a_wrapper_assignment_points_at_the_checkout(self):
        command = f"env PYTHONPATH={self.repo.resolve()} python3 -m unittest test_app"
        self.commit_live_repo(command, BROKEN_TEST)
        self.commit_close_plan(command)

        completed = self.close_run()

        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("inside the checkout", completed.stdout)

    def test_a_close_failure_is_refused_when_the_command_stops_at_the_first_failure(self):
        command = "python3 -m unittest -vf test_app"
        self.commit_live_repo(command, BROKEN_TEST)
        self.commit_close_plan(command)

        completed = self.close_run()

        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("stops at the first failure", completed.stdout)

    def test_a_close_failure_is_refused_when_the_command_runs_in_a_container(self):
        # Runs what follows the container name in the current folder, as a container with the checkout mounted does.
        self.stand_in("docker", "import os\nimport sys\n\nos.execvp(sys.argv[3], sys.argv[3:])\n")
        command = "docker exec app python3 -m unittest test_app"
        self.commit_live_repo(command, BROKEN_TEST)
        self.commit_close_plan(command)

        completed = self.close_run()

        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("the command runs in a container", completed.stdout)

    def test_a_close_failure_is_refused_when_the_base_raises_where_the_branch_fails_an_assertion(self):
        command = "python3 -m unittest test_app"
        self.commit_live_repo(command, DATA_TEST)
        self.commit_close_plan(command)
        (self.repo / "data.txt").write_text("another")

        completed = self.close_run()

        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn(f"not comparable: `{command}`", completed.stdout)

    def test_a_close_failure_is_refused_when_the_output_names_no_failed_test(self):
        command = "python3 -m unittest test_app"
        self.commit_live_repo(command, "import sys\n\nsys.exit(1)\n")
        self.commit_close_plan(command)

        completed = self.close_run()

        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("does not name each failed test", completed.stdout)
        self.assertNotIn("failed as on the base", completed.stdout)
        self.assertNotIn("settled by rerun", completed.stdout)

    def test_a_report_file_the_command_writes_on_both_sides_does_not_stop_a_passing_phase(self):
        # As with a repo whose `addopts` names a report file: an added `--junitxml` takes its place.
        self.stand_in(
            "pytest",
            "import os\nimport pathlib\n\n"
            "if '--junitxml=' not in os.environ.get('PYTEST_ADDOPTS', ''):\n"
            "    pathlib.Path('report.xml').write_text('<testsuites/>')\n"
            "print('=== 1 passed in 0.01s ===')\n",
        )
        self.commit_live_repo("pytest test_app.py", SUM_TEST)
        self.change_test_file()

        completed = self.targeted()

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertIn("removed files the base run also creates: report.xml", completed.stdout)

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


class ShimGuardTest(CloseRunCase):
    def test_a_phase_failure_is_refused_when_an_interpreter_behind_a_shim_imports_the_checkout(self):
        self.stand_in("pytest", STAND_IN_PYTEST, folder="shims")
        site_packages = self.home / "versions/3.12.0/lib/python3.12/site-packages"
        site_packages.mkdir(parents=True)
        (site_packages / "__editable__.app.pth").write_text(f"{self.repo.resolve()}\n")
        (self.repo / "report.xml").write_text(SUM_REPORT.format(line=6, received=3))
        self.commit_live_repo("pytest test_app.py", SUM_TEST)
        self.change_test_file()

        completed = self.targeted()

        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("imports the checkout's code", completed.stdout)
        self.assertNotIn("tree", self.last_evidence())


class WholeCheckCreditTest(CloseRunCase):
    def test_review_credit_requires_the_same_failure_not_just_the_same_test_on_base(self):
        # An ignored interpreter and the repo given as `.`: the base worktree has to link to the interpreter.
        command = ".venv/bin/python -m unittest discover"
        (self.repo / ".venv/bin").mkdir(parents=True)
        (self.repo / ".venv/bin/python").symlink_to(sys.executable)
        with (self.repo / ".git/info/exclude").open("a") as exclude:
            exclude.write(".venv/\n")
        (self.repo / "CLAUDE.md").write_text(f"Quality check: `{command}`\n")
        self.commit_live_repo(command, VALUE_TEST)
        base = self.git("rev-parse", "HEAD").stdout.strip()
        (self.repo / "other.py").write_text("unrelated = True\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "unrelated change")
        log = self.repo / ".git/check.log"
        # Without it a same-second edit of the same size runs the cached module.
        env = {**self.env, "REVIEW_GATE_DIR": str(self.home), "PYTHONDONTWRITEBYTECODE": "1"}
        check = [sys.executable, str(SCRIPT), ".", "--log", str(log), "--base", base]
        record = [sys.executable, str(toolkit_paths.REVIEW_DIR / "loop_credit.py"), "record", str(self.repo)]
        record += ["--base", base, "--reason", "no_actionable_findings"]

        checked = subprocess.run(
            check, cwd=self.repo, capture_output=True, text=True, env=env, check=False, timeout=120
        )
        allowed = subprocess.run(record, capture_output=True, text=True, env=env, check=False, timeout=60)

        self.assertIn("pre-existing failure:", checked.stdout)
        self.assertEqual(allowed.returncode, 0, allowed.stdout + allowed.stderr)
        self.assertIsNotNone(full_check_receipt.check_latest_receipt(self.repo)[0])

        (self.repo / "app.py").write_text("VALUE = 2\n")
        stale = subprocess.run(record, capture_output=True, text=True, env=env, check=False, timeout=60)
        self.assertEqual(stale.returncode, 1, stale.stdout + stale.stderr)
        subprocess.run(check, cwd=self.repo, capture_output=True, env=env, check=False, timeout=120)
        refused = subprocess.run(record, capture_output=True, text=True, env=env, check=False, timeout=60)

        self.assertIn("AssertionError: 2 != 0", log.read_text())
        self.assertEqual(refused.returncode, 1, refused.stdout + refused.stderr)

    def test_a_failing_part_of_the_branchs_own_earns_no_credit_beside_a_base_failure(self):
        (self.repo / "package.json").write_text(json.dumps({"scripts": {"lint": "eslint ."}}))
        (self.repo / "pytest.ini").write_text("[pytest]\n")
        (self.repo / "report.xml").write_text(SUM_REPORT.format(line=6, received=3))
        # A passing lint on the base, so that only the branch's lint fails.
        (self.repo / "lint_exit.txt").write_text("0")
        self.stand_in("npm", "import pathlib\nraise SystemExit(int(pathlib.Path('lint_exit.txt').read_text()))\n")
        # `python3 -m pytest` finds this module before an installed pytest.
        stand_ins = self.home / "modules"
        stand_ins.mkdir()
        (stand_ins / "pytest.py").write_text(STAND_IN_PYTEST)
        self.commit_live_repo("python3 -m pytest", SUM_TEST)
        # With a `manage.py` the Python part is Django's, which runs no test here.
        (self.repo / "manage.py").unlink()
        self.git("add", "-A")
        self.git("commit", "--amend", "-qm", "base")
        base = self.git("rev-parse", "HEAD").stdout.strip()
        (self.repo / "lint_exit.txt").write_text("1")
        self.git("add", "-A")
        self.git("commit", "-qm", "break lint")
        env = {**self.env, "REVIEW_GATE_DIR": str(self.home), "PYTHONPATH": str(stand_ins)}
        check = [sys.executable, str(SCRIPT), ".", "--log", str(self.repo / ".git/check.log"), "--base", base]
        record = [sys.executable, str(toolkit_paths.REVIEW_DIR / "loop_credit.py"), "record", str(self.repo)]
        record += ["--base", base, "--reason", "no_actionable_findings"]

        checked = subprocess.run(
            check, cwd=self.repo, capture_output=True, text=True, env=env, check=False, timeout=120
        )
        refused = subprocess.run(record, capture_output=True, text=True, env=env, check=False, timeout=60)

        log = (self.repo / ".git/check.log").read_text()
        self.assertIn("PART package exit 1", log, checked.stdout)
        self.assertIn("PART python exit 1", log, checked.stdout)
        self.assertIn("part `package`: ", checked.stdout)
        self.assertNotIn("pre-existing failure:", checked.stdout)
        self.assertEqual(refused.returncode, 1, refused.stdout + refused.stderr)


class PytestPhaseCheckTest(CloseRunCase):
    def test_a_phase_passes_on_a_failure_that_is_on_the_base_and_names_it(self):
        self.stand_in("pytest", STAND_IN_PYTEST)
        (self.repo / "report.xml").write_text(SUM_REPORT.format(line=6, received=3))
        self.commit_live_repo("pytest test_app.py", SUM_TEST)
        self.change_test_file()

        completed = self.targeted()

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertIn("test_app::test_sums_the_items", completed.stdout)
        self.assertIn("tree", self.last_evidence())


class PytestReportCloseTest(CloseRunCase):
    """A stand-in `pytest` on PATH writes the report each side committed."""

    def setUp(self):
        super().setUp()
        self.stand_in("pytest", STAND_IN_PYTEST)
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
        self.assertIn("not comparable: `pytest test_app.py`", completed.stdout)

    def test_a_failure_the_base_passes_with_the_ignored_files_is_not_excused(self):
        with (self.repo / ".git/info/exclude").open("a") as exclude:
            exclude.write("data/\n")
        (self.repo / "data").mkdir()
        (self.repo / "data/a.txt").write_text("picture")
        (self.repo / "wanted.txt").write_text("picture")
        self.commit_close_plan("pytest test_app.py")
        (self.repo / "wanted.txt").write_text("other")

        completed = self.close_run()

        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("not comparable: `pytest test_app.py`", completed.stdout)
        self.assertIn("the base fails otherwise when it has the checkout's ignored files", completed.stdout)

    def test_a_failure_with_an_ignored_file_is_not_excused_by_the_failure_without_it(self):
        with (self.repo / ".git/info/exclude").open("a") as exclude:
            exclude.write("fixture.txt\n")
        (self.repo / "fixture.txt").write_text("picture")

        completed = self.close_run()

        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("not comparable: `pytest test_app.py`", completed.stdout)

    def test_a_failure_is_not_excused_when_the_copy_lacks_a_file_beside_the_checkout(self):
        (self.repo.parent / "node_modules").mkdir()
        (self.repo.parent / "node_modules/sibling.txt").write_text("picture")
        (self.repo / "needs_sibling.txt").write_text("")

        completed = self.close_run()

        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("not comparable: `pytest test_app.py`", completed.stdout)

    def test_a_second_failing_test_fails_the_close_and_is_named(self):
        report = SUM_REPORT.format(line=6, received=3)
        failure = "<failure>test_app.py:6: in test_new</failure>"
        second = f'<testcase classname="test_app" name="test_new">{failure}</testcase>'
        (self.repo / "report.xml").write_text(report.replace("</testsuite>", f"{second}</testsuite>"))

        completed = self.close_run()

        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("failed: `pytest test_app.py`", completed.stdout)
        self.assertIn("fails only here: test_app::test_new", completed.stdout)

    def test_a_run_that_stopped_early_on_both_sides_stays_red_and_says_why(self):
        (self.repo / "interrupted.txt").write_text("!!!!! Interrupted: 1 error during collection !!!!!\n")
        self.commit_close_plan("pytest test_app.py")

        completed = self.close_run()

        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("not comparable: `pytest test_app.py`", completed.stdout)
        self.assertIn("pytest stopped before running every test", completed.stdout)

    def test_an_old_failure_passes_when_the_command_also_names_a_new_test_file(self):
        command = "pytest test_app.py test_added.py"
        self.commit_close_plan(command)
        (self.repo / "test_added.py").write_text("def test_added():\n    pass\n")

        completed = self.close_run()

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertIn("test_app::test_sums_the_items", completed.stdout)


class JsReportCloseTest(CloseRunCase):
    """A stand-in `npm` on PATH writes the report each side committed."""

    def setUp(self):
        super().setUp()
        self.stand_in("npm", STAND_IN_NPM)

    def commit_js_repo(self, script, report, summary):
        (self.repo / "src").mkdir()
        (self.repo / "src/cart.test.js").write_text('test("sums the items", () => {});\n')
        (self.repo / "package.json").write_text(json.dumps({"scripts": {"test": script}}))
        (self.repo / "report.txt").write_text(report)
        (self.repo / "summary.txt").write_text(summary)
        self.commit_live_repo("npm test", SUM_TEST)
        with (self.repo / ".gitignore").open("a") as ignore:
            ignore.write("node_modules/\n")
        self.commit_close_plan("npm test")

    def assert_passes_and_names_the_test(self):
        completed = self.close_run()

        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertIn("failed as on the base", completed.stdout)
        self.assertIn("sums the items", completed.stdout)

    def assert_stays_red_as_different(self):
        completed = self.close_run()

        self.assertEqual(completed.returncode, 1, completed.stdout + completed.stderr)
        self.assertIn("fails differently on the base: src/cart.test.js::cart", completed.stdout)
        self.assertIn("not comparable: `npm test`", completed.stdout)

    def test_the_same_vitest_failure_passes_and_is_named(self):
        self.commit_js_repo("vitest run", VITEST_REPORT.format(received=2), VITEST_SUMMARY)

        self.assert_passes_and_names_the_test()

    def test_another_vitest_received_value_in_the_diff_stays_red(self):
        self.commit_js_repo("vitest run", VITEST_REPORT.format(received=2), VITEST_SUMMARY)
        (self.repo / "report.txt").write_text(VITEST_REPORT.format(received=3))

        self.assert_stays_red_as_different()

    def test_the_same_jest_failure_passes_and_is_named(self):
        self.commit_js_repo("jest", jest_report(2), JEST_SUMMARY)

        self.assert_passes_and_names_the_test()

    def test_another_jest_received_value_stays_red(self):
        self.commit_js_repo("jest", jest_report(2), JEST_SUMMARY)
        (self.repo / "report.txt").write_text(jest_report(3))

        self.assert_stays_red_as_different()

    def test_the_whole_check_excuses_a_package_script_failure_and_earns_credit(self):
        (self.repo / "CLAUDE.md").write_text("Quality check: `npm test`\n")
        self.commit_js_repo("vitest run", VITEST_REPORT.format(received=2), VITEST_SUMMARY)
        base = self.git("rev-parse", "HEAD").stdout.strip()
        (self.repo / "other.py").write_text("unrelated = True\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "unrelated change")
        env = {**self.env, "REVIEW_GATE_DIR": str(self.home)}
        check = [sys.executable, str(SCRIPT), ".", "--log", str(self.repo / ".git/check.log"), "--base", base]
        record = [sys.executable, str(toolkit_paths.REVIEW_DIR / "loop_credit.py"), "record", str(self.repo)]
        record += ["--base", base, "--reason", "no_actionable_findings"]

        checked = subprocess.run(
            check, cwd=self.repo, capture_output=True, text=True, env=env, check=False, timeout=120
        )
        allowed = subprocess.run(record, capture_output=True, text=True, env=env, check=False, timeout=60)

        self.assertIn(f"pre-existing failure: {base}\n  src/cart.test.js::cart", checked.stdout)
        self.assertEqual(allowed.returncode, 0, allowed.stdout + allowed.stderr)

    def test_a_failure_from_a_changed_workspace_package_stays_red(self):
        package = self.repo / "packages/lib"
        package.mkdir(parents=True)
        (package / "value.txt").write_text("2\n")
        self.commit_js_repo("vitest run", VITEST_REPORT.format(received="<value>"), VITEST_SUMMARY)
        scope = self.repo / "node_modules/@acme"
        scope.mkdir(parents=True)
        (scope / "lib").symlink_to("../../packages/lib")
        (package / "value.txt").write_text("3\n")

        self.assert_stays_red_as_different()


if __name__ == "__main__":
    unittest.main()
