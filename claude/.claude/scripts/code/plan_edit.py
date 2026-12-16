#!/usr/bin/env python3
"""Append a plan deviation, tick a phase, or look up the saved base of a committed phase.

plan_edit.py deviation <plan> "<line>"
plan_edit.py tick <plan> <phase>
plan_edit.py review-base <plan> <phase>
"""

import argparse
import json
import pathlib
import re
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / "lib")]
import code_run_folder
import code_run_names
import full_check_receipt
import iso_time
import plan_format
import review_credit
import reviewed_tree
import script_utils
from review_scope_names import SCOPE_BRANCH_EXIT, SCOPE_PHASE

HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
SMOKE_PLACEHOLDER_RE = re.compile(
    r"<model>|\b(?:TBD|TODO|FIXME)\b|\(the loop's criteria checklist",
    re.IGNORECASE,
)
LIST_OR_CHECKBOX_PREFIX = re.compile(r"^(?:(?:[-*]|\d+[.)])(?:\s+|$))?(?:\[[ xX]\](?:\s+|$))?")
EMPTY_SMOKE_VALUES = frozenset({"", "none", "n/a", "na", "empty", "pending", "...", "not produced"})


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


def _find_phase_status_line(lines, phase_id):
    in_status = False
    matches = []
    for index, line in enumerate(lines):
        heading = HEADING_RE.match(line)
        if heading:
            in_status = heading.group(2).strip() == "Phase Status"
            continue
        if not in_status:
            continue
        parsed = plan_format.PHASE_STATUS_LINE.match(line)
        if parsed and parsed.group(2) == phase_id:
            matches.append((index, parsed.group(1)))
    return matches


def _require_phase_run(repo, plan, phase_id):
    folder = code_run_folder.phase_dir_or_none(repo) if repo else None
    if folder is None:
        raise ValueError(f"{plan}: no /code run; start the phase in the plan's checkout")
    phase_file = folder / "phase.json"
    phase = script_utils.read_json_object(phase_file)
    base = phase.get("base")
    saved = phase.get("plan")
    if not (
        phase.get("phase") == phase_id
        and isinstance(saved, str)
        and saved
        and plan_format.plan_file_of(repo / saved).resolve() == plan
        and isinstance(base, str)
        and review_credit.compute_merge_base(repo, base) == base
    ):
        raise ValueError(f"{phase_file}: no matching run; start phase_start.py --phase {plan} {phase_id} before coding")
    return base, phase_file


def _runs_close_branch(plan, phase_id):
    parsed = plan_format.parse_plan_with_closing_phases(plan.read_text().splitlines())
    return any(
        entry["number"] == phase_id and entry["closing"] == plan_format.CLOSE_PASS_SKILL for entry in parsed["entries"]
    )


def _current_credit(repo, base, phase_file):
    credit = review_credit.check_credit(repo, target=None).record
    if not (credit and isinstance(credit.get("at"), str) and isinstance(credit.get("merge_base"), str)):
        return None
    reviewed_at = iso_time.parse_zoned_iso_timestamp(credit["at"])
    if reviewed_at.timestamp() < phase_file.stat().st_mtime:
        return None
    if not script_utils.is_ancestor(repo, credit["merge_base"], base):
        return None
    return credit


def _recap_sections(lines):
    fenced = script_utils.fenced_line_indexes(lines)
    sections = {}
    current = None
    for index, line in enumerate(lines):
        if index in fenced and script_utils.FENCE_OPEN.match(line):
            continue
        heading = None if index in fenced else HEADING_RE.match(line)
        if heading:
            level = len(heading.group(1))
            if level == 3:
                current = heading.group(2).strip().lower()
                sections.setdefault(current, [])
            elif level < 3:
                current = None
            continue
        if current is not None:
            sections[current].append(line)
    return sections


def _strip_bullet(line):
    stripped = line.strip()
    if stripped.startswith(("- ", "* ")):
        return stripped[2:].lstrip()
    return stripped


def _has_recap_line(lines, prefix, required_tokens, verdicts):
    for line in lines:
        bullet_text = _strip_bullet(line)
        text = bullet_text.replace("*", "").replace("`", "").strip()
        if not text.startswith(prefix):
            continue
        has_tokens = all(token in text for token in required_tokens)
        has_verdict = any(verdict in text for verdict in verdicts)
        if has_tokens and has_verdict:
            return True
    return False


def _is_empty_smoke_line(line):
    stripped = LIST_OR_CHECKBOX_PREFIX.sub("", line.strip()).strip()
    normalized = stripped.rstrip(".,;:!?").strip().lower()
    return stripped.lower() in EMPTY_SMOKE_VALUES or normalized in EMPTY_SMOKE_VALUES


def _require_concentration_section(recap_file, sections):
    lines = sections.get("concentration")
    if lines is None:
        raise ValueError(f"{recap_file}: missing `### Concentration` section")
    has_gate = _has_recap_line(
        lines, "Concentration gate:", ("largest module", "branch", "added lines"), ("Not triggered", "TRIGGERED")
    )
    if not has_gate:
        raise ValueError(
            f"{recap_file}: `### Concentration` lacks a `Concentration gate:` line with "
            "counts and a verdict (`Not triggered` or `TRIGGERED`)"
        )
    has_split = _has_recap_line(
        lines, "Diff split:", ("docs", "tests", "code", "added lines"), ("No part over", "OVERSIZED:")
    )
    if not has_split:
        raise ValueError(
            f"{recap_file}: `### Concentration` lacks a `Diff split:` line with "
            "counts and a verdict (`No part over` or `OVERSIZED:`)"
        )


