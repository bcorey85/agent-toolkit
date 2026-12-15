import sys
import unittest

import toolkit_paths

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
import verifier_rows
from verifier_rows_fixture import SPEC, TICKET, RowsBase, done_row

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
