import pathlib
import sys
import unittest

import toolkit_paths

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
import verifier_rows
from verifier_rows_fixture import COMMENTED_TICKET, CRITERIA, SPEC, TICKET, RowsBase, done_row

MOVED_PLAN = """# Plan

## Phase Status

- [ ] Phase 1: Local work (risk: low)
- [-] Phase 2: Mac runs (risk: high) — moved to LED-16, per the user 2026-10-20

## Phase 1: Local work

#### Manual Verification (human-only):

- [ ] human-only: kept item

## Phase 2: Mac runs — moved to LED-16

#### Manual Verification (human-only):

- [ ] human-only: Mac item
- [ ] human-only: second Mac item
- [x] human-only: done Mac item

## Plan Deviations

- 2026-10-20: Phase 2 moves to LED-16.
"""

REQUIREMENTS_TICKET = """# LED-9: Thing

## Requirements

- Requirement alpha
- Requirement beta

## Acceptance Criteria

- Criterion gamma
"""


class ResolveInputsTest(RowsBase):
    def test_several_task_dirs_ask_which(self):
        self.task_dir("LED-9-one")
        self.task_dir("LED-9-two", ticket=TICKET + "\n")

        with self.assertRaises(verifier_rows.CriteriaError) as caught:
            verifier_rows.resolve_inputs(self.repo, "LED-9")

        self.assertIn("ask which", str(caught.exception))
        self.assertIn("LED-9-one", str(caught.exception))
        self.assertIn("LED-9-two", str(caught.exception))

    def test_no_plan_names_the_issue_and_the_jira_steps_for_the_ticket_file(self):
        with self.assertRaises(verifier_rows.CriteriaError) as caught:
            verifier_rows.resolve_inputs(self.repo, "LED-77")

        message = str(caught.exception)
        self.assertIn("queue_ticket.py", message)
        self.assertIn("<issue>...", message)
        self.assertIn("00-ticket.md", message)
        self.assertIn("jira-ticket.md", message)

    def test_ticket_labels_ids_and_ticket_lines_come_from_the_ticket_and_the_criteria_file(self):
        self.task_dir()

        found = self.inputs()

        self.assertEqual(found.labels, ["Ticket #1", "Ticket #2", "Ticket #3"])
        self.assertEqual(found.ids, ["AC1", "AC2", "AC3"])
        self.assertEqual(
            found.ticket_lines[1],
            "Ticket #2: Second thing wraps onto a second line nested detail is not its own criterion",
        )
        self.assertEqual(found.plan_rel, "docs/plans/LED-9-thing/spec.md")
        self.assertEqual(found.manual_count, 3)

    def test_a_ticket_row_covers_the_criteria_file_id_used_as_ticket_fallback(self):
        ticket = "# T-1: Thing\n\n## Work\n\nDo the thing.\n"
        criteria = "# Acceptance Criteria\n\n- **AC1** \u2014 Do the thing.\n- **AC2** \u2014 Check the thing.\n"
        self.task_dir(ticket=ticket, spec=None, criteria=criteria)

        rows, _ = verifier_rows.checked_rows(self.reply([done_row("_Ticket AC1_")]), self.inputs(), None)

        self.assertEqual(["AC2"], [row["item"] for row in rows if verifier_rows.is_gap(row)])

    def test_ticket_rows_do_not_verdict_separate_criteria_file_ids(self):
        ticket = "# T-1: Thing\n\n## Acceptance\n\n- First thing.\n"
        criteria = "# Acceptance Criteria\n\n- **AC1** \u2014 Separate requirement.\n"
        self.task_dir(ticket=ticket, spec=None, criteria=criteria)
        reply = self.reply([done_row("Ticket #1"), done_row("Ticket **AC1**", "First thing")])

        rows, _ = verifier_rows.checked_rows(reply, self.inputs(), None)

        self.assertEqual(["AC1"], [row["item"] for row in rows if verifier_rows.is_gap(row)])

    def test_ticket_comments_do_not_become_required_labels(self):
        self.task_dir(ticket=COMMENTED_TICKET, spec=None, criteria=None)

        found = self.inputs()

        self.assertEqual(found.labels, ["Ticket #1", "Ticket #2", "Ticket #3"])

    def test_a_second_criteria_section_is_part_of_the_labels(self):
        self.task_dir(ticket=REQUIREMENTS_TICKET, spec=None, criteria=None)

        found = self.inputs()

        self.assertEqual(found.ticket_lines[2], "Ticket #3: Criterion gamma")

    def test_a_ticket_with_no_plan_resolves_with_no_plan(self):
        self.task_dir(spec=None, criteria=None)

        found = self.inputs()

        self.assertIsNone(found.plan)
        self.assertEqual(found.ids, [])
        self.assertEqual(found.plan_rel, "docs/plans/LED-9-thing/00-ticket.md")

    def test_a_ticket_with_no_criteria_heading_stops(self):
        self.task_dir(ticket="# LED-9: Thing\n\n## Work\n\n- do it\n", spec=None, criteria=None)

        with self.assertRaises(verifier_rows.CriteriaError):
            self.inputs()