def _require_smoke_checklist_section(recap_file, sections):
    lines = sections.get("smoke-test checklist")
    if lines is None:
        raise ValueError(f"{recap_file}: missing `### Smoke-test checklist` section; add concrete smoke-test steps")
    non_blank = [line.strip() for line in lines if line.strip()]
    if not non_blank:
        raise ValueError(f"{recap_file}: `### Smoke-test checklist` is empty; add concrete smoke-test steps")
    if any(SMOKE_PLACEHOLDER_RE.search(line) for line in non_blank):
        raise ValueError(
            f"{recap_file}: `### Smoke-test checklist` holds an unfilled placeholder; add concrete smoke-test steps"
        )
    if all(_is_empty_smoke_line(line) for line in non_blank):
        raise ValueError(f"{recap_file}: `### Smoke-test checklist` has no concrete smoke-test steps")


def _require_close_recap(run_folder, phase_file, phase_id):
    recap_file = run_folder / code_run_names.CLOSE_RECAP_FILE
    if not recap_file.is_file():
        raise ValueError(
            f"Phase {phase_id} is a /close-branch phase and lacks {recap_file}; "
            "run /close-branch Step 6 to write the recap before tick"
        )
    if recap_file.stat().st_mtime < phase_file.stat().st_mtime:
        raise ValueError(
            f"Phase {phase_id} is a /close-branch phase and {recap_file} is older than {phase_file.name}; "
            "run /close-branch Step 6 to write a current recap before tick"
        )
    recap_lines = recap_file.read_text(encoding="utf-8").splitlines()
    sections = _recap_sections(recap_lines)
    _require_concentration_section(recap_file, sections)
    _require_smoke_checklist_section(recap_file, sections)


def _require_review(plan, phase_id):
    repo = script_utils.repo_root(plan.parent)
    base, phase_file = _require_phase_run(repo, plan, phase_id)

    # A /close-branch phase ticks only on its Step 4 loop; a phase review or an unchanged tree never covers it.
    if _runs_close_branch(plan, phase_id):
        credit = _current_credit(repo, base, phase_file)
        review = credit.get("review") if credit else None
        if isinstance(review, dict) and review.get("scope") == SCOPE_BRANCH_EXIT:
            _require_close_recap(phase_file.parent, phase_file, phase_id)
            return
        raise ValueError(
            f"Phase {phase_id} is a /close-branch phase and lacks current {SCOPE_BRANCH_EXIT} review "
            f"credit; run /close-branch Step 4, the review loop with scope {SCOPE_BRANCH_EXIT}, "
            "before tick"
        )

    # Check the live work tree, not HEAD or a previous loop's result. A branch review can cover a narrower phase.
    if reviewed_tree.tree_fingerprint(repo, base=base) == reviewed_tree.NO_CHANGE_FINGERPRINT:
        return
    if full_check_receipt.phase_review_completed(repo, plan, phase_id, base, phase_file.stat().st_mtime):
        return
    if full_check_receipt.phase_check_attempted(repo, plan, phase_id, base, phase_file.stat().st_mtime):
        raise ValueError(f"Phase {phase_id} lacks a current review of the latest targeted check")
    credit = review_credit.check_credit(repo, target=None).record
    if credit and isinstance(credit.get("at"), str) and isinstance(credit.get("merge_base"), str):
        reviewed_at = iso_time.parse_zoned_iso_timestamp(credit["at"])
        if reviewed_at.timestamp() >= phase_file.stat().st_mtime and script_utils.is_ancestor(
            repo, credit["merge_base"], base
        ):
            return
    raise ValueError(f"Phase {phase_id} lacks current review credit; run the review loop against {base} before tick")


def _edit_tick(plan_path, phase_id):
    resolved = plan_format.plan_file_of(plan_path)
    text = resolved.read_text()
    lines = text.splitlines(keepends=True)
    matches = _find_phase_status_line(lines, phase_id)
    if not matches:
        raise ValueError(f"Phase {phase_id} not found under `## Phase Status` in {resolved}")
    if len(matches) > 1:
        raise ValueError(f"Phase {phase_id} appears {len(matches)} times under `## Phase Status` in {resolved}")
    line_index, mark = matches[0]
    if mark != " ":
        raise ValueError(f"Phase {phase_id} in {resolved} is already marked [{mark}], not [ ]")
    _require_review(resolved.resolve(), phase_id)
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


def _require_committed_phase(repo, base):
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
    if parents != base:
        raise ValueError(f"{repo}: HEAD must have the saved phase base {base} as its only parent")


def _review_base(plan_path, phase_id):
    plan = plan_format.plan_file_of(plan_path).resolve()
    repo = pathlib.Path.cwd()
    if script_utils.repo_root(plan.parent) != repo:
        raise ValueError(f"{plan}: run review-base from the root of the plan's checkout")
    _require_review_section(plan, phase_id)
    base, _ = _require_phase_run(repo, plan, phase_id)
    _require_committed_phase(repo, base)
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
