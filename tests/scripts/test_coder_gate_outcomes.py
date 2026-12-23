"""Coder gate hand-back outcomes: timeouts, budgets, lock races, setup faults, command errors, and tree restore."""

import contextlib
import io
import json
import os
import subprocess
import sys
import time
import unittest
from unittest import mock

import toolkit_paths
from coder_gate_test_support import CoderGateRepoCase, commands_with, load_gate_module

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
sys.path.insert(0, str(toolkit_paths.CODE_DIR))
import coder_gate_run


class CoderGateOutcomeTests(CoderGateRepoCase):
    def gate_hook_with_timeout(self, timeout_seconds):
        # Runs the hook in this process, so the timeout constant can be set; returns what the hook printed.
        gate = load_gate_module()
        event = {
            "agent_type": "coder",
            "agent_id": "a1",
            "cwd": str(self.repo),
            "tool_input": {"message": "BEHAVIOR: done"},
        }
        printed = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with (
            mock.patch.dict(os.environ, self.env),
            mock.patch.object(coder_gate_run, "COMMAND_TIMEOUT_SECONDS", timeout_seconds),
            mock.patch.object(sys, "stdin", io.StringIO(json.dumps(event))),
            contextlib.redirect_stdout(printed),
        ):
            gate.run_hook()
        printed.flush()
        return printed.buffer.getvalue().decode("utf-8")

    def test_the_hook_allows_a_gate_whose_only_command_timed_out_and_stamps_the_timeout(self):
        command = "echo FAILED test_one; sleep 5"
        self.gate_set(command)

        printed = self.gate_hook_with_timeout(1)

        coder = self.stored_gate()["coders"]["a1"]
        self.assertEqual("timeout", coder["result"])
        self.assertEqual([], commands_with(coder, "failed"))
        self.assertEqual([command], commands_with(coder, "timed-out"))
        output = json.loads(printed)["hookSpecificOutput"]
        self.assertEqual("allow", output["permissionDecision"])
        message = output["updatedInput"]["message"]
        self.assertIn(f"`{command}`", message)
        self.assertIn(f"`{command}`, timed out after 1 s", message)
        self.assertIn("timed out with no test result", message)
        self.assertIn("they are not among the failures", message)
        self.assertIn("FAILED test_one", message)
        cleared = self.gate_verb("clear")
        self.assertIn(f"failed: none, timed out (no test result): {command}", cleared.stdout)

    def test_the_hook_still_denies_a_real_failure_that_ran_beside_a_timeout(self):
        self.gate_set("sleep 5", "exit 3")

        printed = self.gate_hook_with_timeout(1)

        coder = self.stored_gate()["coders"]["a1"]
        self.assertEqual("deny", coder["result"])
        self.assertEqual(["exit 3"], commands_with(coder, "failed"))
        self.assertEqual(["sleep 5"], commands_with(coder, "timed-out"))
        self.assertEqual("deny", json.loads(printed)["hookSpecificOutput"]["permissionDecision"])

    def gate_hook_with_budget(self, budget_seconds, min_command_seconds=1):
        # Runs the hook in this process with a gate budget and a smallest start; returns what it printed.
        gate = load_gate_module()
        gate.GATE_BUDGET_SECONDS = budget_seconds
        event = {
            "agent_type": "coder",
            "agent_id": "a1",
            "cwd": str(self.repo),
            "tool_input": {"message": "BEHAVIOR: done"},
        }
        printed = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with (
            mock.patch.dict(os.environ, self.env),
            mock.patch.object(coder_gate_run, "MIN_COMMAND_SECONDS", min_command_seconds),
            mock.patch.object(sys, "stdin", io.StringIO(json.dumps(event))),
            contextlib.redirect_stdout(printed),
        ):
            gate.run_hook()
        printed.flush()
        return printed.buffer.getvalue().decode("utf-8")

    def test_a_run_over_the_time_budget_names_the_commands_it_did_not_start_and_ends_with_a_verdict(self):
        self.gate_set("sleep 10", "echo second", "echo third")
        started = time.monotonic()

        printed = self.gate_hook_with_budget(2)

        self.assertLess(time.monotonic() - started, 8)
        coder = self.stored_gate()["coders"]["a1"]
        self.assertEqual("timeout", coder["result"])
        self.assertEqual(["sleep 10"], commands_with(coder, "timed-out"))
        self.assertEqual(["echo second", "echo third"], commands_with(coder, "not-started"))
        output = json.loads(printed)["hookSpecificOutput"]
        self.assertEqual("allow", output["permissionDecision"])
        message = output["updatedInput"]["message"]
        self.assertIn("HAND-BACK GATE TIME BUDGET", message)
        self.assertIn("`sleep 10`, timed out after 2 s", message)
        self.assertIn("`echo second`", message)
        self.assertIn("`echo third`", message)
        cleared = self.gate_verb("clear")
        self.assertIn("not started (time budget used up): echo second, echo third", cleared.stdout)

    def test_a_command_the_budget_leaves_no_time_for_is_not_started_and_none_timed_out(self):
        self.gate_set("sleep 2", "echo second")

        printed = self.gate_hook_with_budget(4, min_command_seconds=3)

        coder = self.stored_gate()["coders"]["a1"]
        self.assertEqual("timeout", coder["result"])
        self.assertEqual(["echo second"], commands_with(coder, "not-started"))
        self.assertEqual([], commands_with(coder, "timed-out"))
        self.assertEqual("allow", json.loads(printed)["hookSpecificOutput"]["permissionDecision"])

    def test_the_gate_budget_ends_before_the_hook_timeout_with_margin(self):
        gate = load_gate_module()
        settings = json.loads((toolkit_paths.CLAUDE_DIR / "settings.json").read_text())
        timeouts = [
            handler["timeout"]
            for group in settings["hooks"]["PreToolUse"]
            if group.get("matcher") == "SubagentHandback"
            for handler in group["hooks"]
            if "coder_gate.py hook" in handler.get("command", "")
        ]

        self.assertEqual([gate.HOOK_TIMEOUT_SECONDS], timeouts)
        self.assertGreaterEqual(gate.HOOK_TIMEOUT_SECONDS - gate.GATE_BUDGET_SECONDS, 600)

    def test_a_gate_cleared_during_the_lock_wait_lets_the_hand_back_through(self):
        gate = load_gate_module()
        self.gate_set("echo first")
        event = {
            "agent_type": "coder",
            "agent_id": "a1",
            "cwd": str(self.repo),
            "tool_input": {"message": "BEHAVIOR: done"},
        }
        gate_file = self.repo / ".git/coder-gate.json"

        def clear_while_waiting(lock_file, operation):
            gate_file.unlink(missing_ok=True)

        printed = io.StringIO()
        with (
            mock.patch.dict(os.environ, self.env),
            mock.patch.object(gate.file_lock.fcntl, "flock", side_effect=clear_while_waiting),
            mock.patch.object(sys, "stdin", io.StringIO(json.dumps(event))),
            contextlib.redirect_stdout(printed),
        ):
            gate.run_hook()

        self.assertEqual("", printed.getvalue())
        self.assertFalse(gate_file.exists())

    def test_a_gate_set_again_during_the_lock_wait_lets_the_hand_back_through(self):
        gate = load_gate_module()
        event = {
            "agent_type": "coder",
            "agent_id": "a1",
            "cwd": str(self.repo),
            "tool_input": {"message": "BEHAVIOR: done"},
        }
        gate_file = self.repo / ".git/coder-gate.json"

        self.gate_set("echo first")

        def set_again_while_waiting(lock_file, operation):
            rewritten = json.loads(gate_file.read_text())
            rewritten["setAt"] = time.time() + 5
            gate_file.write_text(json.dumps(rewritten))

        printed = io.StringIO()
        with (
            mock.patch.dict(os.environ, self.env),
            mock.patch.object(gate.file_lock.fcntl, "flock", side_effect=set_again_while_waiting),
            mock.patch.object(sys, "stdin", io.StringIO(json.dumps(event))),
            contextlib.redirect_stdout(printed),
        ):
            gate.run_hook()

        self.assertEqual("", printed.getvalue())
        self.assertEqual({}, self.stored_gate()["coders"])

    def test_a_missing_program_is_a_setup_fault_that_allows_the_hand_back_and_names_the_command(self):
        command = "no-such-runner-for-the-gate pytest tests/test_one.py"
        self.gate_set(command)

        hook = self.gate_hook()

        coder = self.stored_gate()["coders"]["a1"]
        self.assertEqual("setup-fault", coder["result"])
        self.assertEqual(0, coder["denies"])
        self.assertEqual([], commands_with(coder, "failed"))
        self.assertEqual([command], commands_with(coder, "setup-fault"))
        output = json.loads(hook.stdout)["hookSpecificOutput"]
        self.assertEqual("allow", output["permissionDecision"])
        message = output["updatedInput"]["message"]
        self.assertIn("HAND-BACK GATE SETUP FAULT", message)
        self.assertIn(f"`{command}`", message)
        self.assertIn("they are not among the failures", message)

    def test_a_module_missing_from_outside_the_repo_never_spends_a_deny(self):
        self.gate_set("""echo "ModuleNotFoundError: No module named 'sqlalchemy'"; exit 2""")

        for _ in range(4):
            hook = self.gate_hook()
            self.assertEqual("allow", json.loads(hook.stdout)["hookSpecificOutput"]["permissionDecision"])

        coder = self.stored_gate()["coders"]["a1"]
        self.assertEqual("setup-fault", coder["result"])
        self.assertEqual(0, coder["denies"])

    def test_a_missing_repo_module_or_a_missing_module_beside_a_failed_test_still_denies(self):
        (self.repo / "app").mkdir()
        commands = {
            "repo module": """echo "ModuleNotFoundError: No module named 'app.models'"; exit 2""",
            "failed test": """echo "No module named 'yaml'"; echo "1 failed, 2 passed"; exit 1""",
        }
        for case, command in commands.items():
            with self.subTest(case=case):
                (self.repo / ".git/coder-gate.json").unlink(missing_ok=True)
                self.gate_set(command)

                hook = self.gate_hook()

                self.assertEqual("deny", json.loads(hook.stdout)["hookSpecificOutput"]["permissionDecision"])
                self.assertEqual([command], commands_with(self.stored_gate()["coders"]["a1"], "failed"))

    def test_a_denial_lists_the_failing_test_that_the_output_tail_cut_off(self):
        self.gate_set("""echo "FAIL: test_x (app.tests.T)"; seq 1 3000; exit 1""")

        hook = self.gate_hook()

        reason = json.loads(hook.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertTrue(reason.startswith("[coder-gate] "), reason)
        self.assertIn("Failing tests:\nFAIL: test_x (app.tests.T)", reason)

    def test_a_missing_tool_stamp_names_the_tool_and_stays_uncounted(self):
        command = "echo 'bash: no-such-runner-for-the-gate: command not found'; exit 127; pytest tests/test_one.py"
        self.gate_set(command)

        hook = self.gate_hook()

        coder = self.stored_gate()["coders"]["a1"]
        self.assertEqual("setup-fault", coder["result"])
        self.assertEqual(0, coder["denies"])
        message = json.loads(hook.stdout)["hookSpecificOutput"]["updatedInput"]["message"]
        self.assertIn(f"`{command}` (no-such-runner-for-the-gate not found on PATH)", message)

    def test_a_django_settings_error_under_pytest_is_a_setup_fault(self):
        commands = {
            "improperly configured": """echo "django.core.exceptions.ImproperlyConfigured: bad"; echo pytest; exit 1""",
            "settings not configured": """echo "INSTALLED_APPS, settings are not configured."; echo pytest; exit 2""",
            "apps not loaded": """echo "AppRegistryNotReady: Apps aren't loaded yet."; echo pytest; exit 2""",
        }
        for case, command in commands.items():
            with self.subTest(case=case):
                (self.repo / ".git/coder-gate.json").unlink(missing_ok=True)
                self.gate_set(command)

                hook = self.gate_hook()

                coder = self.stored_gate()["coders"]["a1"]
                self.assertEqual("setup-fault", coder["result"])
                self.assertEqual(0, coder["denies"])
                self.assertEqual([command], commands_with(coder, "setup-fault"))
                self.assertEqual("allow", json.loads(hook.stdout)["hookSpecificOutput"]["permissionDecision"])

    def test_a_django_settings_error_denies_when_the_coder_changed_a_settings_module_or_app_config(self):
        command = """echo "django.core.exceptions.ImproperlyConfigured: bad"; echo pytest; exit 1"""
        changed_paths = ("app/settings.py", "app/settings/base.py", "app/apps.py", "app/test_settings.py")
        for changed_path in changed_paths:
            with self.subTest(changed_path=changed_path):
                (self.repo / ".git/coder-gate.json").unlink(missing_ok=True)
                (self.repo / changed_path).parent.mkdir(parents=True, exist_ok=True)
                (self.repo / changed_path).write_text("DEBUG = True\n")
                self.gate_set(command)

                hook = self.gate_hook()

                self.assertEqual("deny", json.loads(hook.stdout)["hookSpecificOutput"]["permissionDecision"])
                self.assertEqual([command], commands_with(self.stored_gate()["coders"]["a1"], "failed"))
                (self.repo / changed_path).unlink()

    def test_a_django_settings_error_stays_a_setup_fault_when_the_coder_changed_other_files(self):
        command = """echo "django.core.exceptions.ImproperlyConfigured: bad"; echo pytest; exit 1"""
        (self.repo / "app").mkdir()
        (self.repo / "app/models.py").write_text("x = 1\n")
        self.gate_set(command)

        self.gate_hook()

        self.assertEqual("setup-fault", self.stored_gate()["coders"]["a1"]["result"])

    def test_a_settings_error_beside_a_failed_test_a_syntax_error_or_under_manage_py_test_still_denies(self):
        commands = {
            "failed test": """echo "ImproperlyConfigured: x"; echo pytest; echo "1 failed, 2 passed"; exit 1""",
            "syntax error": """echo pytest; echo "SyntaxError: bad"; echo "settings are not configured"; exit 2""",
            "manage.py test": """echo "ImproperlyConfigured: bad"; echo manage.py test; exit 1""",
        }
        for case, command in commands.items():
            with self.subTest(case=case):
                (self.repo / ".git/coder-gate.json").unlink(missing_ok=True)
                self.gate_set(command)

                hook = self.gate_hook()

                self.assertEqual("deny", json.loads(hook.stdout)["hookSpecificOutput"]["permissionDecision"])
                self.assertEqual([command], commands_with(self.stored_gate()["coders"]["a1"], "failed"))

    def test_a_manage_py_test_run_that_exits_0_after_running_no_test_is_a_setup_fault_not_a_pass(self):
        (self.repo / "manage.py").write_text('print("Ran 0 tests in 0.000s")\n')
        command = "python3 manage.py test app.tests"
        self.gate_set(command)

        hook = self.gate_hook()

        coder = self.stored_gate()["coders"]["a1"]
        self.assertEqual("setup-fault", coder["result"])
        self.assertEqual([command], commands_with(coder, "setup-fault"))
        self.assertEqual("allow", json.loads(hook.stdout)["hookSpecificOutput"]["permissionDecision"])

    def test_a_command_that_only_names_manage_py_test_and_prints_ran_0_tests_is_a_setup_fault(self):
        (self.repo / "manage.py").write_text('print("Ran 0 tests in 0.000s")\n')
        commands = {
            "echo": """echo manage.py test; echo "Ran 0 tests in 0.000s"; exit 0""",
            "no tests ran": """echo manage.py test; echo "no tests ran in 0.01s"; exit 0""",
            "bash -c wrapper": "bash -c 'python3 manage.py test app.tests'",
        }
        for name, command in commands.items():
            with self.subTest(name):
                self.gate_set(command)

                self.gate_hook()

                coder = self.stored_gate()["coders"]["a1"]
                self.assertEqual("setup-fault", coder["result"])
                self.assertEqual([command], commands_with(coder, "setup-fault"))

    def test_a_manage_py_test_run_that_ran_tests_passes(self):
        command = """echo manage.py test; echo "Ran 10 tests in 0.1s"; exit 0"""
        self.gate_set(command)

        self.gate_hook()

        self.assertEqual("pass", self.stored_gate()["coders"]["a1"]["result"])

    def test_a_real_failure_beside_a_setup_fault_denies_with_only_the_real_failure(self):
        self.gate_set("exit 127", "echo assertion-broke; exit 3")

        hook = self.gate_hook()

        coder = self.stored_gate()["coders"]["a1"]
        self.assertEqual("deny", coder["result"])
        self.assertEqual(["echo assertion-broke; exit 3"], commands_with(coder, "failed"))
        self.assertEqual(["exit 127"], commands_with(coder, "setup-fault"))
        reason = json.loads(hook.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("assertion-broke", reason)
        self.assertNotIn("`exit 127`", reason)

    def test_a_missing_test_path_is_a_command_error_that_never_spends_a_deny(self):
        commands = {
            "pytest": """echo "ERROR: file or directory not found: backend/app/tests/test_x.py"; exit 4""",
            "python script": "python3 missing/manage.py test app.tests",
        }
        for case, command in commands.items():
            with self.subTest(case=case):
                (self.repo / ".git/coder-gate.json").unlink(missing_ok=True)
                self.gate_set(command)

                for _ in range(4):
                    hook = self.gate_hook()
                    self.assertEqual("allow", json.loads(hook.stdout)["hookSpecificOutput"]["permissionDecision"])

                coder = self.stored_gate()["coders"]["a1"]
                self.assertEqual("command-error", coder["result"])
                self.assertEqual(0, coder["denies"])
                self.assertEqual([], commands_with(coder, "failed"))
                self.assertEqual([command], commands_with(coder, "command-error"))
                message = json.loads(hook.stdout)["hookSpecificOutput"]["updatedInput"]["message"]
                self.assertIn("HAND-BACK GATE COMMAND ERROR", message)
                self.assertIn(f"`{command}`: ", message)
                self.assertIn("they are not among the failures and spent no denial", message)

    def test_a_missing_path_line_for_a_path_that_exists_still_denies(self):
        (self.repo / "tests").mkdir()
        (self.repo / "tests/test_x.py").write_text("")
        command = """echo "ERROR: file or directory not found: tests/test_x.py"; exit 4"""
        self.gate_set(command)

        hook = self.gate_hook()

        self.assertEqual("deny", json.loads(hook.stdout)["hookSpecificOutput"]["permissionDecision"])
        self.assertEqual([command], commands_with(self.stored_gate()["coders"]["a1"], "failed"))

    def test_a_real_failure_beside_a_command_error_denies_with_only_the_real_failure(self):
        missing = "python3 missing/manage.py test app.tests"
        self.gate_set(missing, "echo assertion-broke; exit 3")

        hook = self.gate_hook()

        coder = self.stored_gate()["coders"]["a1"]
        self.assertEqual("deny", coder["result"])
        self.assertEqual(["echo assertion-broke; exit 3"], commands_with(coder, "failed"))
        self.assertEqual([missing], commands_with(coder, "command-error"))
        self.assertNotIn(f"`{missing}`", json.loads(hook.stdout)["hookSpecificOutput"]["permissionDecisionReason"])

    def test_a_coder_stored_with_the_old_command_lists_keeps_its_counts_and_gets_the_commands_map(self):
        command = "echo ok"
        self.gate_set(command)
        gate = self.stored_gate()
        gate["coders"]["a1"] = {
            "runs": 2,
            "denies": 1,
            "failed": ["old"],
            "skipped": [],
            "timed_out": [],
            "setup_faults": ["old"],
            "command_errors": [],
            "result": "deny",
        }
        (self.repo / ".git/coder-gate.json").write_text(json.dumps(gate))

        self.gate_hook()

        coder = self.stored_gate()["coders"]["a1"]
        self.assertEqual({"runs": 3, "denies": 1, "result": "pass", "commands": {}}, coder)

    def test_a_gate_stored_before_variables_existed_still_runs(self):
        self.gate_set("true")
        gate = self.stored_gate()
        del gate["env"]
        (self.repo / ".git/coder-gate.json").write_text(json.dumps(gate))

        self.gate_hook()

        self.assertEqual("pass", self.stored_gate()["coders"]["a1"]["result"])

    def test_a_tracked_file_a_gate_command_deletes_is_back_after_the_hand_back(self):
        fixture = self.repo / "tests" / "fixture.json"
        fixture.parent.mkdir()
        fixture.write_text("{}\n")
        subprocess.run(["git", "add", "-A"], cwd=self.repo, check=True, env=self.env)
        subprocess.run(["git", "commit", "-qm", "fixture"], cwd=self.repo, check=True, env=self.env)
        self.gate_set("rm tests/fixture.json")

        done = self.gate_hook()

        self.assertEqual(0, done.returncode, done.stderr)
        self.assertEqual("{}\n", fixture.read_text())
        status = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no"],
            cwd=self.repo,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual("", status.stdout)
        self.assertIn("tests/fixture.json", done.stdout)


if __name__ == "__main__":
    unittest.main()
