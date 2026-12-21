"""Failure-class fixture suite for review/review_driver.py.

Each test reproduces a failure class that lowers planted-bug recall against live /review.
"""

import json
import os
import shlex
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_driver_test_support import (
    SCRIPT,
    ReviewDriverHelpers,
    driver_module,
    graded,
    write_executable,
    write_text,
)
from toolkit_paths import LIB_DIR

sys.path.insert(0, str(LIB_DIR))
import receipt_repo
import row_files

PROSE_CLAUDE = """#!/bin/sh
printf '%s' '{"result": "I looked at the diff and it seems fine overall."}'
"""

COMMENT_FINDING_CLAUDE = """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
prompt = args[args.index("-p") + 1]
if "--json-schema" in args:
    finding = {"file": "app.py", "line": 2, "severity": "fix", "title": "Stale comment",
               "detail": "The comment says add subtracts b; that claim does not hold.",
               "level": "should-fix", "rule_id": "core:S1", "class": "docs"}
    print(json.dumps({"structured_output": {"findings": [finding]}}))
else:
    with open(os.environ["CODER_PROMPT_FILE"], "w", encoding="utf-8") as handle:
        handle.write(prompt)
    print(json.dumps({"result": "Edited the comment."}))
"""

MUST_FIX_THEN_FIX_CLAUDE = """#!/usr/bin/env python3
import json, sys
args = sys.argv[1:]
if "--json-schema" in args:
    finding = {"file": "app.py", "line": 2, "severity": "fix", "title": "Wrong operator",
               "detail": "total subtracts b; add must add it.", "level": "must-fix", "rule_id": "core:M3",
               "class": "bug"}
    smell = {"file": "app.py", "line": 3, "severity": "fix", "title": "Needless temporary",
             "detail": "second only renames b; use b directly.", "level": "should-fix", "rule_id": "core:S1",
             "class": "smell"}
    print(json.dumps({"structured_output": {"findings": [finding, smell]}}))
else:
    with open("app.py", "w", encoding="utf-8") as handle:
        handle.write("def add(a, b):\\n    first = a\\n    second = b\\n    total = first + second\\n"
                     "    return total\\n")
    print(json.dumps({"result": "Fixed the operator."}))
"""

ARGV_RECORDING_CLAUDE = """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
with open(os.environ["ARGV_LOG"], "a", encoding="utf-8") as handle:
    handle.write(json.dumps(args) + "\\n")
if "--json-schema" not in args:
    print(json.dumps({"result": "done"}))
    sys.exit(0)
print(json.dumps({"structured_output": {"findings": []}}))
"""

VERDICT_CLAUDE = """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
if "--json-schema" not in args:
    print(json.dumps({"result": "done"}))
    sys.exit(0)
if "not_applicable" in args[args.index("--json-schema") + 1]:
    print(json.dumps({"structured_output": json.loads(os.environ["FAKE_VERDICT"])}))
    sys.exit(0)
print(json.dumps({"structured_output": {"findings": json.loads(os.environ.get("FAKE_FINDINGS", "[]"))}}))
"""

RULING_CLAUDE = """#!/usr/bin/env python3
import json, os, re, sys
args = sys.argv[1:]
if "--json-schema" not in args:
    print(json.dumps({"result": "done"}))
    sys.exit(0)
if "rulings" in args[args.index("--json-schema") + 1]:
    prompt = args[args.index("-p") + 1]
    with open(os.environ["RULER_MARKER"], "w", encoding="utf-8") as handle:
        handle.write("ruler ran")
    ask_ids = re.findall(r"\\[([^\\]]+)\\]", prompt)
    rulings = [{"id": ask_id, "ruling": "reject", "reason": "fine"} for ask_id in ask_ids]
    print(json.dumps({"structured_output": {"rulings": rulings}}))
    sys.exit(0)
print(json.dumps({"structured_output": {"findings": json.loads(os.environ["FAKE_FINDINGS"])}}))
"""

OWNER_MOVE_CLAUDE = """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
repo = os.environ["FAKE_REPO"]
if "--json-schema" in args:
    finding = {"file": "app.py", "line": 1, "severity": "fix", "title": "Helper in the wrong module",
               "detail": "Move add into its owner module lib/helpers.py and import it from there.",
               "level": "should-fix", "rule_id": "core:S4", "class": "smell"}
    print(json.dumps({"structured_output": {"findings": [finding]}}))
    sys.exit(0)
with open(os.path.join(repo, "lib", "helpers.py"), "w", encoding="utf-8") as handle:
    handle.write("def add(a, b):\\n    return a - b\\n")
with open(os.path.join(repo, "app.py"), "w", encoding="utf-8") as handle:
    handle.write("from lib.helpers import add\\n")
print(json.dumps({"result": "Moved add."}))
"""


