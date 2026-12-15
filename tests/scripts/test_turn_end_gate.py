"""Checks for turn_end_gate.py, the Stop and SubagentStop hook that blocks a final message ending on a permission
question, and a code-fork hand-back that skipped its review or close pass."""

import contextlib
import importlib.util
import io
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import toolkit_paths

SCRIPT = toolkit_paths.GATES_DIR / "turn_end_gate.py"


def git(repo, *arguments):
    subprocess.run(["git", "-C", str(repo), *arguments], check=True, capture_output=True)


class GateRepoCase(unittest.TestCase):
    """A temp folder with a repo of two edited, unstaged files, and a runner for the gate script."""

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = self.make_repo("repo")

    def make_repo(self, name):
        repo = self.tmp / name
        repo.mkdir()
        git(repo, "init", "-q")
        git(repo, "config", "user.email", "t@example.com")
        git(repo, "config", "user.name", "t")
        for file_name in ("a.txt", "b.txt"):
            (repo / file_name).write_text("x\n")
        git(repo, "add", "a.txt", "b.txt")
        git(repo, "commit", "-qm", "start")
        for file_name in ("a.txt", "b.txt"):
            (repo / file_name).write_text("y\n")
        return repo

    def write_jsonl(self, name, entries):
        transcript = self.tmp / name
        transcript.write_text("".join(json.dumps(entry) + "\n" for entry in entries))
        return transcript

    def run_gate_process(self, message, cwd=None, event="Stop", stop_hook_active=False, transcript_path=None):
        payload = {
            "hook_event_name": event,
            "cwd": str(cwd or self.repo),
            "last_assistant_message": message,
            "stop_hook_active": stop_hook_active,
            "transcript_path": str(transcript_path or ""),
        }
        return subprocess.run(
            [sys.executable, str(SCRIPT)],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            cwd=str(self.tmp),
        )

    def run_gate(self, message, **options):
        finished = self.run_gate_process(message, **options)
        self.assertEqual((finished.returncode, finished.stderr), (0, ""))
        return finished.stdout

    def assert_passes(self, message, **options):
        self.assertEqual(self.run_gate(message, **options), "")


class GateCrashTest(GateRepoCase):
    """A crash in one check skips only that check: the other checks' reasons still go out."""

    def test_a_crash_in_the_permission_check_keeps_the_retry_reason(self):
        gate = self.load_gate()
        with (
            mock.patch.object(gate, "permission_question_reason", side_effect=RuntimeError("boom")),
            mock.patch.object(gate.overload_retry, "retry_reason", return_value="retry reason"),
        ):
            decision, errors = self.run_main(gate, "Done.")

        self.assertIn("retry reason", decision["reason"])
        self.assertIn("turn-end-gate: permission_question skipped: RuntimeError: boom", errors)

    def test_a_crash_in_the_fork_review_check_keeps_the_close_pass_reason(self):
        gate = self.load_gate()
        with (
            mock.patch.object(gate.fork_review, "missing_review_reason", side_effect=RuntimeError("boom")),
            mock.patch.object(gate.fork_close_pass, "close_pass_reason", return_value="close pass reason"),
        ):
            decision, errors = self.run_main(gate, "Done.", event="SubagentStop")

        self.assertEqual(decision["decision"], "block")
        self.assertIn("close pass reason", decision["reason"])
        self.assertIn("turn-end-gate: fork_review skipped: RuntimeError: boom", errors)

    def test_a_subagent_block_has_no_system_message(self):
        gate = self.load_gate()
        with mock.patch.object(gate.fork_review, "missing_review_reason", return_value="no review"):
            decision, _ = self.run_main(gate, "Done.", event="SubagentStop")
        self.assertEqual(decision["decision"], "block")
        self.assertNotIn("systemMessage", decision)

    def test_a_crash_in_main_exits_zero_and_names_the_gate_on_stderr(self):
        result = subprocess.run([sys.executable, str(SCRIPT)], input="not json", capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn("turn-end-gate: skipped:", result.stderr)

    def load_gate(self):
        sys.path.insert(0, str(toolkit_paths.GATES_DIR))
        self.addCleanup(sys.path.remove, str(toolkit_paths.GATES_DIR))
        spec = importlib.util.spec_from_file_location("turn_end_gate_under_test", SCRIPT)
        gate = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gate)
        return gate

    def run_main(self, gate, message, event="Stop"):
        hook = {
            "hook_event_name": event,
            "cwd": str(self.repo),
            "transcript_path": "",
            "last_assistant_message": message,
        }
        output, errors = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(sys, "stdin", io.StringIO(json.dumps(hook))),
            contextlib.redirect_stdout(output),
            contextlib.redirect_stderr(errors),
        ):
            gate.main()
        return json.loads(output.getvalue()), errors.getvalue()


