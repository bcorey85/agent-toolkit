import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

import toolkit_paths

CLAUDE_DIR = toolkit_paths.CLAUDE_DIR
SCRIPT = pathlib.Path(os.environ.get("BUILD_REVIEWERS_PATH") or CLAUDE_DIR / "scripts" / "tools" / "build_reviewers.py")


def run_check(claude_dir):
    script = claude_dir / "scripts" / "tools" / "build_reviewers.py"
    return subprocess.run([sys.executable, str(script), "--check"], capture_output=True, text=True)


class CheckTest(unittest.TestCase):
    def test_check_refuses_an_agent_edited_apart_from_its_core(self):
        source = SCRIPT.resolve().parents[2]
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        claude_dir = pathlib.Path(temp.name) / ".claude"
        for part in ("agents", "skills/_shared/reviewer", "scripts/lib"):
            shutil.copytree(source / part, claude_dir / part)
        (claude_dir / "scripts" / "tools").mkdir(parents=True)
        shutil.copy(SCRIPT, claude_dir / "scripts" / "tools" / "build_reviewers.py")
        self.assertEqual(run_check(claude_dir).returncode, 0, "the shipped agents must match their core and packs")
        agent = claude_dir / "agents" / "code-reviewer.md"
        agent.write_text(agent.read_text() + "A line edited into one copy.\n")
        finished = run_check(claude_dir)
        self.assertEqual(finished.returncode, 1)
        self.assertIn("code-reviewer.md", finished.stderr)


if __name__ == "__main__":
    unittest.main()
