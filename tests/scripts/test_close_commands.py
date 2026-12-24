"""CLI checks for review/close_commands.py and the credit and done guards that read its records."""

import json
import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import time
import unittest

import suites_setting_file
import toolkit_paths
from isolated_state import GIT_ENV

SCRIPT = pathlib.Path(os.environ.get("CLOSE_COMMANDS_SCRIPT") or toolkit_paths.REVIEW_DIR / "close_commands.py")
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

    def close(self, verb, *options):
        return self.run_script(SCRIPT, verb, str(self.repo), "--plan", PLAN, *options)

    def close_run(self, *options):
        return self.close("run", "--base", "main", *options)

    def verdict(self, item, line, *options):
        return self.close("verdict", "--item", str(item), "--line", line, *(options or ("--pass",)))

    def assert_exit(self, done, code):
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        self.assertNotIn("Traceback", done.stderr)

    def start_branch(self):
        self.git("checkout", "-q", "-b", "feature/task")

    def credit(self):
        tree = self.git("rev-parse", "HEAD^{tree}")
        return self.run_script(
            toolkit_paths.REVIEW_DIR / "loop_credit.py",
            *("record", str(self.repo), "--base", "main", "--reason", "no_actionable_findings"),
            *("--scope", "branch-exit", "--reviewers", "code-reviewer", "--reviewed-tree", tree, "--plan", PLAN),
        )

    def cleanup(self, *options):
        tree = self.git("rev-parse", "HEAD^{tree}")
        return self.run_script(
            toolkit_paths.LIB_DIR / "close_state.py",
            *("prepare-cleanup", str(self.repo), "--task-dir", "docs/plans/task", "--reviewed-tree", tree),
            *options,
        )

    def full_check(self):
        log = str(self.tmp / "full.log")
        full = self.run_script(toolkit_paths.REVIEW_DIR / "full_check.py", str(self.repo), "--log", log)
        self.assert_exit(full, 0)

    def change_harness_variables(self):
        self.env.pop("CLAUDE_CONFIG_DIR", None)
        guard = self.tmp / "home/.claude/rm-guard" / ("0" * 32)
        guard.mkdir(parents=True)
        self.env.update(COLUMNS="91", LINES="17", PATH=f"{guard}{os.pathsep}{self.env['PATH']}")

    def test_credit_and_cleanup_wait_for_every_plan_command(self):
        command = "python3 -m unittest test_app"
        self.commit(
            {
                "test_app.py": PASSING,
                "test_other.py": PASSING,
                "built.py": "print('built')\n",
                "CLAUDE.md": "Quality check: `python3 -m unittest discover`\n",
            }
        )
        self.start_branch()
        # A command that runs no test is owed too; a CI-verified item and a closing phase's item are not.
        plan = self.plan(command).replace("- [ ] Phase 1: Work\n", "- [ ] Phase 1: Work\n- [ ] Phase 2: Close pass\n")
        plan += (
            "- [ ] **Built**: it builds — `python3 built.py`\n"
            "- [ ] **CI-verified**: the pipeline passes — `python3 -m unittest test_ci`\n"
            "\n## Phase 2: Close pass\n\n- [ ] it closes — `python3 -m unittest test_closing`\n"
        )
        self.commit({PLAN: plan, "app.py": "x = 1\n"})
        self.full_check()

        def assert_refused(owed):
            for refused in (self.credit(), self.cleanup()):
                self.assertEqual(refused.returncode, 1, refused.stdout)
                self.assertIn(owed, refused.stdout)

        assert_refused(command)
        self.assert_exit(self.close_run(), 0)
        # A finished record is not enough: the item still has no verdict.
        assert_refused(command)
        self.assert_exit(self.verdict(1, "OK"), 0)
        assert_refused("python3 built.py")
        self.assert_exit(self.verdict(2, "built"), 0)
        for allowed in (self.credit(), self.cleanup()):
            self.assert_exit(allowed, 0)
        ticked = plan.replace("- [ ] Phase 1: Work\n", "- [x] Phase 1: Work\n")
        (self.repo / PLAN).write_text(ticked)
        self.assert_exit(self.close("show"), 0)

        unread = ticked.replace("- [ ] **Built**", "- [ ] **Checked**: the pages load\n- [ ] **Built**")
        (self.repo / PLAN).write_text(unread)
        refused = self.close("show")
        self.assert_exit(refused, 1)
        self.assertIn("its command cannot be read (it has no backticked command", refused.stdout)

    def test_the_close_asks_for_a_regression_command_of_the_close_pass_section(self):
        regression = "python3 -m unittest test_regression"
        plan = (
            "# Task\n\nADR: no\n\n## Phase Status\n\n- [x] Phase 1: Work\n- [ ] Phase 2: Close pass\n\n"
            "## Phase 1: Work\n\n#### Automated Verification:\n\n- [x] N/A - no own test\n\n"
            "## Phase 2: Close pass\n\n- [ ] every finding is fixed\n\n#### Automated Verification:\n\n"
            f"- **Test-verified**: regressions pass — `{regression}`\n\n"
            "#### Manual Verification:\n\n- [ ] run `python3 -m http.server` and look at the page\n"
        )
        self.commit({"test_regression.py": PASSING})
        self.start_branch()
        self.commit({PLAN: plan})

        shown = self.close("show")

        self.assert_exit(shown, 1)
        self.assertIn(regression, shown.stdout)
        self.assert_exit(self.close_run(), 0)
        self.assert_exit(self.verdict(3, "OK"), 0)
        self.assert_exit(self.close("show"), 0)

    def test_a_close_pass_item_with_no_readable_command_is_owed_until_it_is_settled_by_hand(self):
        plan = (
            "# Task\n\nADR: no\n\n## Phase Status\n\n- [ ] Phase 1: Close pass\n\n"
            "## Phase 1: Close pass\n\n#### Automated Verification:\n\n"
            "- [ ] **Test-verified**: regressions pass — `.venv/bin/missing-runner test order`\n"
            "- [ ] every finding is fixed, or ruled by `/close-branch`\n"
        )
        self.commit({"test_app.py": PASSING, "CLAUDE.md": "Quality check: `python3 -m unittest`\n"})
        self.start_branch()
        self.commit({PLAN: plan})
        self.full_check()

        for refused in (self.close("show"), self.credit()):
            self.assert_exit(refused, 1)
            self.assertIn("missing-runner", refused.stdout)
        ran = "python3 -m unittest test_app"
        self.assert_exit(self.close_run("--command", ran), 0)
        self.assert_exit(self.verdict(1, "OK", "--pass", "--run-of", ran), 0)
        self.assert_exit(self.credit(), 1)
        self.assert_exit(self.close("verdict", "--item", "2", "--no-command", "--reason", "reviewers judged it"), 0)
        for allowed in (self.close("show"), self.credit()):
            self.assert_exit(allowed, 0)

    def test_cleanup_waits_for_a_passing_criteria_report_on_the_code(self):
        self.commit({"app.py": "x = 1\n"})
        self.start_branch()
        ticket = "# Ticket\n\n## Acceptance Criteria\n\n- It adds two numbers\n"
        self.commit({PLAN: "# Task\n\nADR: no\n", "docs/plans/task/00-ticket.md": ticket})
        report = self.tmp / "report.json"

        def record(verdict):
            row = {"item": "Ticket #1", "verdict": verdict, "file": "app.py", "line": 1, "evidence": "read app.py"}
            report.write_text(json.dumps({"rows": [row]}))
            sources = ("--base", "main", "--criteria", str(self.repo / "docs/plans/task"), "--report", str(report))
            recorded = self.run_script(
                toolkit_paths.LIB_DIR / "verifier_rows.py", "record", "--repo", str(self.repo), *sources
            )
            self.assert_exit(recorded, 0)

        unread = self.cleanup()
        self.assert_exit(unread, 1)
        self.assertIn("00-ticket.md", unread.stdout)

        record("missing")
        refused = self.cleanup()
        self.assert_exit(refused, 1)
        self.assertIn("Ticket #1", refused.stdout)

        record("done")
        self.commit({"app.py": "x = 2\n"})
        stale = self.cleanup()
        self.assert_exit(stale, 1)
        self.assertIn("older than the code", stale.stdout)

        record("done")
        self.assert_exit(self.cleanup(), 0)

    def test_a_report_on_one_task_does_not_clean_up_another(self):
        self.commit({"app.py": "x = 1\n"})
        self.start_branch()
        files = {}
        for task in ("one", "two"):
            files[f"docs/plans/{task}/spec.md"] = "# Task\n\nADR: no\n"
            files[f"docs/plans/{task}/00-ticket.md"] = "# Ticket\n\n## Acceptance Criteria\n\n- It adds\n"
        self.commit(files)
        report = self.tmp / "report.json"
        row = {"item": "Ticket #1", "verdict": "done", "file": "app.py", "line": 1, "evidence": "read app.py"}
        report.write_text(json.dumps({"rows": [row]}))
        sources = ("--base", "main", "--criteria", str(self.repo / "docs/plans/one"), "--report", str(report))
        recorded = self.run_script(
            toolkit_paths.LIB_DIR / "verifier_rows.py", "record", "--repo", str(self.repo), *sources
        )
        self.assert_exit(recorded, 0)

        def cleanup(task):
            tree = self.git("rev-parse", "HEAD^{tree}")
            return self.run_script(
                toolkit_paths.LIB_DIR / "close_state.py",
                *("prepare-cleanup", str(self.repo), "--task-dir", f"docs/plans/{task}", "--reviewed-tree", tree),
            )

        refused = cleanup("two")
        self.assert_exit(refused, 1)
        self.assertIn("docs/plans/one/00-ticket.md", refused.stdout)
        self.assert_exit(cleanup("one"), 0)

    def test_a_full_check_receipt_survives_a_terminal_size_or_rm_guard_change_but_no_other(self):
        starts = self.tmp / "starts"
        check = f"open({str(starts)!r}, 'a').write('x'); self.assertEqual(os.environ['MODE'], 'pass')\n"
        body = PASSING.replace("pass\n", check)
        declared = "Quality check: `python3 -m unittest discover`\n"
        self.commit({"test_app.py": f"import os\n{body}", "CLAUDE.md": declared})
        self.start_branch()
        self.commit({PLAN: self.plan("python3 -m unittest discover")})
        self.env["MODE"] = "pass"
        self.env.pop("CLAUDE_CONFIG_DIR", None)
        self.full_check()

        self.change_harness_variables()
        self.assert_exit(self.close_run(), 0)
        self.assertIn("run note: taken from the full-check receipt", self.close("show").stdout)
        self.assertEqual(starts.read_text(), "x")

        self.env["MODE"] = "fail"
        self.assert_exit(self.close_run(), 1)

    def test_a_verdict_stops_counting_when_the_command_starts_again_or_the_code_changes(self):
        self.commit({"test_app.py": PASSING})
        self.start_branch()
        self.commit({PLAN: self.plan("python3 -m unittest test_app")})
        self.assert_exit(self.close_run(), 0)
        self.assert_exit(self.verdict(1, "12 passed"), 1)
        self.assert_exit(self.verdict(1, "OK"), 0)
        self.assert_exit(self.close("show"), 0)

        self.assert_exit(self.close_run("--again"), 0)
        restarted = self.close("show")
        self.assert_exit(restarted, 1)
        self.assertIn("no verdict on the newest finished run", restarted.stdout)

        self.assert_exit(self.verdict(1, "OK"), 0)
        (self.repo / "app.py").write_text("x = 1\n")
        changed = self.close("show")
        self.assert_exit(changed, 1)
        self.assertIn("no finished record on this code", changed.stdout)

    def test_a_failed_run_passes_with_a_reason_and_its_fail_verdict_needs_acceptance(self):
        self.commit({"test_app.py": PASSING.replace("pass\n", "self.fail('broken')\n")})
        self.start_branch()
        self.commit({PLAN: self.plan("python3 -m unittest test_app")})
        self.assert_exit(self.close_run(), 1)

        self.assert_exit(self.verdict(1, "FAILED (failures=1)"), 1)
        # A search that must find nothing exits nonzero and passes with a reason.
        self.assert_exit(self.verdict(1, "FAILED (failures=1)", "--pass", "--reason", "expected"), 0)
        listed = self.close("show").stdout
        self.assertIn("PASS ON A NONZERO EXIT: exit 1: `python3 -m unittest test_app`", listed)
        self.assertIn("cited line: FAILED (failures=1), reason: expected", listed)
        self.assert_exit(self.verdict(1, "FAILED (failures=1)", "--fail", "--reason", "broken before"), 1)
        refused = self.close("show")
        self.assert_exit(refused, 1)
        self.assertIn("with --base-line or --accepted-by", refused.stdout)

        accepted = ("--fail", "--reason", "broken before", "--accepted-by", "the user")
        self.assert_exit(self.verdict(1, "FAILED (failures=1)", *accepted), 0)
        explained = self.close("show")
        self.assert_exit(explained, 0)
        self.assertIn("EXCEPTION: broken before", explained.stdout)
        self.assertNotIn("PASS ON A NONZERO EXIT", explained.stdout)

    def test_a_failure_the_base_shows_too_is_an_exception_not_a_pass(self):
        declared = "Quality check: `python3 -m unittest discover -s checks`\n"
        self.commit({"test_app.py": PASSING, "checks/test_ok.py": PASSING, "CLAUDE.md": declared})
        passing_base = self.git("rev-parse", "HEAD")
        self.commit({"test_app.py": PASSING.replace("pass\n", "self.fail('broken')\n")})
        self.start_branch()
        self.commit({PLAN: self.plan("python3 -m unittest test_app")})
        self.assert_exit(self.close_run(), 1)
        self.assert_exit(self.close("run", "--base", passing_base, "--on-base"), 0)
        self.assert_exit(self.close_run("--on-base"), 1)
        # The branch and base records below are read with another terminal size and the rm guard on PATH.
        self.change_harness_variables()

        cited = ("--fail", "--reason", "broken before", "--base-line", "FAILED (failures=1)", "--base")
        unmatched = self.verdict(1, "FAILED (failures=1)", *cited, passing_base)
        self.assertIn("not a whole line of the base log", unmatched.stdout)
        failure = (*cited, "main")
        self.assert_exit(self.verdict(1, "FAILED (failures=1)", *failure), 0)
        shown = self.close("show", "--base", "main")
        self.assert_exit(shown, 0)
        self.assertIn("EXCEPTION: broken before", shown.stdout)
        other = self.close("show", "--base", passing_base)
        self.assert_exit(other, 1)
        self.assertIn("not the newest finished run of this base commit", other.stdout)
        self.full_check()
        self.assert_exit(self.credit(), 0)
        self.assert_exit(self.cleanup("--base", "main"), 0)

        inside = f"cat {self.repo}/test_app.py"
        refused = self.close("run", "--base", passing_base, "--on-base", "--command", inside)
        self.assert_exit(refused, 3)
        self.assertIn("not run on the base", refused.stdout)
        records = (self.repo / ".git/full-check/close-records.jsonl").read_text()
        self.assertNotIn(inside, records)

    def test_an_item_cites_a_wider_commands_run_until_its_own_command_starts(self):
        self.commit({"test_app.py": PASSING})
        self.start_branch()
        command = "python3 -m unittest test_app"
        wider = "python3 -m unittest discover"
        self.commit({PLAN: self.plan(command)})
        self.assert_exit(self.close_run("--command", wider), 0)
        self.assert_exit(self.verdict(1, "OK", "--pass", "--run-of", wider), 0)
        self.assert_exit(self.close("show"), 0)

        self.assert_exit(self.verdict(1, "OK", "--fail", "--reason", "withdrawn"), 1)
        withdrawn = self.close("show")
        self.assert_exit(withdrawn, 1)
        self.assertIn("does not count: no finished record", withdrawn.stdout)

        silent = "test -f test_app.py"
        self.assert_exit(self.close_run("--command", silent), 0)
        self.assert_exit(self.verdict(1, "close run: no output, exit 0", "--pass", "--run-of", silent), 0)

        self.assert_exit(self.close_run("--command", command), 0)
        shown = self.close("show")
        self.assert_exit(shown, 1)
        self.assertIn("only its own run can be cited", shown.stdout)

    def test_a_command_the_suites_setting_keeps_off_takes_no_pass_of_its_own_but_may_cite_a_run(self):
        command = "python3 -m unittest test_app"
        wider = "python3 -m unittest discover"
        self.commit({"test_app.py": PASSING, ".github/workflows/script-tests.yml": "name: tests\n"})
        self.start_branch()
        self.commit({PLAN: self.plan(command)})
        self.env.pop("SUITES_ON_GITHUB_OFF", None)
        source = suites_setting_file.setting_source(self, "on\n")
        launcher = self.tmp / "close_with_setting.py"
        launcher.write_text(
            f"import sys\nsys.path.insert(0, {str(SCRIPT.parent)!r})\nimport close_commands\n"
            "import suites_on_github\n"
            f"suites_on_github.DEFAULT_SOURCE = suites_on_github.Source(*{tuple(source)!r})\n"
            "raise SystemExit(close_commands.main(sys.argv[1:]))\n"
        )
        # `--worker` runs in this process; the detached worker would not see the replaced setting file.
        run = ("run", str(self.repo), "--plan", PLAN, "--base", "main", "--worker")

        kept = self.run_script(launcher, *run)
        self.assert_exit(kept, 1)
        self.assertIn("not run", kept.stdout)
        refused = self.verdict(1, "close run: not run on this machine: the suites-on-GitHub setting keeps it off")
        self.assert_exit(refused, 1)
        self.assertIn("needs a run that ended with an exit code", refused.stdout)

        pathlib.Path(source.path).write_text("off\n")
        self.assert_exit(self.run_script(launcher, *run, "--command", wider), 0)
        self.assert_exit(self.verdict(1, "OK", "--pass", "--run-of", wider), 0)
        self.assert_exit(self.close("show"), 0)

    def test_a_timeout_needs_a_person_even_when_the_base_times_out_too(self):
        body = PASSING.replace("pass\n", "print('started', flush=True)\n        __import__('time').sleep(60)\n")
        self.commit({"test_app.py": body})
        self.start_branch()
        self.commit({PLAN: self.plan("python3 -m unittest test_app")})
        self.assert_exit(self.close_run("--timeout", "3"), 1)
        self.assert_exit(self.close_run("--timeout", "3", "--on-base"), 1)

        failure = ("--fail", "--reason", "hangs", "--base", "main")
        self.assert_exit(self.verdict(1, "started", *failure, "--base-line", "started"), 1)
        self.assert_exit(self.verdict(1, "started", *failure, "--accepted-by", "the user"), 0)

    def test_a_killed_command_is_recorded_and_needs_a_person(self):
        body = "print('started', flush=True)\n"
        self.commit({"killed.py": body})
        self.start_branch()
        self.commit({"killed.py": f"{body}import os\nos.kill(os.getpid(), 9)\n", PLAN: self.plan("python3 killed.py")})
        self.assert_exit(self.close_run(), 1)
        self.assert_exit(self.close_run("--on-base"), 0)
        self.assertNotIn("running", self.close_run().stdout)
        self.assertIn("run note: a stop signal killed the command", self.close("show").stdout)

        self.assert_exit(self.verdict(1, "started", "--pass", "--reason", "expected"), 1)
        failure = ("--fail", "--reason", "killed", "--base", "main")
        self.assert_exit(self.verdict(1, "started", *failure, "--base-line", "started"), 1)
        self.assert_exit(self.verdict(1, "started", *failure, "--accepted-by", "the user"), 0)

    def test_a_command_two_items_list_runs_once_and_each_takes_its_own_verdict(self):
        self.commit({"test_app.py": PASSING})
        self.start_branch()
        command = "python3 -m unittest test_app"
        self.commit({PLAN: self.plan(command) + f"- [ ] **Verified**: it loads — `{command}`\n"})

        ran = self.close_run()

        self.assert_exit(ran, 0)
        self.assertEqual(ran.stdout.count(f"running `{command}`"), 1, ran.stdout)
        self.assert_exit(self.verdict(1, "OK"), 0)
        shown = self.close("show")
        self.assert_exit(shown, 1)
        self.assertIn("item 2: no verdict", shown.stdout)

        repeated = self.close_run("--command", command)
        self.assert_exit(repeated, 0)
        self.assertNotIn(f"running `{command}`", repeated.stdout)

        named = f"{command} -k test_ok -k COLUMNS"
        self.env["COLUMNS"] = "80"
        self.assert_exit(self.close_run("--command", named), 0)
        self.env["COLUMNS"] = "91"
        resized = self.close_run("--command", named)
        self.assert_exit(resized, 0)
        self.assertIn(f"running `{named}`", resized.stdout)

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

    def test_a_stopped_command_gets_its_deleted_file_back(self):
        waiting = self.tmp / "waiting"
        hold = self.tmp / "hold"
        body = (
            "import os\nimport time\nimport unittest\n\n\nclass T(unittest.TestCase):\n    def test_waits(self):\n"
            f"        if not os.path.exists({str(hold)!r}):\n            return\n"
            f"        os.remove('gone.txt')\n        open({str(waiting)!r}, 'w').close()\n        time.sleep(90)\n"
        )
        self.commit({"test_one.py": PASSING, "test_two.py": body, "gone.txt": "tracked"})
        self.start_branch()
        plan = self.plan("python3 -m unittest test_one")
        self.commit({PLAN: plan + "- [ ] **Waits**: it passes — `python3 -m unittest test_two`\n"})

        self.assert_exit(self.close_run(), 0)
        self.assert_exit(self.verdict(2, "OK"), 0)
        hold.touch()

        argv = [sys.executable, str(SCRIPT), "run", str(self.repo), "--plan", PLAN, "--base", "main", "--again"]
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

        shown = self.close("show")
        first, second = shown.stdout.split("item 2:", 1)
        self.assertIn("run: exit 0", first)
        self.assertIn("no finished record", second)
        self.assertIn("does not count: no finished record", second)


if __name__ == "__main__":
    unittest.main()
