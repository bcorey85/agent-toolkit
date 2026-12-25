"""Checks for expected_red.py: a phase's Expected red lines and the files a plan gives only to later phases.

Set EXPECTED_RED_MODULE to run against another copy, such as a staged one."""

import os
import pathlib
import sys
import unittest

import toolkit_paths

MODULE = pathlib.Path(os.environ.get("EXPECTED_RED_MODULE") or toolkit_paths.LIB_DIR / "expected_red.py")
sys.path.insert(0, str(MODULE.parent))
import expected_red  # noqa: E402

QUALITY_CHECK = "ruff check . && pytest -q"
PLAN = """# Plan

## Phase Status

- [ ] Phase 1: Totals (risk: low)
- [ ] Phase 2: Audit (risk: low)
- [ ] Phase 3: Refactor pass - /refactor cleanup sweep (risk: low)

## Phase 1: Totals

**File**: `app/totals.py`
**File**: `app/shared.py`

#### Automated Verification:

- [ ] **Test-verified**: totals pass - `pytest -q tests/test_totals.py`

Expected red: `pytest -q` until Phase 2

## Phase 2: Audit

**File**: `app/audit.py`
**File**: `app/shared.py`

## Phase 3: Refactor pass
"""


def plan_lines(text=PLAN):
    return text.splitlines()


def failure_kinds(text):
    return [failure["kind"] for failure in expected_red.plan_failures(plan_lines(text), QUALITY_CHECK)]


class PlanFailuresTest(unittest.TestCase):
    def test_a_line_in_the_declared_form_that_names_a_later_phase_and_a_check_step_passes(self):
        self.assertEqual([], expected_red.plan_failures(plan_lines(), QUALITY_CHECK))

    def test_each_wrong_line_fails_with_its_own_kind(self):
        line = "Expected red: `pytest -q` until Phase 2"
        cases = [
            ("no backticks", "Expected red: pytest -q until Phase 2", ["expected-red-form"]),
            ("a phase not in Phase Status", "Expected red: `pytest -q` until Phase 7", ["expected-red-unknown-phase"]),
            ("the phase that holds the line", "Expected red: `pytest -q` until Phase 1", ["expected-red-not-later"]),
            (
                "a command that is no step of the check",
                "Expected red: `pytest -x` until Phase 2",
                ["expected-red-not-the-check"],
            ),
        ]
        for message, replacement, kinds in cases:
            with self.subTest(message):
                self.assertEqual(kinds, failure_kinds(PLAN.replace(line, replacement)))

    def test_a_target_before_the_holding_phase_fails(self):
        text = PLAN.replace("Expected red: `pytest -q` until Phase 2\n", "")
        text = text.replace(
            "## Phase 3: Refactor pass", "Expected red: `pytest -q` until Phase 1\n\n## Phase 3: Refactor pass"
        )
        self.assertEqual(["expected-red-not-later"], failure_kinds(text))

    def test_a_line_outside_every_phase_section_fails(self):
        text = PLAN.replace("## Phase Status", "Expected red: `pytest -q` until Phase 2\n\n## Phase Status")
        self.assertEqual(["expected-red-outside-phase"], failure_kinds(text))

    def test_a_repo_with_no_quality_check_fails_the_line(self):
        failures = expected_red.plan_failures(plan_lines(), None)
        self.assertEqual(["expected-red-no-check"], [failure["kind"] for failure in failures])

    def test_a_line_inside_a_fence_is_not_read(self):
        text = PLAN.replace("## Phase 2: Audit", "```\nExpected red: anything\n```\n\n## Phase 2: Audit")
        self.assertEqual([], failure_kinds(text))


class AndStepsTest(unittest.TestCase):
    def test_a_command_joined_only_by_and_gives_its_stripped_steps(self):
        self.assertEqual(["ruff check .", "pytest -q"], expected_red.and_steps("ruff check . && pytest -q"))

    def test_an_operator_inside_a_parenthesised_group_stays_in_its_step(self):
        cases = {
            "lint && (cd web && npm exec -- vitest run)": ["lint", "(cd web && npm exec -- vitest run)"],
            "(cd web && npm test) && (cd api; pytest | tail || true)": [
                "(cd web && npm test)",
                "(cd api; pytest | tail || true)",
            ],
            "(a && b) | c": None,
            "(a && b) || c": None,
            "'(' && x": ["'('", "x"],
        }
        for command, expected in cases.items():
            with self.subTest(command):
                self.assertEqual(expected, expected_red.and_steps(command))

    def test_any_other_operator_gives_none(self):
        for command in ("a || b", "a | b", "a && b; c", "a & b"):
            with self.subTest(command):
                self.assertIsNone(expected_red.and_steps(command))


class AndStepsOrWholeTest(unittest.TestCase):
    def test_any_other_operator_gives_the_stripped_command_as_the_one_step(self):
        self.assertEqual(["ruff check .", "pytest -q"], expected_red.and_steps_or_whole(" ruff check . && pytest -q "))
        self.assertEqual(["a && b; c"], expected_red.and_steps_or_whole(" a && b; c "))


if __name__ == "__main__":
    unittest.main()