class PlanOnlyTest(RowsBase):
    PLAN_REL = "docs/plans/x/plan.md"

    def plan_folder(self, criteria=CRITERIA):
        self.write(self.PLAN_REL, SPEC)
        if criteria is not None:
            self.write("docs/plans/x/acceptance-criteria.md", criteria)
        self.commit_all("plan folder")

    def assert_plan_only(self, found):
        self.assertEqual(found.mode, "plan-only")
        self.assertIsNone(found.ticket)
        self.assertEqual(found.labels, ["AC1", "AC2", "AC3"])
        self.assertEqual(len(found.ids), 3)
        self.assertEqual(found.owner["owner"], "plan")
        self.assertEqual(found.plan_rel, self.PLAN_REL)

    def test_the_plan_md_path_resolves_to_its_folder_with_no_ticket(self):
        self.plan_folder()

        self.assert_plan_only(self.inputs(self.PLAN_REL))

    def test_the_folder_resolves_with_no_ticket(self):
        self.plan_folder()

        self.assert_plan_only(self.inputs("docs/plans/x"))

    def test_a_folder_with_spec_and_plan_md_uses_plan_md(self):
        self.plan_folder()
        self.write("docs/plans/x/spec.md", SPEC)
        self.commit_all("spec too")

        self.assert_plan_only(self.inputs("docs/plans/x"))

    def test_a_ticket_beside_plan_md_makes_plan_md_the_plan(self):
        self.write("docs/plans/x/00-ticket.md", TICKET)
        self.plan_folder()

        found = self.inputs("docs/plans/x")

        self.assertEqual(found.plan_rel, self.PLAN_REL)
        self.assertEqual(found.labels[:3], ["Ticket #1", "Ticket #2", "Ticket #3"])

    def test_criteria_with_only_a_manual_only_section_stop(self):
        self.plan_folder(criteria="# Acceptance Criteria\n\n## Manual only\n\n- **AC1** — needs a real machine.\n")

        with self.assertRaises(verifier_rows.CriteriaError) as caught:
            self.inputs("docs/plans/x")

        self.assertIn("holds no AC outside its manual-only section", str(caught.exception))

    def test_a_folder_with_no_criteria_file_names_what_is_missing(self):
        self.plan_folder(criteria=None)

        with self.assertRaises(verifier_rows.CriteriaError) as caught:
            self.inputs("docs/plans/x")

        self.assertIn("missing for a plan-only run", str(caught.exception))


