import json
import os
import subprocess
import sys
import unittest
import unittest.mock

import toolkit_paths

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
import hook_input


class HookNameTest(unittest.TestCase):
    def test_a_snake_case_script_file_reports_its_kebab_case_hook_name(self):
        script = os.path.join("scripts", "git_discipline_gate.py")

        with unittest.mock.patch.object(sys, "argv", [script]):
            self.assertEqual("git-discipline-gate", hook_input.hook_name())

    def test_a_hook_run_with_no_script_name_reports_hook(self):
        with unittest.mock.patch.object(sys, "argv", [""]):
            self.assertEqual("hook", hook_input.hook_name())


class RefusalReasonTest(unittest.TestCase):
    def setUp(self):
        script = os.path.join("scripts", "rg_path_gate.py")
        patcher = unittest.mock.patch.object(sys, "argv", [script])
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_deny_reason_opens_with_the_gate_tag(self):
        line = json.loads(hook_input.decision_line("deny", "Pass the path."))

        self.assertEqual("[rg-path-gate] Pass the path.", line["hookSpecificOutput"]["permissionDecisionReason"])

    def test_a_reason_that_already_opens_with_a_tag_is_kept(self):
        self.assertEqual("[git_force_push] no", hook_input.tagged_block_reason("[git_force_push] no"))

    def test_a_reason_that_opens_with_a_bracket_but_no_gate_tag_gets_the_tag(self):
        self.assertEqual("[rg-path-gate] [two words] first", hook_input.tagged_block_reason("[two words] first"))
        self.assertEqual("[rg-path-gate] [Note] x", hook_input.tagged_block_reason("[Note] x"))

    def test_an_allow_reason_gets_no_tag(self):
        line = json.loads(hook_input.decision_line("allow", "Added the cap."))

        self.assertEqual("Added the cap.", line["hookSpecificOutput"]["permissionDecisionReason"])


class TempDirTest(unittest.TestCase):
    def test_tmp_and_the_tmpdir_variable_are_temp_roots(self):
        with unittest.mock.patch.dict(os.environ, {"TMPDIR": "/var/tmp"}):
            self.assertTrue(hook_input.is_under_temp_dir("/tmp/a/b.log"))
            self.assertTrue(hook_input.is_under_temp_dir("/var/tmp/b.log"))
            self.assertFalse(hook_input.is_under_temp_dir("/tmpfoo/b.log"))
            self.assertFalse(hook_input.is_under_temp_dir("/home/user/b.log"))

    def test_var_tmp_is_a_temp_root_whatever_tmpdir_names(self):
        with unittest.mock.patch.dict(os.environ, {"TMPDIR": "/tmp"}):
            self.assertTrue(hook_input.is_under_temp_dir("/var/tmp/clippy/run.log"))


class GateRefusalImportTest(unittest.TestCase):
    def test_the_deny_helpers_load_without_script_utils(self):
        script = (
            "import sys; sys.path.insert(0, sys.argv[1]); import gate_refusal; "
            "sys.exit(1 if 'script_utils' in sys.modules else 0)"
        )
        done = subprocess.run([sys.executable, "-c", script, str(toolkit_paths.LIB_DIR)])
        self.assertEqual(0, done.returncode, "gate_refusal pulled in script_utils on import")

    def test_hook_input_reexports_the_same_helpers(self):
        import gate_refusal

        self.assertIs(gate_refusal.tagged_block_reason, hook_input.tagged_block_reason)
        self.assertIs(gate_refusal.GATE_TAG, hook_input.GATE_TAG)


if __name__ == "__main__":
    unittest.main()
