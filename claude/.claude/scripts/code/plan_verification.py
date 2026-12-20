"""plan_verification.py: reads a plan's Automated Verification items and checks that each can run.
`verification_command` gives the command an item runs; `verification_format_failure` is the write-time message for open
phases whose items cannot run."""

import pathlib
import shutil
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / "lib")]
import plan_format
from plan_sections import SHELL_CODE_PROBLEM, starts_like_a_program_here, verification_command, verification_item

__all__ = [
    "SHELL_CODE_PROBLEM",
    "shutil",
    "starts_like_a_program_here",
    "verification_command",
    "verification_format_failure",
    "verification_item_problem",
]

VERIFICATION_ITEM_SHAPE = (
    "Each Automated Verification item is one line in one of three shapes. (1) One backticked command that starts with "
    "a program on PATH (with at least one argument) or an executable file in the repo, for example the line "
    "'- [ ] **Name**: what it checks - `npm test`'. A check that needs a variable assignment, `&&`, a pipe or a "
    "subshell goes in an executable repo script, run as `path/to/script args`; the script's comments name no ticket "
    "or plan path. Never wrap a command in `sh -c` or `bash -c`. (2) N/A, for example '- [ ] N/A - docs only'. "
    "(3) A tag that says CI, a person, or an agent runs it, for example '- [ ] **CI-verified**: the pipeline runs "
    "it', '- [ ] Human-only: look at the page' or '- [ ] **Agent-run**: time the import on the real data'. This "
    "script never runs the third shape."
)


def verification_item_problem(line, repo_dir):
    _, problem = verification_item(line, repo_dir)
    return problem


def phase_verification_rows(plan_lines, section, closing, plan_name, phase_id):
    # (index, line) of the checkbox items to check in one phase section, indexes relative to the section. A closing
    # phase has no Automated Verification heading, so every checkbox line in it counts.
    section_lines = plan_lines[section["start"] : section["end"]]
    if closing:
        return [(index, line) for index, line in enumerate(section_lines) if plan_format.AUTOMATED_ITEM.match(line)]
    return plan_format.automated_verification_rows(
        section_lines, plan_name, section["start"] + 1, strict=True, phase=phase_id
    )


def _phase_verification_problems(plan_lines, plan_name, repo_dir, entry):
    # Problem rows for one open phase: missing or unreadable Automated Verification checks, or items that cannot run.
    section = plan_format.phase_section(plan_lines, entry["number"])
    if section is None:
        return []

    try:
        rows = phase_verification_rows(plan_lines, section, entry["closing"], plan_name, entry["number"])
    except plan_format.PlanFormatError as error:
        return [str(error)]

    if not entry["closing"] and not rows:
        return [
            f"{plan_name}:{section['start'] + 1}: Phase {entry['number']}: "
            f"no readable Automated Verification checks; add a `{plan_format.AUTOMATED_HEADING}` heading with "
            "at least one check (or `- [ ] N/A — <reason>`)"
        ]

    problems = []
    for index, line in rows:
        problem = None
        if plan_format.moving_base_diff(line):
            problem = plan_format.MOVING_BASE_DIFF_FIX
        elif not entry["closing"]:
            problem = verification_item_problem(line, repo_dir)
        if problem:
            problems.append(
                f"{plan_name}:{section['start'] + index + 1}: Phase {entry['number']}: {line.strip()[:100]} - {problem}"
            )
    return problems


def verification_format_failure(plan_lines, plan_name, repo_dir, entries):
    # The write-time message for open phases whose Automated Verification items cannot run, or None when all can. A
    # closing phase is checked by its skill, which runs no verification command, so only its boxes that diff a moving
    # branch name are reported.
    problems = []
    for entry in entries:
        if entry["open"]:
            problems.extend(_phase_verification_problems(plan_lines, plan_name, repo_dir, entry))

    if not problems:
        return None

    return (
        "The plan has Automated Verification items that cannot run. Every open phase is checked when the plan "
        "is written. Fix each line:\n" + "\n".join(problems) + "\n" + VERIFICATION_ITEM_SHAPE
    )