class QueueTicketCriteriaTest(RowsBase):
    """The criteria reader on a plain ticket with no queue frontmatter."""

    def ticket_lines(self, done_when):
        self.task_dir(ticket=f"# T\n\n## Done when\n\n{done_when}", spec=None, criteria=None)
        return self.inputs().ticket_lines

    def test_a_bullet_wrapped_over_two_lines_is_one_criterion(self):
        self.assertEqual(
            ["Ticket #1: First thing wraps here", "Ticket #2: Second"],
            self.ticket_lines("- First thing\n  wraps here\n- Second\n"),
        )

    def test_a_nested_bullet_folds_into_its_parent(self):
        self.assertEqual(
            ["Ticket #1: First thing nested detail", "Ticket #2: Second"],
            self.ticket_lines("- First thing\n  - nested detail\n- Second\n"),
        )

    def test_the_next_heading_ends_the_done_when_section(self):
        self.assertEqual(
            ["Ticket #1: First thing"], self.ticket_lines("- First thing\n\n## Notes\n\n- not a criterion\n")
        )

    def test_one_prose_paragraph_is_one_criterion(self):
        self.assertEqual(["Ticket #1: The thing works end to end."], self.ticket_lines("The thing works end to end.\n"))

    def test_two_paragraphs_are_two_criteria(self):
        self.assertEqual(
            ["Ticket #1: First thing wraps.", "Ticket #2: Second thing."],
            self.ticket_lines("First thing\nwraps.\n\nSecond thing.\n"),
        )

    def test_crlf_line_ends_read_the_same_criteria(self):
        self.assertEqual(
            ["Ticket #1: First thing wraps.", "Ticket #2: Second thing."],
            self.ticket_lines("First thing\nwraps.\n\nSecond thing.\n".replace("\n", "\r\n")),
        )

    def test_crlf_line_ends_leave_no_carriage_return_on_bulleted_criteria(self):
        self.assertEqual(
            ["Ticket #1: First thing", "Ticket #2: Second thing", "Ticket #3: Third thing"],
            self.ticket_lines("- First thing\r\n- Second thing\r\n- Third thing\r\n"),
        )

    def test_an_empty_done_when_does_not_pass_with_zero_criteria(self):
        self.task_dir(ticket="# T\n\n## Done when\n\n", spec=None, criteria=None)

        with self.assertRaises(verifier_rows.CriteriaError) as caught:
            self.inputs()

        self.assertIn("has no criteria", str(caught.exception))

    def test_prose_before_bullets_stops_naming_the_line(self):
        self.task_dir(ticket="# T\n\n## Done when\n\nLead-in sentence:\n\n- First thing\n", spec=None, criteria=None)

        with self.assertRaises(verifier_rows.CriteriaError) as caught:
            self.inputs()

        self.assertIn("00-ticket.md:5:", str(caught.exception))
        self.assertIn("prose in the criteria section is not a list item", str(caught.exception))

    def test_a_fenced_block_in_a_prose_done_when_stops(self):
        self.task_dir(ticket="# T\n\n## Done when\n\nProse.\n\n```\ncode\n```\n", spec=None, criteria=None)

        with self.assertRaises(verifier_rows.CriteriaError) as caught:
            self.inputs()

        self.assertIn("fenced block in a prose criteria section", str(caught.exception))

    def test_a_tilde_fenced_block_in_a_prose_done_when_stops(self):
        self.task_dir(ticket="# T\n\n## Done when\n\nProse.\n\n~~~\nfoo\n\nbar\n~~~\n", spec=None, criteria=None)

        with self.assertRaises(verifier_rows.CriteriaError) as caught:
            self.inputs()

        self.assertIn("fenced block in a prose criteria section", str(caught.exception))

    def test_the_first_heading_with_items_wins_when_the_earlier_one_is_empty(self):
        text = "# T\n\n## Done when\n\n\n## Acceptance Criteria\n\n- From acceptance\n"
        self.task_dir(ticket=text, spec=None, criteria=None)

        self.assertEqual(["Ticket #1: From acceptance"], self.inputs().ticket_lines)

    def test_the_heading_matches_in_any_case(self):
        for heading in ("## Done When", "## DONE WHEN", "### done when:"):
            with self.subTest(heading=heading):
                self.task_dir(ticket=f"# T\n\n{heading}\n\n- one\n- two\n- three\n", spec=None, criteria=None)

                self.assertEqual(3, len(self.inputs().ticket_lines))

    def test_a_paragraph_wrapped_over_three_lines_is_joined_by_one_space_per_line_break(self):
        self.assertEqual(
            ["Ticket #1: The thing works   end to end."], self.ticket_lines("The thing\nworks   end\n  to end.\n")
        )

    def test_prose_after_bullets_stops_naming_the_line(self):
        text = "# T\n\n## Done when\n\n- First thing\n\nA ruling narrowed this.\n"
        self.task_dir(ticket=text, spec=None, criteria=None)

        with self.assertRaises(verifier_rows.CriteriaError) as caught:
            self.inputs()

        self.assertIn("00-ticket.md:7:", str(caught.exception))
        self.assertIn("A ruling narrowed this.", str(caught.exception))

    def test_prose_under_acceptance_criteria_still_stops(self):
        self.task_dir(ticket="# T\n\n## Acceptance Criteria\n\nPlain prose.\n", spec=None, criteria=None)

        with self.assertRaises(verifier_rows.CriteriaError) as caught:
            self.inputs()

        self.assertIn("prose in the criteria section is not a list item", str(caught.exception))

    def test_acceptance_criteria_and_done_when_at_one_level_are_both_read(self):
        text = "# T\n\n## Done when\n\n- From done when\n\n## Acceptance Criteria\n\n- From acceptance\n"
        self.task_dir(ticket=text, spec=None, criteria=None)

        self.assertEqual(["Ticket #1: From done when", "Ticket #2: From acceptance"], self.inputs().ticket_lines)

    def test_a_done_when_with_no_frontmatter_is_owned_by_the_user(self):
        self.task_dir(ticket="# T\n\n## Done when\n\n- one\n", spec=None, criteria=None)

        self.assertEqual("user", self.inputs().owner["owner"])


