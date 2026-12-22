import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import fake_gh
import toolkit_paths

CODE_DIR = pathlib.Path(os.environ.get("CODE_SCRIPT_DIR") or toolkit_paths.CODE_DIR)
PLAN_EDIT = CODE_DIR / "plan_edit.py"
CODE_RELAY = CODE_DIR / "code_relay.py"
sys.path.insert(0, str(CODE_DIR.parent / "lib"))
sys.path.insert(0, str(CODE_DIR.parent / "review"))
import base_failure_run  # noqa: E402
import ci_run  # noqa: E402
import full_check_base  # noqa: E402
import full_check_receipt  # noqa: E402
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
        (self.root / ".git" / "code-phase" / "close-recap.md").write_text(
            "### Concentration\n\n"
            "Concentration gate: largest module app 1 added lines (trigger 100), "
            "branch 1 added lines (trigger 300), moved lines left out. Not triggered: no simplify run needed.\n"
            "Diff split: docs 0 (0%), tests 0 (0%), code 1 (100%) of 1 added lines. No part over 40%.\n\n"
            "### Smoke-test checklist\n\n"
            "- [ ] Run `python3 app.py` and verify exit 0.\n"
        )
        tick = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(tick.returncode, 0, tick.stdout + tick.stderr)
        self.assertIn("- [x] Phase 1: Close pass", plan.read_text())

    def test_tick_of_close_pass_accepts_prior_branch_exit_credit_on_resume_until_code_changes(self):
        plan = self.root / "spec.md"
        close_plan = SAMPLE_PLAN.replace("Phase 1: Core setup (risk: low)", "Phase 1: Close pass (risk: high)")
        close_plan = close_plan.replace("## Phase 1: Core setup", "## Phase 1: Close pass")
        plan.write_text(close_plan)
        base = self._start_phase(plan)
        (self.root / "app.py").write_text("value = 1\n")
        with mock.patch.dict(os.environ, self.env):
            branch_review = {"scope": "branch-exit", "reviewers": ["code-reviewer"]}
            written = review_credit.write_credit(self.root, base_ref=base, by_label=True, review=branch_review)
            self.assertIsNotNone(written)

        resumed = self._run(CODE_DIR / "phase_start.py", "--resume", "--phase", str(plan), "1")
        self.assertEqual(resumed.returncode, 0, resumed.stderr)

        run_folder = self.root / ".git" / "code-phase"
        phase_file = run_folder / "phase.json"
        bumped = phase_file.stat().st_mtime + 10
        os.utime(phase_file, (bumped, bumped))

        recap_file = run_folder / "close-recap.md"
        recap_file.write_text(
            "### Concentration\n\n"
            "Concentration gate: largest module app 1 added lines (trigger 100), "
            "branch 1 added lines (trigger 300), moved lines left out. Not triggered: no simplify run needed.\n"
            "Diff split: docs 0 (0%), tests 0 (0%), code 1 (100%) of 1 added lines. No part over 40%.\n\n"
            "### Smoke-test checklist\n\n"
            "- [ ] Run `python3 app.py` and verify exit 0.\n"
        )
        os.utime(recap_file, (bumped + 1, bumped + 1))

        tick = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(tick.returncode, 0, tick.stdout + tick.stderr)
        self.assertIn("- [x] Phase 1: Close pass", plan.read_text())

        plan.write_text(close_plan)
        (self.root / "app.py").write_text("value = 2\n")
        changed = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(changed.returncode, 2, changed.stdout + changed.stderr)
        self.assertEqual(plan.read_text(), close_plan)

    def test_resumed_close_pass_keeps_its_recap_until_a_later_review_loop(self):
        plan = self.root / "spec.md"
        close_plan = SAMPLE_PLAN.replace("Phase 1: Core setup (risk: low)", "Phase 1: Close pass (risk: high)")
        close_plan = close_plan.replace("## Phase 1: Core setup", "## Phase 1: Close pass")
        plan.write_text(close_plan)
        base = self._start_phase(plan)
        (self.root / "app.py").write_text("value = 1\n")
        with mock.patch.dict(os.environ, self.env):
            branch_review = {"scope": "branch-exit", "reviewers": ["code-reviewer"]}
            written = review_credit.write_credit(self.root, base_ref=base, by_label=True, review=branch_review)
            self.assertIsNotNone(written)
        run_folder = self.root / ".git" / "code-phase"
        recap_file = run_folder / "close-recap.md"
        recap_file.write_text(
            "### Concentration\n\n"
            "Concentration gate: largest module app 1 added lines (trigger 100), "
            "branch 1 added lines (trigger 300), moved lines left out. Not triggered: no simplify run needed.\n"
            "Diff split: docs 0 (0%), tests 0 (0%), code 1 (100%) of 1 added lines. No part over 40%.\n\n"
            "### Smoke-test checklist\n\n"
            "- [ ] Run `python3 app.py` and verify exit 0.\n"
        )

        resumed = self._run(CODE_DIR / "phase_start.py", "--resume", "--phase", str(plan), "1")
        self.assertEqual(resumed.returncode, 0, resumed.stderr)
        tick = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(tick.returncode, 0, tick.stdout + tick.stderr)

        plan.write_text(close_plan)
        loop_state = run_folder / "close-review-loop.md"
        loop_state.write_text("round: 1\n")
        later = recap_file.stat().st_mtime + 10
        os.utime(loop_state, (later, later))
        stale = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(stale.returncode, 2, stale.stdout + stale.stderr)
        self.assertIn("Step 6", stale.stderr)
        self.assertEqual(plan.read_text(), close_plan)

    def test_tick_of_close_pass_refuses_missing_or_incomplete_recap(self):
        plan = self.root / "spec.md"
        close_plan = SAMPLE_PLAN.replace("Phase 1: Core setup (risk: low)", "Phase 1: Close pass (risk: high)")
        close_plan = close_plan.replace("## Phase 1: Core setup", "## Phase 1: Close pass")
        plan.write_text(close_plan)
        base = self._start_phase(plan)
        (self.root / "app.py").write_text("value = 1\n")
        with mock.patch.dict(os.environ, self.env):
            branch_review = {"scope": "branch-exit", "reviewers": ["code-reviewer"]}
            written = review_credit.write_credit(self.root, base_ref=base, by_label=True, review=branch_review)
            self.assertIsNotNone(written)

        run_folder = self.root / ".git" / "code-phase"
        recap_file = run_folder / "close-recap.md"
        gate_line = (
            "Concentration gate: largest module app 140 added lines (trigger 100), "
            "branch 320 added lines (trigger 300), moved lines left out. "
            "TRIGGERED (concentrated): run `/refactor simplify app` on that one module."
        )
        split_line = (
            "Diff split: docs 200 (50%), tests 100 (25%), code 100 (25%) of 400 added lines. "
            "OVERSIZED: new docs files 50% (limit 40%): check each new docs file."
        )
        complete_recap = (
            "## Branch recap — repo @ master\n\n"
            "### Concentration\n\n"
            f"- {gate_line}\n"
            f"- {split_line}\n\n"
            "### Smoke-test checklist\n\n"
            "- [ ] Run `python3 app.py` and confirm exit 0.\n"
        )

        # Missing recap file
        missing = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(missing.returncode, 2)
        self.assertIn("close-recap.md", missing.stderr)
        self.assertEqual(plan.read_text(), close_plan)

        # Stale recap (older than phase.json)
        recap_file.write_text(complete_recap)
        phase_mtime = (run_folder / "phase.json").stat().st_mtime
        os.utime(recap_file, (phase_mtime - 10, phase_mtime - 10))
        stale = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(stale.returncode, 2)
        self.assertIn("close-recap.md", stale.stderr)

        bad_recaps = {
            "missing concentration line": (
                f"### Concentration\n\n- {split_line}\n\n### Smoke-test checklist\n\n- Run `app.py`.\n"
            ),
            "missing concentration verdict": (
                "### Concentration\n\n"
                "Concentration gate: largest module app 10 added lines, branch 20 added lines.\n"
                f"{split_line}\n\n"
                "### Smoke-test checklist\n\n- Run `app.py`.\n"
            ),
            "missing diff split line": (
                f"### Concentration\n\n{gate_line}\n\n### Smoke-test checklist\n\n- Run `app.py`.\n"
            ),
            "missing diff split verdict": (
                f"### Concentration\n\n{gate_line}\n"
                "Diff split: docs 0 (0%), tests 10 (50%), code 10 (50%) of 20 added lines.\n\n"
                "### Smoke-test checklist\n\n- Run `app.py`.\n"
            ),
            "empty smoke-test checklist": (
                f"### Concentration\n\n{gate_line}\n{split_line}\n\n### Smoke-test checklist\n\n"
            ),
            "none smoke-test checklist": (
                f"### Concentration\n\n{gate_line}\n{split_line}\n\n### Smoke-test checklist\n\n- [ ] none.\n"
            ),
            "placeholder smoke-test checklist": (
                f"### Concentration\n\n{gate_line}\n{split_line}\n\n"
                "### Smoke-test checklist\n\n- Run smoke test on <model>\n"
            ),
            "fenced placeholder smoke-test checklist": (
                f"### Concentration\n\n{gate_line}\n{split_line}\n\n"
                "### Smoke-test checklist\n\n- Run `app.py`.\n```\n- Run smoke test on <model>\n```\n"
            ),
            "empty fenced smoke-test checklist": (
                f"### Concentration\n\n{gate_line}\n{split_line}\n\n### Smoke-test checklist\n\n```\n```\n"
            ),
            "bare bullet smoke-test checklist": (
                f"### Concentration\n\n{gate_line}\n{split_line}\n\n### Smoke-test checklist\n\n-\n*\n1.\n"
            ),
        }
        for label, body in bad_recaps.items():
            with self.subTest(label=label):
                recap_file.write_text(body)
                refused = self._run(PLAN_EDIT, "tick", str(plan), "1")
                self.assertEqual(refused.returncode, 2, refused.stdout + refused.stderr)
                self.assertIn("close-recap.md", refused.stderr)
                self.assertEqual(plan.read_text(), close_plan)

        # Complete recap with TRIGGERED + OVERSIZED: + concrete checklist steps passes
        recap_file.write_text(complete_recap)
        tick = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(tick.returncode, 0, tick.stdout + tick.stderr)
        self.assertIn("- [x] Phase 1: Close pass", plan.read_text())

        # Fenced and bolded/backticked concentration lines also pass
        plan.write_text(close_plan)
        fenced_recap = (
            "### Concentration\n\n"
            f"```\n{gate_line}\n```\n"
            f"- **{split_line}**\n\n"
            "### Smoke-test checklist\n\n"
            "- [ ] Run `python3 app.py` and confirm exit 0.\n"
        )
        recap_file.write_text(fenced_recap)
        fenced_tick = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(fenced_tick.returncode, 0, fenced_tick.stdout + fenced_tick.stderr)
        self.assertIn("- [x] Phase 1: Close pass", plan.read_text())

        plan.write_text(close_plan)
        bolded_recap = (
            "### Concentration\n\n"
            f"- **Concentration gate:** {gate_line.removeprefix('Concentration gate: ')}\n"
            f"- `{split_line}`\n\n"
            "### Smoke-test checklist\n\n"
            "- [ ] Run `python3 app.py` and confirm exit 0.\n"
        )
        recap_file.write_text(bolded_recap)
        bolded_tick = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(bolded_tick.returncode, 0, bolded_tick.stdout + bolded_tick.stderr)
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
        source = self.root / "app.py"
        source.write_text("value = 2\n")
        stale = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertNotEqual(stale.returncode, 0)
        self.assertEqual(plan.read_text(), SAMPLE_PLAN)
        source.write_text("value = 1\n")
        tick = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(tick.returncode, 0, tick.stdout + tick.stderr)
        self.assertFalse((self.root / ".git/full-check/receipts.jsonl").exists())

    def test_tick_refuses_a_pass_once_a_later_targeted_check_has_started(self):
        plan = self.root / "spec.md"
        plan.write_text(SAMPLE_PLAN)
        base = self._start_phase(plan)
        (self.root / "app.py").write_text("value = 1\n")
        log = self.root / ".git/targeted.log"
        log.write_text("")
        run_id = full_check_receipt.start_targeted_evidence(self.root, base, str(plan), "1")
        tree = full_check_receipt.current_tree(self.root, log)
        full_check_receipt.write_targeted_evidence(self.root, run_id, log, tree, base, str(plan), "1", False)
        started = (self.root / ".git/code-phase/phase.json").stat().st_mtime
        passed = full_check_receipt.current_phase_evidence(self.root, plan.resolve(), "1", base, started)
        self.assertIsNotNone(passed)

        full_check_receipt.start_targeted_evidence(self.root, base, str(plan), "1")
        tick = self._run(PLAN_EDIT, "tick", str(plan), "1")

        self.assertNotEqual(tick.returncode, 0, tick.stdout + tick.stderr)
        self.assertEqual(plan.read_text(), SAMPLE_PLAN)

    def test_deferred_targeted_evidence_requires_green_ci_and_unchanged_tree(self):
        plan = self.root / "spec.md"
        plan.write_text(SAMPLE_PLAN)
        base = self._start_phase(plan)
        (self.root / "app.py").write_text("value = 1\n")
        log = self.root / ".git/targeted.log"
        log.write_text("")
        run_id = full_check_receipt.start_targeted_evidence(self.root, base, str(plan), "1")
        tree = full_check_receipt.current_tree(self.root, log)
        full_check_receipt.write_targeted_evidence(
            self.root, run_id, log, tree, base, str(plan), "1", False, deferred_to_ci=True
        )
        started = (self.root / ".git/code-phase/phase.json").stat().st_mtime

        with mock.patch.object(ci_run, "head_tree_runs_reason", return_value="no GitHub run covers HEAD"):
            self.assertIsNone(full_check_receipt.current_phase_evidence(self.root, plan.resolve(), "1", base, started))

        with mock.patch.object(ci_run, "head_tree_runs_reason", return_value=""):
            self.assertIsNotNone(
                full_check_receipt.current_phase_evidence(self.root, plan.resolve(), "1", base, started)
            )
            (self.root / "app.py").write_text("value = 2\n")
            self.assertIsNone(full_check_receipt.current_phase_evidence(self.root, plan.resolve(), "1", base, started))

    def test_unchanged_resume_preserves_phase_binding_mtime_so_pre_stop_credit_can_tick(self):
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

        phase_file = self.root / ".git/code-phase/phase.json"
        earlier = phase_file.stat().st_mtime - 60
        os.utime(phase_file, (earlier, earlier))
        resumed = self._run(CODE_DIR / "phase_start.py", "--resume", "--phase", str(plan), "1")
        self.assertEqual(resumed.returncode, 0, resumed.stderr)
        self.assertEqual(phase_file.stat().st_mtime, earlier)

        tick = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(tick.returncode, 0, tick.stdout + tick.stderr)
        self.assertIn("- [x] Phase 1: Core setup", plan.read_text())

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

    def _tick_deferred_phase(self, run_status=None, run_conclusion=""):
        """Tick a phase deferred to CI; with `run_status`, commit the work and have gh list that one run on HEAD."""
        plan = self.root / "spec.md"
        plan.write_text(SAMPLE_PLAN)
        base = self._start_phase(plan)
        (self.root / "app.py").write_text("value = 1\n")
        log = self.root / ".git/targeted.log"
        with mock.patch.dict(os.environ, self.env):
            run_id = full_check_receipt.start_targeted_evidence(self.root, base, plan.name, "1")
            tree = full_check_receipt.current_tree(self.root, log)
            full_check_receipt.write_targeted_evidence(
                self.root, run_id, log, tree, base, plan.name, "1", False, deferred_to_ci=True
            )
        runs = []
        if run_status:
            for args in (("add", "app.py"), ("commit", "-qm", "work")):
                subprocess.run(["git", *args], cwd=self.root, env=self.env, check=True)
            head = subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=self.root, env=self.env, check=True, capture_output=True, text=True
            ).stdout.strip()
            runs = [fake_gh.run_list_entry(7, status=run_status, conclusion=run_conclusion, sha=head)]
        gh_folder = fake_gh.patch_path(self, stdout=json.dumps(runs))
        self.env["PATH"] = f"{gh_folder}{os.pathsep}{self.env['PATH']}"
        tick = self._run(PLAN_EDIT, "tick", str(plan), "1")
        self.assertEqual(tick.returncode, 2)
        self.assertIn("- [ ] Phase 1: Core setup", plan.read_text())
        return tick.stderr

    def test_tick_refuses_deferred_to_ci_phase_and_names_commit_push_ci_and_tick(self):
        stderr = self._tick_deferred_phase()

        self.assertRegex(stderr, r"(?s)commit the phase.*push the branch.*wait for the CI run.*plan_edit\.py tick")
        self.assertNotIn("full_check.py", stderr)

    def test_tick_of_deferred_phase_waits_while_the_ci_run_is_in_progress(self):
        stderr = self._tick_deferred_phase("in_progress")

        self.assertRegex(stderr, r"GitHub run 7 is in_progress.*wait for a green CI run.*plan_edit\.py tick")
        self.assertNotIn("full_check.py", stderr)

    def test_tick_of_deferred_phase_asks_for_a_fix_when_the_ci_run_failed(self):
        stderr = self._tick_deferred_phase("completed", "failure")

        self.assertRegex(stderr, r"fix the cause.*commit, push.*wait for the new run.*plan_edit\.py tick")
        self.assertNotIn("wait for a green CI run", stderr)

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
        pathlib.Path(log_file).write_text("")
        return full_check_base.PASSED, "", full_check_base.empty_details()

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
