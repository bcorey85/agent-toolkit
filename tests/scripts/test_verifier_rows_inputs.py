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

    def test_ticket_labels_ids_and_texts_come_from_the_ticket_and_the_criteria_file(self):
        self.task_dir()

        found = self.inputs()

        self.assertEqual(found.labels, ["Ticket #1", "Ticket #2", "Ticket #3"])
        self.assertEqual(found.ids, ["AC1", "AC2", "AC3"])
        self.assertEqual(
            found.criterion_texts["Ticket #2"],
            ["Second thing wraps onto a second line nested detail is not its own criterion"],
        )
        self.assertEqual(found.plan_rel, "docs/plans/LED-9-thing/spec.md")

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

        self.assertEqual(found.criterion_texts["Ticket #3"], ["Criterion gamma"])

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


class PlanOnlyTest(RowsBase):
    PLAN_REL = "docs/plans/x/plan.md"

    def plan_folder(self, criteria=CRITERIA):
        self.write(self.PLAN_REL, SPEC)
        if criteria is not None:
            self.write("docs/plans/x/acceptance-criteria.md", criteria)
        self.commit_all("plan folder")

    def assert_plan_only(self, found):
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
        return self.labelled_lines()

    def labelled_lines(self):
        found = self.inputs()
        return [f"{label}: {found.criterion_texts[label][0]}" for label in found.labels]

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

        self.assertEqual(["Ticket #1: From acceptance"], self.labelled_lines())

    def test_the_heading_matches_in_any_case(self):
        for heading in ("## Done When", "## DONE WHEN", "### done when:"):
            with self.subTest(heading=heading):
                self.task_dir(ticket=f"# T\n\n{heading}\n\n- one\n- two\n- three\n", spec=None, criteria=None)

                self.assertEqual(3, len(self.inputs().labels))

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

        self.assertEqual(["Ticket #1: From done when", "Ticket #2: From acceptance"], self.labelled_lines())

    def test_a_done_when_with_no_frontmatter_is_owned_by_the_user(self):
        self.task_dir(ticket="# T\n\n## Done when\n\n- one\n", spec=None, criteria=None)

        self.assertEqual("user", self.inputs().owner["owner"])


if __name__ == "__main__":
    unittest.main()
