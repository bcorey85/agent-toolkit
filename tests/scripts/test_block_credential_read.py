"""Tests for scripts/block-credential-read.sh, run on hook JSON that names made-up paths."""

import json
import os
import pathlib
import subprocess
import tempfile
import unittest

from toolkit_paths import SCRIPTS_DIR

HOOK = pathlib.Path(os.environ.get("BLOCK_CREDENTIAL_READ") or SCRIPTS_DIR / "block-credential-read.sh")


class BlockCredentialReadTest(unittest.TestCase):
    def test_a_numbered_chrome_profile_store_is_refused_with_no_grep_warning(self):
        with tempfile.TemporaryDirectory() as home:
            pathlib.Path(home, ".claude").mkdir()  # the hook appends its block log there
            env = {**os.environ, "HOME": home}
            env.pop("CLAUDE_SKIP_HOOKS", None)
            for store in ("Login Data", "Cookies", "Web Data"):
                with self.subTest(store=store):
                    file_path = f"{home}/.config/google-chrome/Profile 12/{store}"
                    event = json.dumps({"tool_name": "Read", "tool_input": {"file_path": file_path}})
                    result = subprocess.run(
                        ["bash", str(HOOK)], input=event, env=env, capture_output=True, text=True, timeout=30
                    )
                    self.assertEqual(result.stderr, "")
                    output = json.loads(result.stdout)["hookSpecificOutput"]
                    self.assertEqual(output["permissionDecision"], "deny")
                    self.assertIn("[chrome_creds]", output["permissionDecisionReason"])


if __name__ == "__main__":
    unittest.main()
