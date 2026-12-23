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
    def stand_in(self, name, source):
        programs = self.home / "bin"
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
        self.assertIsNotNone(full_check_receipt.receipt_problem(self.repo))

        (self.repo / "app.py").write_text("VALUE = 2\n")
        subprocess.run(check, cwd=self.repo, capture_output=True, env=env, check=False, timeout=120)
        refused = subprocess.run(record, capture_output=True, text=True, env=env, check=False, timeout=60)

        self.assertIn("AssertionError: 2 != 0", log.read_text())
        self.assertEqual(refused.returncode, 1, refused.stdout + refused.stderr)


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
