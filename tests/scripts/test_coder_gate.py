"""Coder gate CLI and set/finish lifecycle."""

import json
import subprocess
import sys
import unittest

from coder_gate_test_support import GATE_SCRIPT, CoderGateRepoCase

sys.path.insert(0, str(GATE_SCRIPT.parent.parent / "lib"))
import script_utils

CHECK_CHAIN = "python3 -m pytest && python3 -m pytest tests"


class CoderGateEnvironmentTests(CoderGateRepoCase):
    def test_the_hook_lets_a_coder_through_silently_when_no_gate_is_set(self):
        done = self.gate_hook()

        self.assertEqual(0, done.returncode)
        self.assertEqual("", done.stdout)
        self.assertEqual("", done.stderr)

    def test_a_derived_gate_denies_when_the_phase_base_is_no_commit(self):
        folder = self.repo / ".git/code-phase"
        folder.mkdir()
        binding = {"plan": "spec.md", "phase": "1", "base": "0" * 40}
        (folder / "phase.json").write_text(json.dumps(binding))
        self.gate_set("--phase").check_returncode()

        done = self.gate_hook()

        self.assertEqual(0, done.returncode, done.stderr)
        self.assertEqual("deny", json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"])

    def test_set_stores_each_variable_with_its_value_unquoted(self):
        done = self.gate_set(
            "--env",
            "A=1",
            "--env",
            'B="two words"',
            "--env",
            "C='x y'",
            "--env",
            "D=",
            "python3 -m pytest tests/test_one.py",
        )

        self.assertEqual(0, done.returncode, done.stderr)
        self.assertEqual({"A": "1", "B": "two words", "C": "x y", "D": ""}, self.stored_gate()["env"])
        self.assertEqual(["python3 -m pytest tests/test_one.py"], self.stored_gate()["commands"])

    def test_help_after_any_verb_prints_usage_and_sets_no_gate(self):
        for arguments in (
            ("set", "--help"),
            ("set", "-h"),
            ("set", "python3 -m pytest tests/test_one.py", "--help"),
            ("--help",),
            ("summary", "-h"),
        ):
            with self.subTest(arguments=arguments):
                done = self.run_gate(*arguments)

                self.assertEqual(0, done.returncode, done.stderr)
                self.assertIn("usage: coder_gate.py", done.stdout)
                self.assertFalse((self.repo / ".git/coder-gate.json").exists())

    def test_a_stored_command_that_ends_in_a_help_flag_is_not_read_as_help(self):
        done = self.gate_set("python3 -m pytest tests/test_one.py -h")

        self.assertEqual(0, done.returncode, done.stderr)
        self.assertEqual(["python3 -m pytest tests/test_one.py -h"], self.stored_gate()["commands"])
        self.assertNotIn("usage:", done.stdout)

    def test_set_refuses_a_word_that_is_not_a_variable_assignment(self):
        for word in ("not-an-assignment", "A=1 B=2", "=1", "A='unclosed", "A+=1", "A=(1 2)"):
            with self.subTest(word=word):
                done = self.gate_set("--env", word, "python3 -m pytest tests/test_one.py")

                self.assertNotEqual(0, done.returncode)
                self.assertIn("--env needs NAME=value", done.stderr)

    def test_set_refuses_a_trailing_env_flag_with_no_value(self):
        for arguments in (("python3 -m pytest tests/test_one.py", "--env"), ("--env", "A=1", "--env"), ("--env",)):
            with self.subTest(arguments=arguments):
                done = self.gate_set(*arguments)

                self.assertNotEqual(0, done.returncode)
                self.assertIn("--env needs NAME=value", done.stderr)
                self.assertFalse((self.repo / ".git/coder-gate.json").exists())

    def test_the_hook_runs_each_command_with_the_stored_variables(self):
        probe = 'test "$GATE_PROBE" = "two words"'
        self.gate_set("--env", 'GATE_PROBE="two words"', probe, f"cd . && {probe}")

        done = self.gate_hook()

        self.assertEqual(0, done.returncode, done.stderr)
        self.assertEqual("pass", self.stored_gate()["coders"]["a1"]["result"])

    def test_finish_with_no_gate_prints_none_set_and_exits_zero(self):
        done = self.gate_verb("finish")

        self.assertEqual(0, done.returncode, done.stderr)
        self.assertIn("coder gate: none set", done.stdout)

    def test_finish_runs_the_commands_when_no_coder_handed_back_and_keeps_the_gate_on_a_failure(self):
        self.gate_set("echo typecheck-error; exit 3")

        done = self.gate_verb("finish")

        self.assertEqual(1, done.returncode, done.stderr)
        self.assertIn("typecheck-error", done.stdout)
        last_line = done.stdout.strip().splitlines()[-1]
        self.assertIn("SendMessage", last_line)
        self.assertIn("coder_gate.py finish", last_line)
        stored = self.stored_gate()
        self.assertEqual("deny", stored["finish"]["result"])
        self.assertEqual({}, stored["coders"])

    def test_finish_deletes_the_gate_and_exits_zero_on_a_pass(self):
        self.gate_set("true")

        done = self.gate_verb("finish")

        self.assertEqual(0, done.returncode, done.stderr)
        self.assertIn("pass after 1 run(s)", done.stdout)
        self.assertFalse((self.repo / ".git/coder-gate.json").exists())

    def test_finish_acts_as_clear_when_a_coder_handed_back_through_the_hook(self):
        self.gate_set("exit 3")
        self.gate_hook()

        done = self.gate_verb("finish")

        self.assertEqual(0, done.returncode, done.stderr)
        self.assertIn("coder gate: deny after 1 run(s)", done.stdout)
        self.assertFalse((self.repo / ".git/coder-gate.json").exists())

    def test_finish_stops_refusing_after_three_failing_runs_and_deletes_the_gate(self):
        self.gate_set("echo still-broken; exit 3")

        for _attempt in range(3):
            refused = self.gate_verb("finish")
            self.assertEqual(1, refused.returncode, refused.stderr)
        done = self.gate_verb("finish")

        self.assertEqual(0, done.returncode, done.stderr)
        self.assertIn("still-broken", done.stdout)
        self.assertIn("This is no pass: carry each failing command", done.stdout)
        self.assertFalse((self.repo / ".git/coder-gate.json").exists())

    def test_the_hook_denies_a_command_that_needs_a_variable_the_gate_was_not_given(self):
        self.gate_set('test "$GATE_PROBE" = 1')

        done = self.gate_hook()

        self.assertEqual("deny", self.stored_gate()["coders"]["a1"]["result"])
        self.assertIn("deny", done.stdout)

    def logged_gate_rows(self):
        return script_utils.read_jsonl(self.home / ".claude/coder-gate.jsonl")

    def test_a_denial_by_a_failing_command_logs_the_failure(self):
        self.gate_set("exit 3")
        self.env["CLAUDE_TOOLKIT_TELEMETRY"] = "1"

        self.gate_hook()

        row = self.logged_gate_rows()[-1]
        self.assertEqual("deny", row["result"])
        self.assertEqual(1, row["failed"])
        self.assertNotIn("readability_failed", row)

    def test_a_failing_command_that_prints_a_byte_that_is_not_utf_8_denies_with_its_output(self):
        self.gate_set(r"printf 'bad \377 byte\n'; exit 1")

        done = self.gate_hook()

        self.assertEqual(0, done.returncode, done.stderr)
        self.assertEqual("deny", self.stored_gate()["coders"]["a1"]["result"])
        decision = json.loads(done.stdout)
        self.assertIn("bad \ufffd byte", json.dumps(decision, ensure_ascii=False))

    def test_set_judges_a_make_command_from_the_repo_root_the_gate_runs_it_in(self):
        (self.repo / "Makefile").write_text("test:\n\tpytest\n")
        (self.repo / "sub").mkdir()

        for folder in (self.repo, self.repo / "sub"):
            with self.subTest(folder=folder):
                done = self.run_gate("set", "make test", cwd=folder)

                self.assertNotEqual(0, done.returncode)
                self.assertIn("refused", done.stderr)
        self.assertFalse((self.repo / ".git/coder-gate.json").exists())

        accepted = self.gate_set("make test FILE=x")

        self.assertEqual(0, accepted.returncode, accepted.stderr)

    def test_set_accepts_the_local_declared_quality_check_and_still_refuses_other_whole_commands(self):
        (self.home / ".claude").mkdir()
        (self.home / ".claude/CLAUDE.local.md").write_text(f"Quality check ({self.repo.name}): `{CHECK_CHAIN}`\n")

        refused = self.gate_set("python3 -m pytest")
        accepted = self.gate_set(f"  {CHECK_CHAIN}  ")

        self.assertEqual(1, refused.returncode, refused.stderr)
        self.assertEqual(0, accepted.returncode, accepted.stderr)

    def test_set_accepts_the_quality_check_the_repo_claude_md_declares(self):
        (self.repo / "CLAUDE.md").write_text(f"Quality check: `{CHECK_CHAIN}`\n")

        accepted = self.gate_set(CHECK_CHAIN)

        self.assertEqual(0, accepted.returncode, accepted.stderr)
        self.assertEqual([CHECK_CHAIN], self.stored_gate()["commands"])

    def test_set_names_the_target_and_recipe_command_the_bash_hook_names(self):
        (self.repo / "Makefile").write_text("test:\n\t@PYTHONPATH=. pytest\n")
        event = {"agent_type": "coder", "cwd": str(self.repo), "tool_input": {"command": "make test"}}

        refused = self.gate_set("python3 -m pytest tests/a.py", "make test", "ruff check src/a.py")
        hook = self.run_gate("bash-hook", input=json.dumps(event))

        recipe_line = "`make test` runs `PYTHONPATH=. pytest` in target `test`."
        hook_reason = json.loads(hook.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn(recipe_line, hook_reason)
        self.assertIn(f"  make test\n    {recipe_line}\n", refused.stderr)
        self.assertNotIn("tests/a.py", refused.stderr)
        self.assertNotIn("src/a.py", refused.stderr)

    def test_set_refuses_command_text_it_cannot_read(self):
        refused = self.gate_set("python3 -m pytest tests/a.py", "npm test; ls *(.)")

        self.assertEqual(1, refused.returncode, refused.stderr)
        self.assertIn("  npm test; ls *(.)\n", refused.stderr)
        self.assertNotIn("tests/a.py", refused.stderr)

    def test_the_bash_hook_denies_command_text_it_cannot_read(self):
        event = {
            "agent_type": "coder",
            "cwd": str(self.repo),
            "tool_input": {"command": "python3 -m pytest tests/a.py; ls *(.)"},
        }

        hook = self.run_gate("bash-hook", input=json.dumps(event))

        self.assertEqual(0, hook.returncode, hook.stderr)
        output = json.loads(hook.stdout)["hookSpecificOutput"]
        self.assertEqual("deny", output["permissionDecision"])

    def test_set_refuses_a_make_command_from_a_repository_with_no_work_tree(self):
        bare_repo = self.repo.parent / "bare.git"
        subprocess.run(["git", "init", "-q", "--bare", str(bare_repo)], check=True, env=self.env)

        done = self.run_gate("set", "make test", cwd=bare_repo)

        self.assertNotEqual(0, done.returncode)
        self.assertIn("must run inside a git work tree", done.stderr)
        self.assertNotIn("Traceback", done.stderr)


if __name__ == "__main__":
    unittest.main()
