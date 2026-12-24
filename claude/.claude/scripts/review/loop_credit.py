#!/usr/bin/env python3
"""loop_credit.py: whether a review loop's clean end earns review credit, and the credit write.

    loop_credit.py record <repo> --base <ref> --reason <reason> [--criteria-run] [--scope S --reviewers ROLE ...]
        [--reviewed-tree <tree id>]

Run only for a loop that ended done with no blocker and no open finding. Prints a JSON object with a `credit` key and a
`credit_command` key (the shlex-joined record command for a post-CI retry). `credit` is "recorded" with exit 0,
or "<why no credit>" with exit 1. Outside the round cap a confirmed base failure earns credit but
leaves the check failed. Otherwise credit needs a valid full-check receipt for the final tree:
at the end of the round budget a passed one or a CI gate, or a green local suite or GitHub test run on a
tree the setting skipped; else any receipt the loop accepts. A receipt that defers to CI counts at the end of the
round budget and at branch exit only when every unskipped GitHub run on the tree is green. At branch exit a
setting skip needs suite coverage too, a reviewer must have run, a round budget or skipped fixes earn nothing, and
`--reviewed-tree` (worktree_snapshot.py's id of what the last review read) must hold the code there is now.
Criteria runs also need a completed verdict without gaps.
A refusal while no CI run covers the tree yet names the push-and-rerun handoff
that records the credit once CI is green."""

import argparse
import json
import os
import pathlib
import shlex
import sys
import types

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent / folder) for folder in (".", "../lib")]
import base_failure_run
import ci_run
import close_proof
import close_state
import full_check_receipt
import notes_paths
import plan_format
import review_credit
import review_row_vocab
import round_cap_coverage
import script_utils
import verifier_rows
import worktree_snapshot

NO_ACTIONABLE_FINDINGS = "no_actionable_findings"
ALL_ASKS_REJECTED = "all_asks_rejected"
ALL_FIXES_SKIPPED = "all_fixes_skipped"
MAX_ROUNDS_REACHED = "max_rounds_reached"
CREDITED_REASONS = (NO_ACTIONABLE_FINDINGS, ALL_ASKS_REJECTED, ALL_FIXES_SKIPPED, MAX_ROUNDS_REACHED)
# Loop ends that leave a finding or a fix no reviewer cleared, so they never credit a whole branch.
UNCLEARED_REASONS = (ALL_FIXES_SKIPPED, MAX_ROUNDS_REACHED)
CREDIT_RECORDED = "recorded"
NO_WRITE_TEXT = "no credit was recorded: no default base ref, or the tree could not be fingerprinted"
SCRIPT_PATH = str(pathlib.Path(__file__).resolve())


def record_args(repo, base_ref, reason, criteria_run=False, review=None, plan=None, no_plan=False):
    """Argument list for `loop_credit.py record`, with separate reviewer arguments."""
    argv = ["record", str(repo), "--base", base_ref or "<base>", "--reason", reason]
    if review:
        reviewers = review["reviewers"] or ["none"]
        argv += ["--scope", review["scope"], "--reviewers", *reviewers]
        if review.get("reviewed_tree"):
            argv += ["--reviewed-tree", review["reviewed_tree"]]
    if criteria_run:
        argv.append("--criteria-run")
    if plan:
        argv += ["--plan", str(plan)]
    if no_plan:
        argv.append("--no-plan")
    return argv


def record_command(repo, base_ref, reason, criteria_run=False, review=None, plan=None, no_plan=False):
    """Shell-safe `loop_credit.py record` command for handoffs and post-CI retries."""
    argv = record_args(repo, base_ref, reason, criteria_run, review, plan, no_plan)
    return shlex.join(["python3", SCRIPT_PATH, *argv])


def ci_deferral_problem(repo):
    """ "" unless the newest receipt defers the full check to CI; then "" when GitHub shows green runs on the tree,
    else why it does not."""
    _, finished = full_check_receipt.check_latest_receipt(repo, accepts_skipped=True)
    if not full_check_receipt.defers_to_ci(finished):
        return ""
    return ci_run.head_tree_runs_reason(repo)


def ci_handoff(repo, base_ref, reason, criteria_run, review):
    """The next command when the receipt defers to CI and no run covers the tree yet: push, wait for green CI,
    then record again. "" when a run already covers the tree (red or unfinished: its reason already says why)."""
    if ci_run.head_tree_run_state(repo) is not None:
        return ""
    command = record_command(repo, base_ref, reason, criteria_run, review)
    return f"; push the branch, wait for green CI covering this tree, then rerun `{command}`"