class VerifierPromptTest(RowsBase):
    def test_the_run_rules_keep_the_default_tmpdir_and_name_the_output_dir(self):
        self.task_dir()
        found = self.inputs()

        prompt = verifier_rows.verifier_prompt(found, str(self.repo), "abc123", self.base)

        self.assertIn("keep the default TMPDIR", prompt)
        self.assertIn("never set TMPDIR", prompt)
        self.assertNotIn("Never write it to /tmp", prompt)
        output_dir = pathlib.Path(self.git("rev-parse", "--absolute-git-dir").strip()) / "verify-output"
        self.assertIn(str(output_dir), prompt)
        self.assertTrue(output_dir.is_dir())

    def test_the_prompt_lists_the_criteria_the_diff_scope_and_the_owner(self):
        self.task_dir(ticket=COMMENTED_TICKET)
        found = self.inputs()

        prompt = verifier_rows.verifier_prompt(found, str(self.repo), "abc123", self.base)

        self.assertIn(f"diff scope: base {self.base}", prompt)
        self.assertIn("Ticket #3: Third thing", prompt)
        self.assertNotIn("Comment #1", prompt)
        self.assertIn(f"criteria owner: {found.owner['owner']}", prompt)

    def test_the_prompt_lists_the_criteria_file_ids_no_ticket_line_names(self):
        self.task_dir()
        found = self.inputs()
        found.labels.append("AC2")

        prompt = verifier_rows.verifier_prompt(found, str(self.repo), "abc123", self.base)

        self.assertIn(f"criteria file ids: AC1, AC3 ({found.criteria_path})", prompt)

    def test_the_output_dir_is_emptied_by_the_next_prompt(self):
        self.task_dir()
        found = self.inputs()
        verifier_rows.verifier_prompt(found, str(self.repo), "abc123", self.base)
        leftover = pathlib.Path(self.git("rev-parse", "--absolute-git-dir").strip()) / "verify-output" / "old.log"
        leftover.write_text("old")

        verifier_rows.verifier_prompt(found, str(self.repo), "abc123", self.base)

        self.assertFalse(leftover.exists())

    def test_the_gate_variables_the_plan_commands_start_with_reach_the_prompt(self):
        spec = SPEC + (
            "\n## Phase 1: Work\n\n#### Automated Verification:\n\n"
            "- [ ] **Test-verified**: passes - `LEDGER_EDIT_WATCH_PY=/x/edit_watch.py cargo test`\n"
        )
        self.task_dir(spec=spec)

        prompt = verifier_rows.verifier_prompt(self.inputs(), str(self.repo), "abc123", self.base)

        self.assertIn("LEDGER_EDIT_WATCH_PY=/x/edit_watch.py", prompt)


