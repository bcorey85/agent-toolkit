import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

import toolkit_paths
from isolated_state import GIT_ENV

CODE_DIR = pathlib.Path(os.environ.get("CODE_SCRIPT_DIR") or toolkit_paths.CODE_DIR)
PLAN_EDIT = CODE_DIR / "plan_edit.py"
sys.path.insert(0, str(CODE_DIR.parent / "lib"))
sys.path.insert(0, str(CODE_DIR.parent / "review"))

SAMPLE_PLAN = """# Plan

## Phase Status

- [ ] Phase 1: Core setup (risk: low)
- [x] Phase 2: Already done (risk: low)

## Phase 1: Core setup

Do setup.

## References

- docs/ref.md
"""


class PlanEditAndRelayCountsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name) / "repo"
        self.root.mkdir()
        self.home = pathlib.Path(tmp.name) / "home"
        self.home.mkdir()
        self.env = {**os.environ, **GIT_ENV, "HOME": str(self.home), "REVIEW_GATE_DIR": str(self.home / "gate")}

    def _run(self, script, *args, cwd=None):
        return subprocess.run(
            [sys.executable, str(script), *args],
            cwd=cwd or self.root,
            env=self.env,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_plan_edit_adds_deviation_and_refuses_bad_edits(self):
        plan = self.root / "spec.md"
        plan.write_text(SAMPLE_PLAN)

        dev_res = self._run(PLAN_EDIT, "deviation", str(plan), "Phase 1: used helper X (ruling, 2026-12-05)")
        self.assertEqual(dev_res.returncode, 0, dev_res.stderr)
        after_dev = plan.read_text()
        self.assertIn("## Plan Deviations", after_dev)
        self.assertIn("- Phase 1: used helper X (ruling, 2026-12-05)", after_dev)
        self.assertLess(after_dev.index("## Plan Deviations"), after_dev.index("## References"))

        bad_multiline = self._run(PLAN_EDIT, "deviation", str(plan), "line one\nline two")
        self.assertEqual(bad_multiline.returncode, 2)

        unknown_verb = self._run(PLAN_EDIT, "rewrite", str(plan), "anything")
        self.assertEqual(unknown_verb.returncode, 2)


if __name__ == "__main__":
    unittest.main()