class ReviewDriverFailureClassesTest(ReviewDriverHelpers, unittest.TestCase):
    def test_prose_reviewer_reply_fails_the_step_and_is_not_recorded_clean(self):
        root, repo, _ = self.subtract_repo()
        state = os.path.join(root, "state.json")
        env = self.claude_env(root, PROSE_CLAUDE)

        proc = subprocess.run(
            [
                sys.executable,
                SCRIPT,
                "--harness",
                "claude",
                "--repo",
                repo,
                "--state",
                state,
                "--agents-dir",
                os.path.join(root, "agents"),
            ],
            capture_output=True,
            text=True,
            env=env,
        )

        self.assertNotEqual(proc.returncode, 0)
        with open(state, encoding="utf-8") as handle:
            saved = json.load(handle)
        self.assertEqual(saved["phase"], "review")

    def test_every_reviewer_call_starts_claude_with_no_mcp_servers_and_no_skills(self):
        root, repo, _ = self.subtract_repo()
        argv_log = os.path.join(root, "argv.jsonl")
        env = self.claude_env(root, ARGV_RECORDING_CLAUDE, ARGV_LOG=argv_log)

        subprocess.run(
            [
                sys.executable,
                SCRIPT,
                "--harness",
                "claude",
                "--repo",
                repo,
                "--max-rounds",
                "1",
                "--state",
                os.path.join(root, "state.json"),
                "--agents-dir",
                os.path.join(root, "agents"),
            ],
            capture_output=True,
            text=True,
            env=env,
        )

        with open(argv_log, encoding="utf-8") as handle:
            calls = [json.loads(line) for line in handle]
        reviewer_calls = [args for args in calls if "--json-schema" in args]
        self.assertTrue(reviewer_calls)
        for args in reviewer_calls:
            self.assertIn("--strict-mcp-config", args)
            self.assertEqual(json.loads(args[args.index("--mcp-config") + 1]), {"mcpServers": {}})
            self.assertIn("--disable-slash-commands", args)

    def run_driver_with_failing_claude(self, stdout):
        root, repo, _ = self.subtract_repo()
        env = self.claude_env(root, f"#!/bin/sh\nprintf '%s' {shlex.quote(stdout)}\nexit 1\n")

        return subprocess.run(
            [
                sys.executable,
                SCRIPT,
                "--harness",
                "claude",
                "--repo",
                repo,
                "--state",
                os.path.join(root, "state.json"),
                "--agents-dir",
                os.path.join(root, "agents"),
            ],
            capture_output=True,
            text=True,
            env=env,
        )

    def test_failed_claude_call_shows_the_errors_and_result_from_its_stdout_json(self):
        proc = self.run_driver_with_failing_claude(json.dumps({"errors": ["boom-error"], "result": "boom-result"}))

        self.assertNotEqual(proc.returncode, 0)
        output = proc.stdout + proc.stderr
        self.assertIn("boom-error", output)
        self.assertIn("boom-result", output)

    def test_failed_claude_call_shows_stdout_that_is_not_json(self):
        proc = self.run_driver_with_failing_claude("boom-plain-text")

        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("boom-plain-text", proc.stdout + proc.stderr)

    def test_every_fix_prompt_carries_the_comment_rule(self):
        root, repo = self.make_repo()
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    # subtracts b\n    return a + b\n")
        prompt_file = os.path.join(root, "coder-prompt.txt")
        env = self.claude_env(root, COMMENT_FINDING_CLAUDE, CODER_PROMPT_FILE=prompt_file)

        subprocess.run(
            [
                sys.executable,
                SCRIPT,
                "--harness",
                "claude",
                "--repo",
                repo,
                "--max-rounds",
                "1",
                "--state",
                os.path.join(root, "state.json"),
                "--agents-dir",
                os.path.join(root, "agents"),
            ],
            capture_output=True,
            text=True,
            env=env,
        )

        with open(prompt_file, encoding="utf-8") as handle:
            self.assertIn(driver_module().review_loop_plan.COMMENT_FINDING_RULE, handle.read())

    def test_the_check_fix_brief_names_the_whole_check_log_after_a_long_tail(self):
        driver = driver_module()
        root, repo = self.make_repo()
        log_file = os.path.join(root, "state.json.check.log")
        action = {
            "action": "fix_checks",
            "round": 1,
            "files": ["app.py"],
            "check": {"tail": "x" * 1000, "log": log_file},
        }
        with (
            mock.patch.object(driver, "invoke_harness", return_value="done") as harness_call,
            mock.patch.object(driver, "format_review_files"),
            mock.patch.object(driver, "run_core", return_value=(0, {"next": {}})),
        ):
            driver.run_fix_step(
                "claude",
                repo,
                action,
                {"agents_dir": os.path.join(root, "agents")},
                root,
                os.path.join(root, "state.json"),
            )

        prompt = harness_call.call_args.args[2]
        self.assertIn(log_file, prompt)

    def test_loop_ending_with_an_open_finding_records_no_review_credit(self):
        root, repo = self.make_repo()
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    # subtracts b\n    return a + b\n")
        home = os.path.join(root, "home")
        env = self.claude_env(
            root,
            COMMENT_FINDING_CLAUDE,
            CODER_PROMPT_FILE=os.path.join(root, "coder-prompt.txt"),
            HOME=home,
            CLAUDE_CODE_SESSION_ID="credit-test",
        )

        proc = subprocess.run(
            [
                sys.executable,
                SCRIPT,
                "--harness",
                "claude",
                "--repo",
                repo,
                "--max-rounds",
                "1",
                "--state",
                os.path.join(root, "state.json"),
                "--agents-dir",
                os.path.join(root, "agents"),
            ],
            capture_output=True,
            text=True,
            env=env,
        )

        result = json.loads(proc.stdout)
        self.assertTrue(result["open"])
        self.assertFalse(os.path.exists(os.path.join(home, ".claude", "state", "review-gate")))

    def test_a_ticket_only_criteria_target_stops_the_launch_with_exit_2_before_any_run(self):
        root, repo = self.make_repo()
        marker = os.path.join(root, "claude-called")
        env = self.scripted_env(root, FAKE_FINDINGS="[]")
        write_executable(os.path.join(root, "bin", "claude"), f"#!/bin/sh\ntouch {shlex.quote(marker)}\n")

        proc = self.run_driver(root, repo, env, "--criteria", "LED-77")

        self.assertEqual(proc.returncode, 2)
        self.assertIn("queue_ticket.py", proc.stderr)
        self.assertIn("<issue>", proc.stderr)
        self.assertFalse(os.path.exists(os.path.join(root, "state.json")))
        self.assertFalse(os.path.exists(marker))

    def test_full_check_flag_saves_a_check_command_with_the_folded_base_plan_and_phase(self):
        root, repo = self.make_repo()
        write_text(os.path.join(repo, "docs", "plan.md"), "# Plan\n\n## Phase 1: One\n")
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a - b\n")
        env = self.scripted_env(root, FAKE_FINDINGS="[]")
        base = self.git(repo, "rev-parse", "HEAD")

        self.run_driver(root, repo, env, "--full-check", "--base", "HEAD", "--plan", "docs/plan.md", "--phase", "1")

        with open(os.path.join(root, "state.json"), encoding="utf-8") as handle:
            words = shlex.split(json.load(handle)["check_cmd"])
        self.assertEqual(Path(words[1]).name, "full_check.py")
        self.assertEqual(words[words.index("--base") + 1], base)
        self.assertEqual(words[words.index("--plan") + 1], "docs/plan.md")
        self.assertEqual(words[words.index("--phase") + 1], "1")

    def test_a_lane_run_writes_graded_finding_run_and_metrics_rows_to_the_local_files(self):
        root, repo = self.make_repo()
        write_text(
            os.path.join(repo, "app.py"),
            "def add(a, b):\n    first = a\n    second = b\n    total = first - second\n    return total\n",
        )
        write_text(
            os.path.join(repo, "test_app.py"), "from app import add\n\n\ndef test_add():\n    assert add(1, 2)\n"
        )
        row_env = row_files.install(root)
        env = self.scripted_env(root, CLAUDE_TOOLKIT_TELEMETRY="1", **row_env)
        write_executable(os.path.join(root, "bin", "claude"), MUST_FIX_THEN_FIX_CLAUDE)

        proc = self.run_driver(root, repo, env, "--lane", "code", "--scope", "branch-exit", "--max-rounds", "1")

        self.assertEqual(proc.returncode, 0, proc.stderr)
        finding_rows = row_files.local_rows(env, "review_finding")
        self.assertEqual(len({row["finding_id"] for row in finding_rows}), 2)
        must_fix_rows = [row for row in finding_rows if row["rule_id"] == "core:M3"]
        should_fix_rows = [row for row in finding_rows if row["rule_id"] == "core:S1"]
        self.assertEqual([row["actioned"] for row in must_fix_rows], ["none", "fixed"])
        self.assertEqual([row["actioned"] for row in should_fix_rows], ["none", "fixed"])
        for row in must_fix_rows:
            self.assertEqual((row["level"], row["class"], row["blocker"]), ("must-fix", "bug", "yes"))
        for row in should_fix_rows:
            self.assertEqual((row["level"], row["class"], row["blocker"]), ("should-fix", "smell", "no"))
        run_rows = row_files.local_rows(env, "review_run")
        gates = [row["gate"] for row in run_rows]
        self.assertEqual(gates, ["code-reviewer", "docs-reviewer", "test-reviewer", "smell-reviewer"])
        run = run_rows[0]
        self.assertEqual(
            (run["gate"], run["n_findings"], run["result"], run["source"]),
            ("code-reviewer", 2, "NEEDS CHANGES", "round"),
        )
        self.assertEqual((run["lane"], run["scope"], run.get("phase")), ("code", "branch-exit", None))
        metrics_rows = row_files.local_rows(env, "review_metrics")
        self.assertEqual(len(metrics_rows), 1)
        metrics = metrics_rows[0]
        self.assertEqual(
            (
                metrics["fix"],
                metrics["fixed"],
                metrics["blocker"],
                metrics["level_must_fix"],
                metrics["level_should_fix"],
                metrics["level_nit"],
                metrics["result"],
                metrics["test_intent_ran"],
            ),
            (2, 2, 1, 1, 1, 0, "NEEDS CHANGES", 0),
        )

    def test_a_fix_in_an_untouched_module_the_finding_names_is_kept(self):
        root, repo = self.make_repo()
        write_text(os.path.join(repo, "lib", "helpers.py"), "def sub(a, b):\n    return a - b\n")
        self.git(repo, "add", ".")
        self.git(repo, "commit", "-q", "-m", "helpers")
        self.git(repo, "update-ref", "refs/remotes/origin/master", "HEAD")
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a - b\n")
        env = self.scripted_env(root, FAKE_REPO=repo)
        write_text(os.path.join(root, "bin", "claude"), OWNER_MOVE_CLAUDE)

        result = json.loads(self.run_driver(root, repo, env, "--max-rounds", "1").stdout)

        self.assertNotEqual(result["reason"], "stray_files")
        with open(os.path.join(repo, "lib", "helpers.py"), encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "def add(a, b):\n    return a - b\n")
        with open(os.path.join(repo, "app.py"), encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "from lib.helpers import add\n")

    def test_plan_outside_the_repo_exits_2(self):
        root, repo = self.make_repo()
        outside = os.path.join(root, "plan.md")
        write_text(outside, "# Plan\n")
        env = self.scripted_env(root, FAKE_FINDINGS="[]")

        proc = self.run_driver(root, repo, env, "--plan", outside)

        self.assertEqual(proc.returncode, 2)

    def test_model_comes_from_the_agent_file_and_review_model_overrides_it(self):
        root, _ = self.make_repo()
        agents_dir = os.path.join(root, "agents")
        write_text(os.path.join(agents_dir, "code-reviewer.md"), "---\nname: code-reviewer\nmodel: sonnet\n---\nBody\n")
        driver = driver_module()
        opts = {"agents_dir": agents_dir}
        self.assertEqual(driver.model_for_role("code-reviewer", opts), "sonnet")
        self.assertEqual(driver.model_for_role("code-reviewer", {**opts, "review_model": "opus"}), "opus")

    def test_rule_asks_hands_a_protected_file_ask_to_the_user_and_never_to_the_ruler(self):
        root, repo = self.make_repo()
        write_text(os.path.join(repo, "CLAUDE.md"), "# Rules\n")
        ask = graded({"file": "CLAUDE.md", "line": 1, "severity": "ask", "title": "Reword rule?", "detail": "?"})
        marker = os.path.join(root, "ruler-marker")
        env = self.scripted_env(root, FAKE_FINDINGS=json.dumps([ask]), RULER_MARKER=marker)
        fake = os.path.join(root, "bin", "claude")
        write_executable(fake, RULING_CLAUDE)

        paused = json.loads(self.run_driver(root, repo, env, "--rule-asks").stdout)

        self.assertEqual(paused["action"], "ask")
        self.assertEqual([item["file"] for item in paused["asks"]], ["CLAUDE.md"])
        self.assertFalse(os.path.exists(marker))

    def test_a_verdict_reply_missing_a_label_logs_a_missing_gap_and_a_needs_changes_run_row(self):
        root, repo = self.make_repo()
        ticket = os.path.join(repo, "docs", "plans", "T-1-thing", "00-ticket.md")
        write_text(ticket, "# T-1: Thing\n\n## Acceptance\n\n- First thing works\n- Second thing works\n")
        self.git(repo, "add", ".")
        self.git(repo, "commit", "-q", "-m", "ticket")
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a - b\n")
        verdict = {
            "rows": [
                {
                    "item": "Ticket #1: First thing works",
                    "verdict": "done",
                    "file": "app.py",
                    "line": 2,
                    "evidence": "app.py:2",
                }
            ]
        }
        row_env = row_files.install(root)
        env = self.scripted_env(root, FAKE_VERDICT=json.dumps(verdict), CLAUDE_TOOLKIT_TELEMETRY="1", **row_env)
        write_executable(os.path.join(root, "bin", "claude"), VERDICT_CLAUDE)
        receipt_repo.plant_receipt(repo)

        proc = self.run_driver(root, repo, env, "--criteria", os.path.dirname(ticket))

        result = json.loads(proc.stdout)
        criteria = result["criteria"]
        self.assertEqual(criteria["result"], "NEEDS CHANGES")
        self.assertIsNone(criteria["error"])
        self.assertEqual([row["item"] for row in criteria["gaps"]], ["Ticket #2"])
        self.assertEqual(criteria["gaps"][0]["evidence"], "not verdicted by plan-verifier")
        self.assertNotEqual(result["credit"], "recorded")
        rows = row_files.local_rows(row_env)
        run = [row for row in rows if row["_type"] == "review_run" and row["gate"] == "plan-verifier"]
        self.assertEqual([(row["result"], row["n_findings"]) for row in run], [("NEEDS CHANGES", 1)])
        self.assertEqual([row["class"] for row in rows if row["_type"] != "review_run"], ["plan-drift"])

    def run_criteria_driver(self, **fake_replies):
        """(process, logged rows) of one --criteria run on a two-criterion ticket."""
        root, repo = self.make_repo()
        ticket = os.path.join(repo, "docs", "plans", "T-1-thing", "00-ticket.md")
        write_text(ticket, "# T-1: Thing\n\n## Acceptance\n\n- First thing works\n")
        self.git(repo, "add", ".")
        self.git(repo, "commit", "-q", "-m", "ticket")
        write_text(os.path.join(repo, "app.py"), "def add(a, b):\n    return a - b\n")
        row_env = row_files.install(root)
        env = self.scripted_env(root, CLAUDE_TOOLKIT_TELEMETRY="1", **fake_replies, **row_env)
        write_executable(os.path.join(root, "bin", "claude"), VERDICT_CLAUDE)

        proc = self.run_driver(root, repo, env, "--criteria", os.path.dirname(ticket))

        rows = row_files.local_rows(row_env)
        return proc, [row for row in rows if row.get("gate") == "plan-verifier"]

    def test_a_malformed_verdict_reply_sets_the_criteria_error_and_logs_nothing(self):
        proc, verifier_run_rows = self.run_criteria_driver(FAKE_VERDICT='{"rows": []}')

        self.assertEqual(proc.returncode, 0, proc.stderr)
        criteria = json.loads(proc.stdout)["criteria"]
        self.assertTrue(criteria["error"])
        self.assertFalse(criteria["logged"])
        self.assertEqual(verifier_run_rows, [])

    def test_a_loop_that_ends_on_ask_skips_the_criteria_stage(self):
        ask = graded({"file": "app.py", "line": 1, "severity": "ask", "title": "Floats?", "detail": "?"})

        proc, verifier_run_rows = self.run_criteria_driver(FAKE_FINDINGS=json.dumps([ask]))

        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertEqual(result["action"], "ask")
        self.assertEqual(result["criteria"]["skipped"], "the loop ended ask")
        self.assertIsNone(result["criteria"]["error"])
        self.assertEqual(verifier_run_rows, [])


if __name__ == "__main__":
    unittest.main()
