"""Check execution, failure stops, and blocker behavior for review/review_core.py."""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_core_test_support import (
    BROKEN_ADD,
    WRONG_OP,
    ReviewCoreHelpers,
    receipt_check_command,
    run_core,
    write_skips,
    write_text,
)


class ReviewCoreChecksTest(ReviewCoreHelpers, unittest.TestCase):
    def test_a_check_with_no_result_stops_without_a_fix_pass(self):
        root, repo = self.make_repo()
        write_text(os.path.join(repo, "app.py"), BROKEN_ADD)
        runner = os.path.join(root, "full_check.py")
        write_text(runner, "raise SystemExit(3)\n")
        state = os.path.join(root, "state.json")
        check = f"{sys.executable} {runner} . --targeted"
        run_core("start", "--repo", repo, "--base", "HEAD", "--state", state, "--check", check)
        self.record_findings(root, state, [WRONG_OP])
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b  # fixed\n")

        _rc, ver, _ = run_core("verify", "--state", state)

        self.assertEqual(ver["next"]["action"], "done")
        self.assertEqual(ver["next"]["reason"], "check_no_result")

    def test_failing_check_blocks_done_then_a_passing_one_starts_round_two(self):
        check = "python3 -c 'import app; assert app.add(2, 3) == 5'"
        _root, repo, state, _rec = self.start_recorded([WRONG_OP], start_args=("--check", check))

        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a * b\n")
        rc, bad_ver, _ = run_core("verify", "--state", state)
        self.assertEqual(rc, 1)
        self.assertEqual(bad_ver["next"]["action"], "fix_checks")

        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b  # ok\n")
        rc, good_ver, _ = run_core("verify", "--state", state)
        self.assertEqual(rc, 0)
        self.assertEqual(good_ver["next"]["action"], "review")
        self.assertEqual(good_ver["next"]["round"], 2)

    def test_check_the_fixer_cannot_pass_stops_with_the_check_named(self):
        _root, repo, state, _rec = self.start_recorded([WRONG_OP], start_args=("--check", "exit 3"))

        actions = []
        for attempt in range(6):
            write_text(os.path.join(repo, "app.py"), f"def add(a, b):\n    return a + b  # try {attempt}\n")
            _, ver, _ = run_core("verify", "--state", state)
            actions.append(ver["next"]["action"])
            if ver["next"]["action"] == "done":
                break

        self.assertEqual(actions[-1], "done")
        self.assertLess(len(actions), 6)
        self.assertEqual(ver["next"]["reason"], "check_still_failing")
        self.assertEqual(ver["next"]["failed_check"]["cmd"], "exit 3")

    def test_wide_check_output_reaches_the_fixer_and_a_stopped_run_keeps_its_fixes(self):
        check = "echo src/failing_file.ts; python3 -c \"print('x' * 3000)\"; exit 1"
        _root, repo, state, _rec = self.start_recorded([WRONG_OP], start_args=("--check", check))
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b\n")

        _, ver, _ = run_core("verify", "--state", state)
        self.assertEqual(ver["next"]["action"], "fix_checks")
        self.assertNotIn("src/failing_file.ts", ver["next"]["check"]["tail"])
        self.assertIn("src/failing_file.ts", Path(ver["next"]["check"]["log"]).read_text())
        while ver["next"]["action"] != "done":
            _, ver, _ = run_core("verify", "--state", state)

        self.assertEqual(ver["next"]["reason"], "check_still_failing")
        self.assertEqual(ver["next"]["open"], [])
        self.assertEqual([item["title"] for item in ver["next"]["fixed"]], ["Wrong op"])

    def test_a_check_stop_with_no_edit_leaves_the_finding_open(self):
        _root, _repo, state, _rec = self.start_recorded([WRONG_OP], start_args=("--check", "exit 3"))

        _, ver, _ = run_core("verify", "--state", state)
        while ver["next"]["action"] != "done":
            _, ver, _ = run_core("verify", "--state", state)

        self.assertEqual(ver["next"]["reason"], "check_still_failing")
        self.assertEqual([item["title"] for item in ver["next"]["open"]], ["Wrong op"])
        self.assertEqual(ver["next"]["fixed"], [])

    def test_a_check_stop_reports_a_skipped_finding_as_skipped(self):
        findings = [WRONG_OP, {"file": "app.py", "line": 1, "severity": "fix", "title": "No types", "detail": "?"}]
        root, repo, state, rec = self.start_recorded(findings, start_args=("--check", "exit 3"))
        ids = {item["title"]: item["id"] for item in rec["next"]["fixes"]}
        skips = write_skips(root, {ids["No types"]: "SKIPPED 2: false positive"}, name="skipped.json")
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b  # ok\n")

        _, ver, _ = run_core("verify", "--state", state, "--skipped", skips)
        while ver["next"]["action"] != "done":
            _, ver, _ = run_core("verify", "--state", state)

        self.assertEqual(ver["next"]["reason"], "check_still_failing")
        self.assertEqual([item["title"] for item in ver["next"]["fixed"]], ["Wrong op"])
        self.assertEqual([item["title"] for item in ver["next"]["skipped"]], ["No types"])

    def test_check_that_cannot_run_stops_with_a_blocker_and_sends_no_fix_pass(self):
        root, repo = self.make_repo()
        write_text(os.path.join(repo, "app.py"), BROKEN_ADD)
        check = receipt_check_command(root, repo, result="setup fault (exit 1)", exit_code=1, satisfied=False)
        state = os.path.join(root, "state.json")
        run_core("start", "--repo", repo, "--base", "HEAD", "--state", state, "--check", check)
        self.record_findings(root, state, [WRONG_OP])
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b  # fix\n")

        rc, ver, _ = run_core("verify", "--state", state)

        self.assertEqual(rc, 1)
        self.assertEqual(ver["next"]["action"], "done")
        self.assertEqual(ver["next"]["reason"], "check_setup_fault")
        self.assertIn("setup fault", ver["next"]["blocker"])


if __name__ == "__main__":
    unittest.main()