def is_branch_exit(review):
    return bool(review) and review["scope"] == review_row_vocab.SCOPE_BRANCH_EXIT


def branch_review_refusal(repo, reason, review, plan):
    """ "" when the branch's last review was clean and read the code there is now, else why it earns no credit."""
    if reason in UNCLEARED_REASONS:
        return f"a branch earns no credit from a review that ended {reason}"
    if not review["reviewers"]:
        return "a branch earns no credit with no reviewer"
    reviewed = review.get("reviewed_tree")
    if not reviewed:
        return "name the tree the last review read with --reviewed-tree"

    try:
        changed = unreviewed_paths(repo, reviewed, plan)
    except (script_utils.GitCallError, worktree_snapshot.WorkTreeTreeError, OSError) as error:
        return f"cannot compare the work tree with the reviewed tree {reviewed}: {error}"
    if changed:
        return f"code changed after the last review: {', '.join(changed)}; review it first"
    return ""


def unreviewed_paths(repo, reviewed, plan):
    """The paths that differ between the tree `reviewed` and the work tree, less notes and the plan file."""
    root = pathlib.Path(script_utils.repo_root(repo) or repo).resolve()
    current = worktree_snapshot.work_tree_tree(root)
    listed = script_utils.run_or_raise(
        ["git", "diff", "--name-only", "--no-renames", "-z", reviewed, current, "--"],
        script_utils.GitCallError,
        cwd=root,
        check=True,
    )
    notes_entries = notes_paths.reported_notes_list(root, "loop-credit")
    plan_file = (root / plan).resolve() if plan else None
    return [
        changed
        for changed in listed.stdout.split("\0")
        if changed and root / changed != plan_file and review_credit.counts_for_credit(changed, notes_entries)
    ]


def reason_refusal(repo, reason, criteria_run=False, base_ref=None, review=None):
    """None when a clean loop end on `reason` earns the credit for the repo's tree, else why it does not."""
    if reason not in CREDITED_REASONS:
        return f"the loop ended {reason}"
    if reason == MAX_ROUNDS_REACHED:
        problem = round_cap_coverage.round_budget_coverage_problem(repo)
        ci_problem = ci_deferral_problem(repo) if problem else ""
        handoff = ci_handoff(repo, base_ref, reason, criteria_run, review) if ci_problem else ""
        if handoff:
            return f"{problem}: the full check defers to CI and {ci_problem}{handoff}"
        return problem
    if base_failure_run.confirmed_base_failure(repo, base_ref):
        return None
    problem, finished = full_check_receipt.check_latest_receipt(repo, accepts_skipped=True)
    closing = criteria_run or is_branch_exit(review)
    if closing and finished and finished.get("skipped_by") == full_check_receipt.SKIPPED_BY_SETTING:
        return round_cap_coverage.setting_skip_coverage_problem(repo)
    if problem:
        return f"no valid full check covers the final tree: {problem}"
    ci_problem = ci_run.head_tree_runs_reason(repo) if closing and full_check_receipt.defers_to_ci(finished) else ""
    if ci_problem:
        return f"the full check defers to CI and {ci_problem}{ci_handoff(repo, base_ref, reason, criteria_run, review)}"
    return None


def close_run_problem(repo, base_ref, plan, no_plan):
    """ "" when every plan item the close asks for has a finished run and a verdict that counts, else why. With no
    `plan` named, the plan close_state.py resolves for the branch; `no_plan` is refused when it resolves one."""
    root = script_utils.repo_root(repo)
    if root is None:
        return ""
    root = pathlib.Path(root).resolve()
    if plan:
        if not (root / plan).is_file():
            return f"no plan file at {root / plan}"
        return close_proof.problem(root, root / plan, base_ref)
    try:
        found = resolved_sources(root, no_plan)["plan"]
    except (close_state.CloseError, OSError, ValueError) as error:
        return f"the branch's plan cannot be resolved: {error}; pass --plan <path> or --no-plan"
    if found and no_plan:
        return f"--no-plan, but the branch has the plan {found}; pass --plan <path>"
    return close_proof.problem(root, found, base_ref)


def resolved_sources(root, no_plan):
    """The plan and task folder close_state.py resolves for the branch. With `no_plan`, unrelated plans are not an
    error."""
    args = types.SimpleNamespace(plan=None, task_dir=None, no_task=False)
    try:
        return close_state.close_sources(root, args)
    except close_state.CloseError:
        if not no_plan:
            raise
    args.no_task = True
    return close_state.close_sources(root, args)