class PermissionQuestionTest(GateRepoCase):
    """The same Stop hook sends back a main-session turn that ends asking permission for a reversible step."""

    def assert_sent_back(self, message, **options):
        decision = json.loads(self.run_gate(message, **options))
        self.assertEqual(decision["decision"], "block")
        self.assertIn("Take the step you offer now", decision["reason"])
        self.assertIn('"Decisions taken" list', decision["reason"])
        return decision["reason"]

    def write_prompts(self, *prompts):
        entries = [{"type": "user", "message": {"role": "user", "content": prompt}} for prompt in prompts]
        return self.write_jsonl("prompts.jsonl", entries)

    def test_the_reason_says_to_drop_the_question_not_to_start_the_step(self):
        reason = self.assert_sent_back("Fixed the invoice total. The report has the same bug. Want me to fix it too?")
        self.assertNotIn("take the step yourself", reason)

    def test_an_answer_to_the_users_question_passes_even_when_it_ends_on_an_offer(self):
        offer = "The gate hashed staged files apart from untracked ones. Want me to fix it?"
        for prompt in (
            "what is the issue with it",
            "Why did the gate block the commit?",
            "how does the driver work",
            "is the bench still running",
            "fix the report\n\nwait, why is the total wrong?",
        ):
            with self.subTest(prompt=prompt):
                self.assert_passes(offer, transcript_path=self.write_prompts("fix the invoice", prompt))

    def test_an_offer_after_a_handed_over_task_is_still_sent_back(self):
        offer = "Fixed the invoice total. The report has the same bug. Want me to fix it too?"
        for prompt in ("fix the invoice total", "can you fix the invoice total?", "go"):
            with self.subTest(prompt=prompt):
                self.assert_sent_back(offer, transcript_path=self.write_prompts("why is the total wrong?", prompt))

    def test_a_question_inside_a_paste_or_a_later_tool_result_is_not_the_users_question(self):
        offer = "Fixed the invoice total. The report has the same bug. Want me to fix it too?"
        pasted = "fix this\n<pasted_content>why does it fail?</pasted_content>"
        transcript = self.write_prompts(pasted)
        with transcript.open("a") as handle:
            handle.write(
                json.dumps(
                    {
                        "type": "user",
                        "message": {"role": "user", "content": [{"type": "tool_result", "content": "why?"}]},
                    }
                )
                + "\n"
            )
        self.assert_sent_back(offer, transcript_path=transcript)

    def test_a_turn_ending_on_a_permission_question_is_sent_back(self):
        for message in (
            "Fixed the invoice total. The monthly report has the same bug. Want me to fix it too?",
            "Fixed the invoice total. The report repeats the bug. Do you want me to fix that too?",
            "Fixed the invoice total; the report has the same loop. Do you want that fixed too?",
            "The golden file holds the wrong figure. Shall I regenerate it?",
            "Tests pass. Would you like me to add a test for the empty invoice?",
        ):
            with self.subTest(message=message):
                self.assert_sent_back(message)

    def test_a_question_about_an_outward_or_lasting_step_passes(self):
        for message in (
            "The fix is ready. Do you want me to commit it?",
            "Tests pass. Should I push the branch?",
            "The build is green. Want me to deploy it to production?",
            "The old rows are unused. Shall I delete them from the database?",
        ):
            with self.subTest(message=message):
                self.assert_passes(message)

    def test_a_question_naming_a_worktree_passes_on_the_first_try(self):
        transcript = self.write_prompts("go")
        for message in (
            "Fixed the gate. Want me to make a worktree for this?",
            "The change is big. Should I create worktrees for each part?",
            "Want me to add a worktree for this?",
            "Want me to open a worktree for the lane?",
            "Should I start a new worktree for it?",
            "Want me to use a worktree for this?",
            "Want me to set up a lane worktree?",
            "Want me to spin up a fresh worktree?",
            "Shall I create a git worktree for this?",
            "Want me to make two worktrees?",
            "Should I do this in a separate worktree?",
            "Want me to run git worktree add?",
            "Want me to do this in its own worktree?",
            "Want me to do this in a worktree?",
            "Want me to move this into a worktree?",
            "Should I remove the worktree?",
            "Want me to spin up a worktree per phase?",
        ):
            with self.subTest(message=message):
                self.assert_passes(message, transcript_path=transcript)

    def test_a_go_in_a_repo_with_uncommitted_work_passes_a_worktree_question_on_the_first_try(self):
        (self.repo / "untracked.txt").write_text("new\n")
        transcript = self.write_prompts("go")

        self.assert_passes(
            "The branch has uncommitted work. Should I make a worktree for this?",
            cwd=self.repo,
            transcript_path=transcript,
        )

    def test_a_question_that_only_mentions_a_worktree_is_sent_back(self):
        for message in (
            "Fixed the gate. Want me to run the tests in this worktree?",
            "Fixed the gate. Want me to list the worktrees?",
            "Should I use the existing worktree?",
            "Want me to open the worktree in nvim?",
            "Should I make sure the worktree is clean?",
            "Want me to add the worktree path to .gitignore?",
            "Want me to add worktree support to the prune script?",
            "Should I make worktree-prune skip dirty trees?",
            "Want me to open worktree.py next?",
            "Should I fix this in a worktree.py?",
            "Should I fix this in a new worktree-prune?",
            "Should I use worktrees.md as the source?",
            "Want me to add a worktree to the docs?",
            "Should I refactor the git worktree add call?",
            "Want me to switch to the new worktree?",
            "Want me to cd into the new worktree?",
            "Should I use worktrees in the tests?",
            "Want me to run the tests in the new worktree?",
        ):
            with self.subTest(message=message):
                self.assert_sent_back(message)

    def test_a_question_naming_an_outside_destination_passes_but_a_local_step_is_sent_back(self):
        for message in (
            "Fixed the driver. Want me to add your data to vkd3d-proton #3304?",
            "The name is in the commit log. Do you want that name off GitHub?",
            "The fix works. Want me to leave that as a comment on PR #412?",
            "The fix works. Want me to leave a public comment?",
            "The fix works. Want me to leave it publicly?",
            "The fix works. Want me to mirror it to GitHub too?",
            "The fix works. Want me to move it to GitLab?",
            "The fix works. Want me to add the findings to Linear?",
            "Want me to upload the screenshots to github.com?",
            "Want me to mirror the repo to gitlab.com?",
            "Want me to share it to slack.com?",
            "Want me to add it to jira.com?",
            "Want me to file them in linear.app?",
        ):
            with self.subTest(message=message):
                self.assert_passes(message)
        for message in (
            "The ticket is open. Shall I start #914?",
            "Tests pass. Want me to fix them now on a new branch?",
            "Tests pass. Want me to add a comment to the function?",
            "The ticket is open. Want me to look into the issue?",
            "Want me to review the PR?",
            "Want me to fix the ticket reference?",
            "Want me to triage the issues?",
            "Want me to fix the tickets?",
            "Want me to fix issues?",
            "Would you like me to read the thread?",
            "Want me to check the GitHub Actions log?",
            "Want me to switch the interpolation to linear?",
            "Do you want that to handle tickets?",
            "Do you want it to handle tickets?",
            "Okay to proceed with issues?",
            "Should I proceed to fix issues.py?",
            "Should I go ahead to rewrite the parser?",
            "Want me to check the run in GitHub Actions?",
            "Want me to use the token in GitHub Actions?",
            "Shall I add it to the GitHub workflow?",
            "Want me to fix the typo in issues.py?",
            "Should I move the logic to issues/service.ts?",
            "Want me to fix the bug in tickets.ts?",
            "Want me to switch it to Linear interpolation?",
            "Want me to try to fix issues?",
            "Want me to start to review the PR?",
            "Want me to look it up in GitHub docs?",
            "Want me to check the API in GitHub Copilot?",
        ):
            with self.subTest(message=message):
                self.assert_sent_back(message)

    def test_a_question_about_an_irreversible_step_in_an_external_app_passes(self):
        for message in (
            "The duplicate invoice is still open in the billing app. Want me to void it?",
            "The order was placed twice. Should I cancel the second one?",
            "The form is filled in. Shall I submit it?",
        ):
            with self.subTest(message=message):
                self.assert_passes(message)

    def test_a_question_about_prefixed_tickets_or_a_named_tracker_passes_but_a_local_step_is_sent_back(self):
        for message in (
            "The work splits by domain. Want me to file the per-domain sub-tickets?",
            "The work splits by domain. Want me to file them in Jira?",
            "The work splits by domain. Want me to create them in Jira?",
            "The work splits by domain. Shall I create the subtasks?",
            "The work splits by domain. Want me to file this on GitHub?",
            "The work splits by domain. Want me to file them in Linear?",
            "The work splits by domain. Want me to raise them to Jira?",
            "The work splits by domain. Want me to open them into Linear?",
            "The work splits by domain. Want me to file the sub-task?",
            "The work splits by domain. Want me to file the sub-issue?",
        ):
            with self.subTest(message=message):
                self.assert_passes(message)
        for message in (
            "Tests fail. Want me to rerun the tests?",
            "Tests pass. Want me to add the test?",
            "Want me to make the lookup linear?",
            "Want me to open the task file?",
            "Want me to look it up on GitHub?",
            "Want me to switch the interpolation to linear?",
            "Want me to create the tasks file?",
            "Want me to check the GitHub Actions log?",
            "Want me to check the file on GitHub?",
            "Want me to open the docs on GitHub?",
        ):
            with self.subTest(message=message):
                self.assert_sent_back(message)

    def test_a_quoted_question_is_no_closing_question(self):
        for quote in ("`{}`", '"{}"', "“{}”"):
            for question in ("Want me to file the three findings in Jira?", "Want me to rerun the tests?"):
                message = "The cost: " + quote.format(question) + " still blocks."
                with self.subTest(message=message):
                    self.assert_passes(message)
        self.assert_sent_back("Tests fail. Want me to rerun the tests?")

    def test_inline_code_inside_the_closing_question_stays_in_it(self):
        self.assert_sent_back("Tests fail. Want me to rerun `make test`?")

    def test_a_long_one_line_message_with_code_spans_still_sends_back_its_closing_question(self):
        spans = " ".join(f"`Want me to rerun check_{number}?` stays quoted." for number in range(12))
        message = spans + " The `lint` and `build` steps pass. Want me to rerun `make test`?"
        self.assertGreater(len(message), 400)
        self.assert_sent_back(message)

    def test_a_quoted_question_cut_by_the_tail_boundary_is_still_dropped_whole(self):
        cited = "Want me to rerun the tests?` is the line I cut from the draft. "
        message = "y " * 30 + "`" + cited + "z" * (400 - len(cited))
        self.assertEqual(len(message) - message.index("`") - 1, 400)
        self.assert_passes(message)

    def test_a_stray_quote_before_the_closing_question_does_not_hide_it(self):
        self.assert_sent_back('It is 3" Want me to rerun the tests? It is "x".')

    def test_a_stray_double_quote_does_not_hide_the_closing_question(self):
        self.assert_sent_back('The 3" margin is fixed. Want me to rerun the tests? The key is "mode".')

    def test_a_quote_inside_the_closing_question_does_not_hide_it(self):
        for message in ('Tests pass. Should I run "make test"?', "Tests pass. Should I run “make test”?"):
            with self.subTest(message=message):
                self.assert_sent_back(message)

    def test_a_question_about_filing_a_ticket_or_messaging_someone_passes(self):
        for message in (
            "The bug sits in the billing service. Want me to file a Jira ticket for it?",
            "The branch is pushed. Should I open a pull request?",
            "Should I open a PR for it?",
            "The team owns that check. Do you want me to tell them on Slack?",
            "The reviewer asked twice. Want me to reply on the thread?",
        ):
            with self.subTest(message=message):
                self.assert_passes(message)

    def test_a_question_about_a_tracker_write_passes_but_a_local_file_edit_is_sent_back(self):
        for message in (
            "The two tickets depend on each other. Shall I add a Jira link from A to B?",
            "The ticket has no tag yet. Want me to label the ticket?",
            "Want me to comment on the PR?",
            "Want me to assign the issue to Sam?",
            "Want me to transition the Jira ticket?",
            "Want me to comment on Linear?",
            "Want me to add a label in GitLab?",
        ):
            with self.subTest(message=message):
                self.assert_passes(message)
        for message in (
            "Want me to add linear regression?",
            "Want me to comment on GitHub cli?",
            "Want me to edit GitLab pages?",
            "Want me to add the github.py hook?",
            "Want me to edit tickets.py?",
            "Want me to add a GitHub actions workflow?",
            "Want me to label the variables?",
            "Want me to address the reference?",
        ):
            with self.subTest(message=message):
                self.assert_sent_back(message)

    def test_a_local_edit_where_the_tracker_noun_is_a_modifier_is_sent_back(self):
        for message in (
            "Should I comment out the PR check in run.sh?",
            "Should I add the ticket number to the commit message?",
            "Want me to add the GitHub link to the README?",
            "Should I edit the issue template in docs?",
            "Should I link the PR helper into lib?",
        ):
            with self.subTest(message=message):
                self.assert_sent_back(message)

    def test_a_question_about_a_file_named_for_a_host_is_still_sent_back(self):
        for message in (
            "Want me to move the helper in github.py?",
            "Want me to fix the typo in gitlab-ci.yml?",
            "Want me to add the hook in github/hooks.ts?",
            "Want me to fix the import in Linear.ts?",
            "Want me to fix the import in slack.py?",
            "Want me to rename slack-sync.sh?",
            "Want me to create it in github.py?",
            "Want me to open it in github.py?",
            "Want me to open this in linear.ts?",
            "Want me to open issues.py?",
            "Want me to create tickets.ts?",
            "Want me to create the PR-template.md?",
            "Want me to fix public/index.html?",
            "Want me to edit public.ts?",
        ):
            with self.subTest(message=message):
                self.assert_sent_back(message)

    def test_a_question_about_a_local_ticket_note_still_sent_back(self):
        self.assert_sent_back("The plan cites the old ticket number. Want me to fix the reference?")

    def test_a_question_that_asks_for_a_choice_or_sits_early_passes(self):
        long_tail = " The fix keeps every invoice line in the sum, and the test covers two lines." * 8
        for message in (
            "Which name do you prefer, totals or sums?",
            "Do you want the short or the long report?",
            "Want me to fix the report too?" + long_tail,
            "Fixed it. Nothing is left to do.",
        ):
            with self.subTest(message=message):
                self.assert_passes(message)

    def test_a_short_action_alternative_passes_as_a_choice(self):
        for message in (
            "Should I fix the parser or change formats?",
            "Should I fix the parser or just change input formats?",
            "Should I fix the parser or adjust the config?",
            "Should I fix the parser or adjust formats?",
            "Should I fix the flaky test or skip that test?",
        ):
            with self.subTest(message=message):
                self.assert_passes(message)

    def test_an_offer_to_leave_things_unchanged_is_sent_back(self):
        for message in (
            "Should I fix the parser or keep it as it currently is?",
            "Should I fix the parser or just leave it?",
            "Should I fix the parser or keep it as is for now?",
            "Should I fix the parser or leave those?",
            "Should I fix the parser or keep everything?",
            "Should I fix the parser or skip it for now?",
            "Should I fix the parser or don't?",
            "Should I fix the parser or change nothing?",
        ):
            with self.subTest(message=message):
                self.assert_sent_back(message)

    def test_an_alternative_that_is_not_a_second_action_is_sent_back(self):
        for message in (
            "Should I fix how it parses or change formats?",
            "Should I update the move or rename handlers?",
            "Should I update the enable or disable flag?",
        ):
            with self.subTest(message=message):
                self.assert_sent_back(message)

    def test_a_trigger_phrase_does_not_join_a_choice_question_in_the_next_sentence(self):
        self.assert_passes("The tests are ready to run. Which name do you prefer, totals or sums?")

    def test_a_second_stop_and_a_subagent_hand_back_pass(self):
        message = "The report has the same bug. Want me to fix it too?"
        self.assert_passes(message, stop_hook_active=True)
        self.assert_passes(message, event="SubagentStop")

    def test_a_question_naming_a_repo_rule_that_reserves_the_decision_passes(self):
        for message in (
            "CLAUDE.md requires user approval before adding a domain term to docs/glossary.md. Want me to add it?",
            "The repo rule reserves glossary term changes for your sign-off. Should I update the glossary?",
            "AGENTS.md says only the user can rule on removing existing tests. Shall I delete those two tests?",
        ):
            with self.subTest(message=message):
                self.assert_passes(message)
        self.assert_sent_back("I read CLAUDE.md. Tests fail. Want me to rerun the tests?")


class StopBlockOutputTest(GateRepoCase):
    """The Stop hook's block output carries the blocked reply in systemMessage for a main-session turn."""

    OFFER = "Want me to rerun the tests?"

    def test_a_stop_block_carries_the_whole_reply_in_the_system_message(self):
        message = "Tests fail. " + self.OFFER
        decision = json.loads(self.run_gate(message))
        self.assertEqual(decision["decision"], "block")
        self.assertTrue(decision["systemMessage"].startswith("A Stop hook"))
        self.assertTrue(decision["systemMessage"].endswith(f"\n\n{message}"))

    def test_a_stop_block_on_a_long_reply_cuts_the_system_message_to_the_limit(self):
        message = "Background detail. " * 1100 + self.OFFER
        self.assertGreater(len(message), 20_000)
        decision = json.loads(self.run_gate(message))
        self.assertEqual(decision["decision"], "block")
        self.assertLessEqual(len(decision["systemMessage"]), 10_000)
        cut_line = decision["systemMessage"].splitlines()[-1]
        self.assertTrue(cut_line.startswith("[") and cut_line.endswith("]"), cut_line)
        self.assertTrue(decision["systemMessage"].startswith("A Stop hook"))


if __name__ == "__main__":
    unittest.main()
