import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import toolkit_paths

CODE_DIR = pathlib.Path(os.environ.get("CODE_SCRIPT_DIR") or toolkit_paths.CODE_DIR)
PLAN_EDIT = CODE_DIR / "plan_edit.py"
CODE_RELAY = CODE_DIR / "code_relay.py"
sys.path.insert(0, str(CODE_DIR.parent / "lib"))
sys.path.insert(0, str(CODE_DIR.parent / "review"))
import base_failure_run  # noqa: E402
import full_check_base  # noqa: E402
import review_credit  # noqa: E402

GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_SYSTEM": "/dev/null",
}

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

    def _start_phase(self, plan, *extra_files):
        subprocess.run(["git", "init", "-q"], cwd=self.root, env=self.env, check=True)
        subprocess.run(["git", "add", plan.name, *extra_files], cwd=self.root, env=self.env, check=True)
        subprocess.run(["git", "commit", "-qm", "plan"], cwd=self.root, env=self.env, check=True)
        started = self._run(CODE_DIR / "phase_start.py", "--phase", str(plan), "1")
        self.assertEqual(started.returncode, 0, started.stderr)
        return started.stdout.strip()

    def test_tick_refuses_resume_edits_after_review(self):
        plan = self.root / "spec.md"
        plan.write_text(SAMPLE_PLAN)
        base = self._start_phase(plan)
        source = self.root / "app.py"
        source.write_text("value = 1\n")
        with mock.patch.dict(os.environ, self.env):
            self.assertIsNotNone(review_credit.write_credit(self.root, base_ref=base, by_label=True))
        source.write_text("value = 2\n")
        tick = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertNotEqual(tick.returncode, 0)
        self.assertEqual(plan.read_text(), SAMPLE_PLAN)
        source.write_text("value = 1\n")
        accepted = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(accepted.returncode, 0, accepted.stdout + accepted.stderr)
        self.assertIn("- [x] Phase 1: Core setup", plan.read_text())

    def test_tick_of_close_pass_needs_branch_exit_credit(self):
        plan = self.root / "spec.md"
        close_plan = SAMPLE_PLAN.replace("Phase 1: Core setup (risk: low)", "Phase 1: Close pass (risk: high)")
        close_plan = close_plan.replace("## Phase 1: Core setup", "## Phase 1: Close pass")
        plan.write_text(close_plan)
        base = self._start_phase(plan)
        unchanged = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(unchanged.returncode, 2)
        self.assertEqual(plan.read_text(), close_plan)
        (self.root / "app.py").write_text("value = 1\n")
        with mock.patch.dict(os.environ, self.env):
            phase_review = {"scope": "phase", "reviewers": ["test-reviewer"]}
            written = review_credit.write_credit(self.root, base_ref=base, by_label=True, review=phase_review)
            self.assertIsNotNone(written)
        refused = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(refused.returncode, 2)
        self.assertIn("/close-branch Step 4", refused.stderr)
        self.assertEqual(plan.read_text(), close_plan)
        with mock.patch.dict(os.environ, self.env):
            branch_review = {"scope": "branch-exit", "reviewers": ["code-reviewer"]}
            written = review_credit.write_credit(self.root, base_ref=base, by_label=True, review=branch_review)
            self.assertIsNotNone(written)
        tick = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(tick.returncode, 0, tick.stdout + tick.stderr)
        self.assertIn("- [x] Phase 1: Close pass", plan.read_text())

    def test_tick_accepts_current_targeted_phase_verification_without_branch_credit(self):
        plan = self.root / "spec.md"
        plan.write_text(SAMPLE_PLAN)
        base = self._start_phase(plan)
        (self.root / "app.py").write_text("value = 1\n")
        tests = self.root / "tests"
        (tests / "scripts").mkdir(parents=True)
        (tests / "scripts/test_app.py").touch()
        (tests / "parallel_tests.py").write_text("print('1 tests in 1 files, 0 failed')\n")
        checked = self._run(
            CODE_DIR.parent / "review/full_check.py",
            str(self.root),
            "--targeted",
            "--base",
            base,
            "--plan",
            str(plan),
            "--phase",
            "1",
            "--log",
            str(self.root / ".git/targeted.log"),
        )
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
        before_review = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertNotEqual(before_review.returncode, 0)
        marked = self._run(
            CODE_DIR.parent / "review/loop_credit.py",
            "record-phase",
            str(self.root),
            "--base",
            base,
            "--plan",
            str(plan),
            "--phase",
            "1",
            "--reason",
            "no_actionable_findings",
        )
        self.assertEqual(marked.returncode, 0, marked.stdout + marked.stderr)
        source = self.root / "app.py"
        source.write_text("value = 2\n")
        stale = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertNotEqual(stale.returncode, 0)
        self.assertEqual(plan.read_text(), SAMPLE_PLAN)
        source.write_text("value = 1\n")
        tick = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(tick.returncode, 0, tick.stdout + tick.stderr)
        self.assertFalse((self.root / ".git/full-check/receipts.jsonl").exists())

    def test_tick_accepts_phase_whose_only_test_failure_already_fails_on_base(self):
        plan = self.root / "spec.md"
        verification = "Do setup.\n\n#### Automated Verification\n\n- [ ] `python3 -m unittest test_app`\n"
        plan.write_text(SAMPLE_PLAN.replace("Do setup.\n", verification))
        (self.root / ".gitignore").write_text("__pycache__/\n")
        test_file = self.root / "test_app.py"
        failing_test = (
            "import unittest\n\n\nclass AppTest(unittest.TestCase):\n"
            "    def test_value(self):\n        self.assertEqual(1, 2)\n"
        )
        test_file.write_text(failing_test)
        base = self._start_phase(plan, ".gitignore", test_file.name)
        added_test = "    def test_added(self):\n        self.assertTrue(True)\n\n"
        test_file.write_text(failing_test.replace("    def test_value", added_test + "    def test_value"))

        checked = self._run(
            CODE_DIR.parent / "review/full_check.py",
            str(self.root),
            "--targeted",
            "--base",
            base,
            "--plan",
            str(plan),
            "--phase",
            "1",
            "--log",
            str(self.root / ".git/targeted.log"),
        )
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
        marked = self._run(
            CODE_DIR.parent / "review/loop_credit.py",
            "record-phase",
            str(self.root),
            "--base",
            base,
            "--plan",
            str(plan),
            "--phase",
            "1",
            "--reason",
            "no_actionable_findings",
        )
        self.assertEqual(marked.returncode, 0, marked.stdout + marked.stderr)
        tick = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(tick.returncode, 0, tick.stdout + tick.stderr)
        self.assertIn("- [x] Phase 1", plan.read_text())
        worktrees = subprocess.run(
            ["git", "worktree", "list", "--porcelain"],
            cwd=self.root,
            env=self.env,
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertNotIn(".git/full-check/base-run/", worktrees.stdout)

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

        self._start_phase(plan)
        tick_res = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(tick_res.returncode, 0, tick_res.stderr)
        self.assertIn("- [x] Phase 1: Core setup (risk: low)", plan.read_text())

        already_ticked = self._run(PLAN_EDIT, "tick", str(plan), "2")
        self.assertEqual(already_ticked.returncode, 2)

        unknown_verb = self._run(PLAN_EDIT, "rewrite", str(plan), "anything")
        self.assertEqual(unknown_verb.returncode, 2)

    def test_code_relay_prints_applied_skipped_and_open_counts_from_findings_record(self):
        repo = self.root / "repo"
        repo.mkdir()
        subprocess.run(["git", "init", "-b", "master"], cwd=repo, env=self.env, check=True, capture_output=True)
        (repo / "a.py").write_text("x = 1\n")
        subprocess.run(["git", "add", "a.py"], cwd=repo, env=self.env, check=True, capture_output=True)
        subprocess.run(["git", "commit", "-m", "init"], cwd=repo, env=self.env, check=True, capture_output=True)

        git_dir = pathlib.Path(
            subprocess.run(
                ["git", "rev-parse", "--absolute-git-dir"],
                cwd=repo,
                env=self.env,
                text=True,
                capture_output=True,
                check=True,
            ).stdout.strip()
        )
        phase_dir = git_dir / "code-phase"
        phase_dir.mkdir(parents=True)
        (phase_dir / "stop.md").write_text("Phase 1 complete. All 7 findings handled.\n\nTo go on: /code resume\n")
        result = {
            "action": "done",
            "reason": "no_actionable_findings",
            "fixed": [{"id": f"f{i}", "file": "a.py", "line": i, "title": f"fix {i}"} for i in range(1, 5)],
            "skipped": [{"id": "s1", "file": "a.py", "line": 5, "title": "skip 1"}],
            "advisory": [
                {"id": "a1", "file": "a.py", "line": 6, "title": "nit 1"},
                {"id": "a2", "file": "a.py", "line": 7, "title": "nit 2"},
            ],
            "rejected": [],
            "open": [],
            "blocker": None,
            "failed_check": None,
            "credit": "recorded",
        }
        (phase_dir / "review-result.json").write_text(json.dumps(result) + "\n")

        relayed = self._run(CODE_RELAY, cwd=repo)
        self.assertEqual(relayed.returncode, 0, relayed.stderr)
        self.assertIn("4 applied, 3 skipped, 0 open", relayed.stdout)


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
        return full_check_base.NOT_RUN_TIMEOUT, "", ""

    def ask(self, env):
        return base_failure_run.base_blocks(self.repo, self.base, self.COMMAND, env, 60, self.run_fn)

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