def task_criteria_problem(repo, plan, no_plan, criteria_run):
    """ "" unless the branch's task has criteria that the credit call leaves out, or that the last report is not about.
    A task folder that cannot be resolved is refused later, by close_run_problem."""
    root = pathlib.Path(script_utils.repo_root(repo) or repo).resolve()
    try:
        task_dir = (root / plan).parent if plan else resolved_sources(root, no_plan)["task_dir"]
        source = verifier_rows.criteria_source(task_dir)
    except plan_format.PlanFormatError as error:
        return f"cannot tell which criteria the task has: {error}"
    except (close_state.CloseError, OSError, ValueError):
        return ""
    if source is None:
        return ""
    if not criteria_run:
        return f"{source} holds the task's criteria; record plan-verifier's report on this code and add --criteria-run"
    try:
        return verifier_rows.other_criteria_problem(root, task_dir)
    except (OSError, ValueError) as error:
        return f"cannot read the stored criteria verdict: {error}"


def record_credit(repo, base_ref, reason, by, criteria_run=False, review=None, plan=None, no_plan=False):
    """'recorded', or why no credit was recorded."""
    if is_branch_exit(review):
        refusal = branch_review_refusal(repo, reason, review, plan)
        if not refusal:
            refusal = task_criteria_problem(repo, plan, no_plan, criteria_run)
        if refusal:
            return refusal
    refusal = reason_refusal(repo, reason, criteria_run, base_ref, review)
    if refusal:
        return refusal
    return write_verified_credit(repo, base_ref, by, criteria_run, review, plan, no_plan)


def write_verified_credit(repo, base_ref, by, criteria_run, review, plan=None, no_plan=False):
    """Check the verifier record even when a base failure or round cap covered the suite. What is open comes first: its
    refusal names each criterion."""
    if is_branch_exit(review):
        refusal = verifier_rows.open_criteria_problem(repo)
        if refusal:
            return refusal
    if criteria_run:
        refusal = verifier_rows.credit_problem(repo)
        if refusal:
            return refusal
    if is_branch_exit(review):
        refusal = close_run_problem(repo, base_ref, plan, no_plan)
        if refusal:
            return refusal
    written = review_credit.write_credit(repo, base_ref=base_ref, by=by, target=None, review=review)
    if written is None:
        return NO_WRITE_TEXT
    return CREDIT_RECORDED


def main(argv=None):
    parser = argparse.ArgumentParser(description="Record review credit for a review loop's clean end.")
    sub = parser.add_subparsers(dest="command", required=True)
    rec = sub.add_parser("record", help="Check the loop end and the tree, then record the credit.")
    rec.add_argument("repo")
    rec.add_argument("--base", required=True)
    rec.add_argument("--reason", required=True)
    rec.add_argument("--criteria-run", action="store_true")
    rec.add_argument("--scope", choices=review_row_vocab.SCOPES)
    rec.add_argument(
        "--reviewers",
        nargs="+",
        choices=(
            "none",
            "code-reviewer",
            "test-reviewer",
            "test-intent-reviewer",
            "docs-reviewer",
            "domain-language-reviewer",
            "smell-reviewer",
        ),
    )
    rec.add_argument("--reviewed-tree", metavar="TREE", help="the tree id the last review read; branch-exit needs it")
    named = rec.add_mutually_exclusive_group()
    named.add_argument("--plan")
    named.add_argument("--no-plan", action="store_true")
    args = parser.parse_args(argv)
    if bool(args.scope) != bool(args.reviewers):
        parser.error("--scope and --reviewers go together")
    if args.reviewed_tree and not args.scope:
        parser.error("--reviewed-tree needs --scope")
    review = None
    if args.scope:
        roles = set(args.reviewers)
        if "none" in roles and len(roles) > 1:
            parser.error("none cannot accompany reviewer names")
        review = {"scope": args.scope, "reviewers": sorted(roles - {"none"})}
        if args.reviewed_tree:
            review["reviewed_tree"] = args.reviewed_tree
    by = os.environ.get("CLAUDE_CODE_SESSION_ID") or "review-loop"
    named_plan = (args.plan, args.no_plan)
    credit = record_credit(args.repo, args.base, args.reason, by, args.criteria_run, review, *named_plan)
    command = record_command(args.repo, args.base, args.reason, args.criteria_run, review, *named_plan)
    print(json.dumps({"credit": credit, "credit_command": command}))
    return 0 if credit == CREDIT_RECORDED else 1


if __name__ == "__main__":
    raise SystemExit(main())
