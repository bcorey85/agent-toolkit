"""Tests for protected_lines.py and its use by the review loop's sign-off put-back."""

import sys
import unittest

import toolkit_paths

sys.path.insert(0, str(toolkit_paths.LIB_DIR))
sys.path.insert(0, str(toolkit_paths.REVIEW_DIR))
import protected_lines


class StretchHelpersTest(unittest.TestCase):
    def test_old_line_whose_best_match_is_a_later_line_is_not_an_update_in_place(self):
        plan_line = "- Plan text: `lib/plan_format.py` reads every plan file."
        longer_line = "- Plan text: `lib/plan_format.py` reads every plan file, too."
        after_lines = [plan_line.replace("every", "each"), plan_line]
        self.assertFalse(protected_lines.lines_rewritten_in_place([plan_line, longer_line], after_lines, after_lines))

    def test_two_old_lines_never_share_one_new_line_and_each_match_starts_after_the_previous_one(self):
        first = "- Plan text: `lib/plan_format.py` reads every plan file."
        second = "- Review text: `review/handback.py` reads every hand-back row."
        cases = {
            "two similar old lines, one new line": ([first, first + " Twice."], [first + " Once."]),
            "the new lines come in the reverse order": ([first, second], [second + " Edited.", first + " Edited."]),
        }
        for name, (before_lines, after_lines) in cases.items():
            with self.subTest(name):
                rewritten = protected_lines.lines_rewritten_in_place(before_lines, after_lines, after_lines)

                self.assertFalse(rewritten, name)

    def test_an_old_line_with_a_better_match_among_the_rivals_is_not_an_update_in_place(self):
        before = "- Plan text: `lib/plan_format.py`."
        own = before + " Changed a lot more than this."
        rival = before + " `read`."
        self.assertFalse(protected_lines.lines_rewritten_in_place([before], [own], [own, rival]))

    def test_changed_line_ranges_name_both_sides_and_are_empty_for_equal_texts(self):
        self.assertEqual(protected_lines.changed_line_ranges("a\nb\n", "a\nx\ny\n"), [("replace", 1, 2, 1, 3)])
        self.assertEqual(protected_lines.changed_line_ranges("a\nb\n", "a\nb\n"), [])
        self.assertEqual(protected_lines.changed_line_ranges("a\n", "a\nb\n"), [("insert", 1, 1, 1, 2)])
        self.assertEqual(protected_lines.changed_line_ranges("a\nb\n", "a\n"), [("delete", 1, 2, 1, 1)])


if __name__ == "__main__":
    unittest.main()
