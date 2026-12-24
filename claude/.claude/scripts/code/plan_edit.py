#!/usr/bin/env python3
"""Append a plan deviation, tick a phase, or look up the base of a committed phase.

plan_edit.py deviation <plan> "<line>"
plan_edit.py tick <plan> <phase>
plan_edit.py review-base <plan> <phase>
"""

import argparse
import json
import pathlib
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / "lib")]
import plan_format
import reviewed_tree
import script_utils
from review_scope_names import SCOPE_PHASE


def _edit_deviation(plan_path, raw_line):
    if "\n" in raw_line or "\r" in raw_line:
        raise ValueError("deviation must be a single line with no newline characters")
    cleaned = raw_line.strip()
    if not cleaned:
        raise ValueError("deviation line must not be empty")
    entry_line = cleaned if cleaned.startswith(("- ", "* ")) else f"- {cleaned}"
    resolved = plan_format.plan_file_of(plan_path)
    plan_format.append_deviation(resolved, [entry_line])
    print(f"plan_edit: added deviation to {resolved}")


def _edit_tick(plan_path, phase_id):
    resolved = plan_format.plan_file_of(plan_path)
    text = resolved.read_text()
    lines = text.splitlines(keepends=True)
    matches = [
        (index, match.group(1))
        for index, match in plan_format.phase_status_rows(lines)
        if match and match.group(2) == phase_id
    ]
    if not matches:
        raise ValueError(f"Phase {phase_id} not found under `## Phase Status` in {resolved}")
    if len(matches) > 1:
        raise ValueError(f"Phase {phase_id} appears {len(matches)} times under `## Phase Status` in {resolved}")
    line_index, mark = matches[0]
    if mark != " ":
        raise ValueError(f"Phase {phase_id} in {resolved} is already marked [{mark}], not [ ]")
    lines[line_index] = lines[line_index].replace("[ ]", "[x]", 1)
    script_utils.write_text_atomically(resolved, "".join(lines))
    print(f"plan_edit: ticked Phase {phase_id} in {resolved}")


def _require_review_section(plan, phase_id):
    parsed = plan_format.parse_plan_with_closing_phases(plan.read_text().splitlines())
    if parsed["failures"]:
        failure = parsed["failures"][0]
        raise ValueError(f"{plan}:{failure['line']}: {failure['detail']}")
    phase = next((entry for entry in parsed["entries"] if entry["number"] == phase_id), None)
    if not phase or not phase["done"]:
        raise ValueError(f"{plan}: Phase {phase_id} is not ticked")
    if phase["closing"] or plan_format.closing_skill(parsed["sections"][phase_id]["title"]):
        raise ValueError(f"{plan}: Phase {phase_id} is a closing phase")


def _committed_phase_base(repo):
    status = script_utils.git_output(
        repo,
        "--no-optional-locks",
        "status",
        "--porcelain",
        "--untracked-files=all",
        "--ignore-submodules=none",
        timeout=reviewed_tree.GIT_TIMEOUT_SECONDS,
    )
    if status is None:
        raise ValueError(f"{repo}: git status failed; cannot verify a clean worktree")
    if status:
        raise ValueError(f"{repo}: phase re-review requires a clean worktree")
    parents = script_utils.git_output(
        repo, "--no-replace-objects", "show", "-s", "--format=%P", "HEAD", timeout=reviewed_tree.GIT_TIMEOUT_SECONDS
    )
    if not parents or len(parents.split()) != 1:
        raise ValueError(f"{repo}: phase re-review needs the phase as one commit at HEAD, with one parent")
    return parents


def _review_base(plan_path, phase_id):
    plan = plan_format.plan_file_of(plan_path).resolve()
    repo = pathlib.Path.cwd()
    if script_utils.repo_root(plan.parent) != repo:
        raise ValueError(f"{plan}: run review-base from the root of the plan's checkout")
    _require_review_section(plan, phase_id)
    base = _committed_phase_base(repo)
    print(json.dumps({"base": base, "plan": str(plan.relative_to(repo)), "phase": phase_id, "scope": SCOPE_PHASE}))


def _plan_edit_parser():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="verb", required=True)

    dev = sub.add_parser("deviation", help="append one line under `## Plan Deviations`")
    dev.add_argument("plan", help="path to the plan file or task folder")
    dev.add_argument("line", help="single-line deviation text")

    tick = sub.add_parser("tick", help="tick one `- [ ] Phase <id>:` line under `## Phase Status`")
    tick.add_argument("plan", help="path to the plan file or task folder")
    tick.add_argument("phase", help="phase id (e.g. 1, 2, 5b)")

    review_base = sub.add_parser("review-base", help="print the committed phase's review inputs as JSON")
    review_base.add_argument("plan", help="path to the plan file or task folder")
    review_base.add_argument("phase", help="phase id (e.g. 1, 2, 5b)")
    return parser


def main(argv=None):
    args = _plan_edit_parser().parse_args(argv)
    try:
        if args.verb == "deviation":
            _edit_deviation(args.plan, args.line)
        elif args.verb == "tick":
            _edit_tick(args.plan, args.phase)
        elif args.verb == "review-base":
            _review_base(args.plan, args.phase)
    except (plan_format.PlanFormatError, reviewed_tree.TreeFingerprintError, ValueError, OSError) as error:
        print(f"plan_edit: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
