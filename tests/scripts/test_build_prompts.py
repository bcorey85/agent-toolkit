import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

import toolkit_paths

CLAUDE_DIR = toolkit_paths.CLAUDE_DIR
SCRIPT = pathlib.Path(os.environ.get("BUILD_PROMPTS_PATH") or CLAUDE_DIR / "scripts" / "tools" / "build_prompts.py")


def run_check(claude_dir):
    script = claude_dir / "scripts" / "tools" / "build_prompts.py"
    return subprocess.run([sys.executable, str(script), "--check"], capture_output=True, text=True)


class CheckTest(unittest.TestCase):
    def setUp(self):
        source = SCRIPT.resolve().parents[2]
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.claude_dir = pathlib.Path(temp.name) / ".claude"
        for part in ("agents", "rules", "skills", "scripts/lib"):
            shutil.copytree(source / part, self.claude_dir / part, ignore=shutil.ignore_patterns("__pycache__"))
        (self.claude_dir / "scripts" / "tools").mkdir(parents=True)
        shutil.copy(SCRIPT, self.claude_dir / "scripts" / "tools" / "build_prompts.py")
        self.assertEqual(run_check(self.claude_dir).returncode, 0, "the shipped agents must match their core and packs")

    def test_check_refuses_an_agent_edited_apart_from_its_core(self):
        agent = self.claude_dir / "agents" / "code-reviewer.md"
        agent.write_text(agent.read_text() + "A line edited into one copy.\n")
        finished = run_check(self.claude_dir)
        self.assertEqual(finished.returncode, 1)
        self.assertIn("code-reviewer.md", finished.stderr)

    def test_check_refuses_a_prompt_out_of_date_with_its_shared_rule(self):
        rule = self.claude_dir / "skills" / "_shared" / "rules" / "copies.md"
        rule.write_text(rule.read_text() + "A line edited into the shared rule.\n")
        finished = run_check(self.claude_dir)
        self.assertEqual(finished.returncode, 1)
        self.assertEqual(
            [name for name in ("agents/coder.md", "agents/smell-reviewer.md") if name not in finished.stderr], []
        )


if __name__ == "__main__":
    unittest.main()
