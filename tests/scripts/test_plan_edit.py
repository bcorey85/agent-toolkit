import json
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
import base_failure_run  # noqa: E402
import full_check_base  # noqa: E402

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

    def test_plan_edit_adds_deviation_ticks_phase_and_refuses_bad_edits(self):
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

        tick_res = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(tick_res.returncode, 0, tick_res.stderr)
        self.assertIn("- [x] Phase 1: Core setup (risk: low)", plan.read_text())

        already_ticked = self._run(PLAN_EDIT, "tick", str(plan), "2")
        self.assertEqual(already_ticked.returncode, 2)

        unknown_verb = self._run(PLAN_EDIT, "rewrite", str(plan), "anything")
        self.assertEqual(unknown_verb.returncode, 2)


class BaseFailureStoreKeyTests(unittest.TestCase):
    COMMAND = "python3 -m unittest test_app"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = pathlib.Path(tmp.name) / "repo"
        self.repo.mkdir()
        git_env = {**os.environ, **GIT_ENV}
        for args in (("init", "-q"), ("commit", "-q", "--allow-empty", "-m", "base")):
            subprocess.run(["git", *args], cwd=self.repo, env=git_env, check=True, capture_output=True)
        head = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=self.repo, env=git_env, check=True, capture_output=True, text=True
        )
        self.base = head.stdout.strip()
        self.calls = 0

    def run_fn(self, worktree, command, log_file, timeout, env=None, base=None, targeted=False):
        self.calls += 1
        pathlib.Path(log_file).write_text("")
        return full_check_base.PASSED, "", {**full_check_base.empty_details(), "exit_code": 0}

    def ask(self, env):
        return base_failure_run.base_run_result(self.repo, self.base, self.COMMAND, env, 60, self.run_fn)

    def test_same_environment_reuses_the_base_run(self):
        env = {"PLUGINS": "off"}
        self.ask(env)
        self.ask(dict(env))
        self.assertEqual(self.calls, 1)

    def test_other_environment_gets_a_fresh_base_run(self):
        self.ask({"PLUGINS": "off"})
        self.ask({"PLUGINS": "on"})
        self.assertEqual(self.calls, 2)

    def test_row_without_env_digest_is_not_reused(self):
        self.ask({"PLUGINS": "off"})
        store = base_failure_run.store_path(self.repo)
        row = json.loads(store.read_text())
        del row["env_digest"]
        store.write_text(json.dumps(row) + "\n")
        self.ask({"PLUGINS": "off"})
        self.assertEqual(self.calls, 2)

    def test_volatile_variable_does_not_change_the_digest(self):
        first = base_failure_run.env_digest({"PLUGINS": "off", "PWD": "/a", "TMUX_PANE": "%1"})
        second = base_failure_run.env_digest({"PLUGINS": "off", "PWD": "/b", "TMUX_PANE": "%9"})
        self.assertEqual(first, second)
        self.assertNotEqual(first, base_failure_run.env_digest({"PLUGINS": "on", "PWD": "/a"}))


if __name__ == "__main__":
    unittest.main()