class ChecklistTest(RowsBase):
    def test_a_ticket_edited_after_resolving_reaches_the_checklist(self):
        self.task_dir()
        found = self.inputs()
        self.write("docs/plans/LED-9-thing/00-ticket.md", TICKET.replace("- Third thing", "- Third thing, reworded"))

        lines = verifier_rows.checklist(found, [], ["src/a.py"])

        self.assertIn("- [ ] Ticket #3: Third thing, reworded\n      steps: <model>", lines)

    def test_manual_only_entries_come_from_the_criteria_file_and_human_only_plan_items_follow(self):
        self.task_dir()

        lines = verifier_rows.checklist(self.inputs(), [], [])

        self.assertIn("- [ ] (manual-only) AC3: needs a real machine.\n      steps: <model>", lines)
        self.assertIn("- [ ] (human-only) Brandon reads the contract\n      steps: <model>", lines)
        self.assertNotIn("agent can drive this", "\n".join(lines))

    def test_a_moved_phase_is_listed_with_its_ticket_and_its_items_are_not_in_the_checklist(self):
        self.task_dir(spec=MOVED_PLAN, criteria=None)

        text = "\n".join(verifier_rows.checklist(self.inputs(), [], []))

        self.assertIn("Phase 2 moved to LED-16: 2 unchecked Manual Verification item(s) go with it", text)
        self.assertIn("kept item", text)
        self.assertNotIn("Mac item", text.split("## Moved phases")[0])

    def test_a_moved_line_with_no_deviation_entry_stops_with_the_line(self):
        self.task_dir(spec=MOVED_PLAN.split("## Plan Deviations")[0], criteria=None)

        with self.assertRaises(verifier_rows.CriteriaError) as caught:
            self.inputs()

        self.assertRegex(str(caught.exception), r"spec\.md:\d+")

    def test_a_moved_line_with_no_ticket_key_stops_with_the_line(self):
        no_key = MOVED_PLAN.replace("moved to LED-16, per the user", "deferred, per the user")
        self.task_dir(spec=no_key, criteria=None)

        with self.assertRaises(verifier_rows.CriteriaError) as caught:
            self.inputs()

        self.assertIn("spec.md:6:", str(caught.exception))

    def test_a_topical_ticket_checklist_lists_the_criteria_file_ids(self):
        topical = "# LED-9: Thing\n\n## B1. Imports\n\n- First thing works\n\n## B2. Exports\n\n- Second thing\n"
        self.task_dir(ticket=topical)

        text = "\n".join(verifier_rows.checklist(self.inputs(), [], []))

        self.assertIn(
            "- [ ] AC1: First thing works.\n      steps: <model>\n"
            "- [ ] AC2: Second thing.\n      steps: <model>\n"
            "- [ ] AC3: Third thing.",
            text,
        )

    def test_manual_items_added_to_the_plan_after_resolving_reach_the_checklist(self):
        self.task_dir()
        found = self.inputs()
        self.write(
            "docs/plans/LED-9-thing/spec.md",
            SPEC + "\n#### Manual Verification (human-only):\n\n- [ ] human-only: late item — needs a phone\n"
            "- [x] human-only: ticked item — done\n",
        )

        text = "\n".join(verifier_rows.checklist(found, [], []))

        self.assertIn("late item", text)
        self.assertNotIn("ticked item", text)

    def test_needs_manual_rows_hotspots_and_done_evidence_are_listed(self):
        self.task_dir(spec=None, criteria=None)
        found = self.inputs()
        rows = [
            {**done_row("Ticket #1"), "file": "src/a.py", "line": 4},
            {**done_row("Ticket #2"), "verdict": "needs-manual"},
        ]

        text = "\n".join(verifier_rows.checklist(found, rows, ["src/a.py", "src/b.py"]))

        self.assertIn("(needs-manual) Ticket #2: item", text)
        self.assertIn("## Diff hotspots (read these first, skim the rest)\n- src/a.py\n- src/b.py", text)
        self.assertIn("- src/a.py:4  Ticket #1: item", text)

    def test_hotspots_are_the_five_largest_paths_by_lines_changed(self):
        for number in range(1, 8):
            self.write(f"src/h{number}.py", "x\n" * number)
        self.commit_all("hotspots")

        self.assertEqual(
            ["src/h7.py", "src/h6.py", "src/a.py", "src/h5.py", "src/h4.py"],
            verifier_rows.hotspots(str(self.repo), self.base),
        )


if __name__ == "__main__":
    unittest.main()
