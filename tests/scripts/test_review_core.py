"""Failure-class fixture suite for review/review_core.py.

Each test reproduces a real failure class mined from review_loop_script.py and review_fix.py fix commits.
"""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_core_test_support import (
    BROKEN_ADD,
    FLOATS_ASK,
    WRONG_OP,
    ReviewCoreHelpers,
    read_state,
    run_core,
    write_skips,
    write_text,
)


class ReviewCoreFailureClassesTest(ReviewCoreHelpers, unittest.TestCase):
    def test_clean_tree_stops_with_empty_diff(self):
        root, repo = self.make_repo()
        state = os.path.join(root, "state.json")
        rc, out, _ = run_core("start", "--repo", repo, "--base", "HEAD", "--state", state)
        self.assertEqual(rc, 0)
        self.assertEqual(out["next"]["action"], "done")
        self.assertEqual(out["next"]["reason"], "empty_diff")

    def test_absent_file_finding_dropped(self):
        root, repo = self.make_repo()
        write_text(os.path.join(repo, "app.py"), BROKEN_ADD)
        state = os.path.join(root, "state.json")
        run_core("start", "--repo", repo, "--base", "HEAD", "--state", state)
        rc, rec, _ = self.record_findings(
            root, state, [{"file": "ghost.py", "line": 1, "severity": "fix", "title": "Missing", "detail": "No file"}]
        )
        self.assertEqual(rc, 0)
        self.assertEqual(rec["dropped_missing_files"], ["ghost.py"])
        self.assertEqual(rec["next"]["action"], "done")

    def test_no_change_fix_pass_not_marked_fixed(self):
        _root, _repo, state, _rec = self.start_recorded([WRONG_OP])
        rc, ver, _ = run_core("verify", "--state", state)
        self.assertEqual(rc, 0)
        self.assertFalse(ver["changed_since_review"])
        self.assertEqual(ver["next"]["reason"], "no_code_change")
        self.assertEqual(len(ver["next"]["fixed"]), 0)
        self.assertEqual(len(ver["next"]["open"]), 1)

    def test_self_committed_fix_counts_as_fix_against_base_commit(self):
        _root, repo, state, _rec = self.start_recorded([WRONG_OP])
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b  # committed fix\n")
        self.git(repo, "add", "app.py")
        self.git(repo, "commit", "-q", "-m", "fix add")
        rc, ver, _ = run_core("verify", "--state", state)
        self.assertEqual(rc, 0)
        self.assertTrue(ver["changed_since_review"])
        self.assertEqual(ver["next"]["action"], "review")
        self.assertEqual(ver["next"]["round"], 2)

    def test_resume_preserves_round_notes_and_unanswered_ask(self):
        _root, _repo, state, _rec = self.start_recorded([FLOATS_ASK], start_args=("--notes", "keep ints only"))
        saved = read_state(state)
        self.assertEqual(saved["round"], 1)
        self.assertEqual([item["status"] for item in saved["findings"]], ["ask"])
        self.assertEqual(saved["notes"], "keep ints only")

    def test_a_rejected_ask_can_be_overturned_by_accepting_it(self):
        _root, _repo, state, rec = self.start_recorded([FLOATS_ASK])
        ask_id = rec["next"]["asks"][0]["id"]
        _, ruled, _ = run_core("rule", "--state", state, "--id", ask_id, "--ruling", "reject", "--reason", "no")
        self.assertEqual(ruled["next"]["action"], "done")
        _, overturned, _ = run_core("rule", "--state", state, "--id", ask_id, "--ruling", "accept", "--reason", "ok")
        self.assertEqual(overturned["next"]["action"], "fix")
        self.assertEqual(overturned["next"]["fixes"][0]["id"], ask_id)

    def test_protected_file_passed_by_shell_downgrades_fix_to_ask(self):
        root, repo = self.make_repo(extra_files={"CLAUDE.md": "# rules\n"})
        write_text(os.path.join(repo, "CLAUDE.md"), "# rules\nline 2\n")
        state = os.path.join(root, "state.json")
        run_core("start", "--repo", repo, "--base", "HEAD", "--state", state, "--protected-files", "CLAUDE.md")
        rc, rec, _ = self.record_findings(
            root, state, [{"file": "CLAUDE.md", "line": 2, "severity": "fix", "title": "Tweak", "detail": "edit"}]
        )
        self.assertEqual(rc, 0)
        self.assertEqual(rec["next"]["action"], "ask")
        self.assertEqual([ask["file"] for ask in rec["next"]["asks"]], ["CLAUDE.md"])
        self.assertNotIn("fixes", rec["next"])

    def test_fix_that_reverts_entire_change_stops_with_fix_removed_change(self):
        _root, repo, state, _rec = self.start_recorded([WRONG_OP])
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b\n")
        rc, ver, _ = run_core("verify", "--state", state)
        self.assertEqual(rc, 0)
        self.assertEqual(ver["next"]["action"], "done")
        self.assertEqual(ver["next"]["reason"], "fix_removed_change")

    def test_round_one_fix_outside_the_diff_survives_round_two(self):
        root, repo, state, _rec = self.start_recorded(
            [{"file": "other.py", "line": 1, "severity": "fix", "title": "Bad value", "detail": "?"}]
        )
        write_text(os.path.join(repo, "other.py"), "VALUE = 2\n")
        _, ver1, _ = run_core("verify", "--state", state)
        self.assertEqual(ver1["next"]["action"], "review")

        self.record_findings(root, state, [WRONG_OP], name="f2.json")
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b\n")
        _, ver2, _ = run_core("verify", "--state", state)

        self.assertNotEqual(ver2["next"].get("reason"), "stray_files")
        self.assertEqual(ver2["reverted_outside_scope"], [])
        self.assertEqual(Path(repo, "other.py").read_text(encoding="utf-8"), "VALUE = 2\n")

    def test_new_file_the_fix_creates_stays(self):
        _root, repo, state, _rec = self.start_recorded(
            [{"file": "feature.py", "line": 2, "severity": "fix", "title": "Wrong op", "detail": "x * 2"}],
            edit={"feature.py": "def double(x):\n    return x + 1\n"},
        )
        write_text(
            os.path.join(repo, "feature.py"), "from helpers import twice\n\ndef double(x):\n    return twice(x)\n"
        )
        helper = os.path.join(repo, "helpers.py")
        write_text(helper, "def twice(x):\n    return x * 2\n")

        rc, ver, _ = run_core("verify", "--state", state)
        self.assertEqual(rc, 0)
        self.assertTrue(ver["changed_since_review"])
        self.assertEqual(ver["reverted_outside_scope"], [])
        self.assertTrue(os.path.exists(helper))
        self.assertEqual(ver["next"]["action"], "review")
        self.assertEqual(ver["next"]["round"], 2)

    def test_round_one_ask_does_not_hold_back_the_fixes(self):
        _root, repo, state, rec = self.start_recorded([WRONG_OP, FLOATS_ASK])
        self.assertEqual(rec["next"]["action"], "fix")

        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b  # ok\n")
        _, ver, _ = run_core("verify", "--state", state)
        self.assertEqual(ver["next"]["action"], "review")
        self.assertEqual(ver["next"]["round"], 2)

    def capped_loop_with_open_ask(self):
        _root, repo, state, _rec = self.start_recorded([WRONG_OP, FLOATS_ASK], start_args=("--max-rounds", "1"))
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b  # ok\n")
        _, ver, _ = run_core("verify", "--state", state)
        self.assertEqual(ver["next"]["action"], "ask")
        ask_id = next(item["id"] for item in read_state(state)["findings"] if item["title"] == "Floats?")
        return state, ask_id

    def test_reject_after_round_cap_keeps_the_cap_reason(self):
        state, ask_id = self.capped_loop_with_open_ask()
        _, ruled, _ = run_core("rule", "--state", state, "--id", ask_id, "--ruling", "reject", "--reason", "no")
        self.assertEqual(ruled["next"]["action"], "done")
        self.assertEqual(ruled["next"]["reason"], "max_rounds_reached")

    def test_accept_after_round_cap_applies_the_fix_and_keeps_the_cap_reason(self):
        state, ask_id = self.capped_loop_with_open_ask()
        _, ruled, _ = run_core("rule", "--state", state, "--id", ask_id, "--ruling", "accept", "--reason", "yes")
        self.assertEqual(ruled["next"]["action"], "fix")
        self.assertEqual(ruled["next"]["fixes"][0]["id"], ask_id)
        repo = read_state(state)["repo"]
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b  # floats ok\n")
        _, ver, _ = run_core("verify", "--state", state)
        self.assertEqual(ver["next"]["action"], "done")
        self.assertEqual(ver["next"]["reason"], "max_rounds_reached")

    def test_accept_after_a_non_cap_stop_does_not_reopen_a_fix_pass(self):
        _root, repo, state, _rec = self.start_recorded([WRONG_OP, FLOATS_ASK], start_args=("--check", "false"))
        for attempt in range(3):
            write_text(os.path.join(repo, "app.py"), f"def add(a, b):\n    return a - b  # try {attempt}\n")
            _, ver, _ = run_core("verify", "--state", state)
        self.assertEqual(ver["next"]["action"], "ask")
        ask_id = next(item["id"] for item in read_state(state)["findings"] if item["title"] == "Floats?")
        _, ruled, _ = run_core("rule", "--state", state, "--id", ask_id, "--ruling", "accept", "--reason", "yes")
        self.assertEqual(ruled["next"]["action"], "done")
        self.assertEqual(ruled["next"]["reason"], "check_still_failing")

    def test_skipped_accepted_ask_after_the_cap_still_ends_max_rounds_reached(self):
        state, ask_id = self.capped_loop_with_open_ask()
        run_core("rule", "--state", state, "--id", ask_id, "--ruling", "accept", "--reason", "yes")
        skips = write_skips(os.path.dirname(state), {ask_id: "SKIPPED: not needed"})
        _, ver, _ = run_core("verify", "--state", state, "--skipped", skips)
        self.assertEqual(ver["next"]["action"], "done")
        self.assertEqual(ver["next"]["reason"], "max_rounds_reached")

    def record_two_fixes(self, check=None):
        start_args = ("--check", check) if check else ()
        findings = [WRONG_OP, {"file": "app.py", "line": 1, "severity": "fix", "title": "Name", "detail": "rename"}]
        root, repo, state, _rec = self.start_recorded(findings, start_args=start_args)
        ids = {item["title"]: item["id"] for item in read_state(state)["findings"]}
        return root, repo, state, ids

    def finding_by_title(self, state, title):
        return next(item for item in read_state(state)["findings"] if item["title"] == title)

    def test_skip_survives_a_failing_check_then_passing_verify(self):
        root, repo, state, ids = self.record_two_fixes(check="python3 -c 'import app; assert app.add(2, 3) == 5'")
        skips = write_skips(root, {ids["Name"]: "SKIPPED: keep name"})
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a * b\n")
        rc, _, _ = run_core("verify", "--state", state, "--skipped", skips)
        self.assertEqual(rc, 1)
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a + b  # ok\n")
        rc, _, _ = run_core("verify", "--state", state)
        self.assertEqual(rc, 0)
        skipped = self.finding_by_title(state, "Name")
        self.assertEqual(skipped["status"], "skipped")
        self.assertEqual(skipped["skip_reason"], "SKIPPED: keep name")
        self.assertEqual(self.finding_by_title(state, "Wrong op")["status"], "fixed")

    def test_skip_reason_kept_when_the_coder_changes_nothing(self):
        root, _, state, ids = self.record_two_fixes()
        skips = write_skips(root, {ids["Name"]: "SKIPPED: keep name"})
        _, ver, _ = run_core("verify", "--state", state, "--skipped", skips)
        self.assertEqual(ver["next"]["reason"], "no_code_change")
        skipped = self.finding_by_title(state, "Name")
        self.assertEqual(skipped["status"], "skipped")
        self.assertEqual(skipped["skip_reason"], "SKIPPED: keep name")
        self.assertEqual(self.finding_by_title(state, "Wrong op")["status"], "fix")

    def test_renamed_file_reads_as_the_plain_new_path_in_the_diff_summary(self):
        root, repo = self.make_repo()
        self.git(repo, "mv", "other.py", "renamed.py")
        state = os.path.join(root, "state.json")
        _, out, _ = run_core("start", "--repo", repo, "--base", "HEAD", "--state", state)
        self.assertIn("renamed.py", out["diff"]["files"])
        self.assertIn("other.py", out["diff"]["files"])
        self.assertNotIn("other.py => renamed.py", out["diff"]["files"])


if __name__ == "__main__":
    unittest.main()
