#!/usr/bin/env python3
"""loop_credit.py: whether a review loop's clean end earns review credit, and the credit write.

    loop_credit.py record <repo> --base <ref> --reason <reason> [--criteria-run] [--scope S --reviewers ROLE ...]

Run only for a loop that ended done with no blocker and no open finding. Prints a JSON object with a `credit` key and a
`credit_command` key (the shlex-joined record command for a post-CI retry). `credit` is "recorded" with exit 0,
or "<why no credit>" with exit 1. Outside the round cap a confirmed base failure earns credit but
leaves the check failed. Otherwise credit needs a valid full-check receipt for the final tree:
at the end of the round budget a passed one or a CI gate, or a green local suite or GitHub test run on a
tree the setting skipped; else any receipt the loop accepts. A receipt that defers to CI counts at the end of the
round budget and at branch exit only when every unskipped GitHub run on the tree is green. At branch exit a
setting skip needs suite coverage too. Criteria runs also need a completed verdict without gaps.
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
import review_credit
import review_row_vocab
import round_cap_coverage
import script_utils
import verifier_rows

NO_ACTIONABLE_FINDINGS = "no_actionable_findings"
ALL_ASKS_REJECTED = "all_asks_rejected"
ALL_FIXES_SKIPPED = "all_fixes_skipped"
MAX_ROUNDS_REACHED = "max_rounds_reached"
CREDITED_REASONS = (NO_ACTIONABLE_FINDINGS, ALL_ASKS_REJECTED, ALL_FIXES_SKIPPED, MAX_ROUNDS_REACHED)
CREDIT_RECORDED = "recorded"
NO_WRITE_TEXT = "no credit was recorded: no default base ref, or the tree could not be fingerprinted"
SCRIPT_PATH = str(pathlib.Path(__file__).resolve())


def record_args(repo, base_ref, reason, criteria_run=False, review=None, plan=None, no_plan=False):
    """Argument list for `loop_credit.py record`, with separate reviewer arguments."""
    argv = ["record", str(repo), "--base", base_ref or "<base>", "--reason", reason]
    if review:
        reviewers = review["reviewers"] or ["none"]
        argv += ["--scope", review["scope"], "--reviewers", *reviewers]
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
    closing = criteria_run or (review and review["scope"] == review_row_vocab.SCOPE_BRANCH_EXIT)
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
        found = resolved_plan(root, no_plan)
    except (close_state.CloseError, OSError, ValueError) as error:
        return f"the branch's plan cannot be resolved: {error}; pass --plan <path> or --no-plan"
    if found and no_plan:
        return f"--no-plan, but the branch has the plan {found}; pass --plan <path>"
    return close_proof.problem(root, found, base_ref)


def resolved_plan(root, no_plan):
    """The plan close_state.py resolves for the branch, or None. With `no_plan`, unrelated plans are not an error."""
    args = types.SimpleNamespace(plan=None, task_dir=None, no_task=False)
    try:
        return close_state.close_sources(root, args)["plan"]
    except close_state.CloseError:
        if not no_plan:
            raise
    args.no_task = True
    return close_state.close_sources(root, args)["plan"]


def record_credit(repo, base_ref, reason, by, criteria_run=False, review=None, plan=None, no_plan=False):
    """'recorded', or why no credit was recorded."""
    refusal = reason_refusal(repo, reason, criteria_run, base_ref, review)
    if refusal:
        return refusal
    return write_verified_credit(repo, base_ref, by, criteria_run, review, plan, no_plan)


def write_verified_credit(repo, base_ref, by, criteria_run, review, plan=None, no_plan=False):
    """Check the verifier record even when a base failure or round cap covered the suite."""
    if criteria_run:
        refusal = verifier_rows.credit_problem(repo)
        if refusal:
            return refusal
    if review and review["scope"] == review_row_vocab.SCOPE_BRANCH_EXIT:
        refusal = verifier_rows.waiting_problem(repo) or close_run_problem(repo, base_ref, plan, no_plan)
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
    named = rec.add_mutually_exclusive_group()
    named.add_argument("--plan")
    named.add_argument("--no-plan", action="store_true")
    args = parser.parse_args(argv)
    if bool(args.scope) != bool(args.reviewers):
        parser.error("--scope and --reviewers go together")
    review = None
    if args.scope:
        roles = set(args.reviewers)
        if "none" in roles and len(roles) > 1:
            parser.error("none cannot accompany reviewer names")
        review = {"scope": args.scope, "reviewers": sorted(roles - {"none"})}
    by = os.environ.get("CLAUDE_CODE_SESSION_ID") or "review-loop"
    named_plan = (args.plan, args.no_plan)
    credit = record_credit(args.repo, args.base, args.reason, by, args.criteria_run, review, *named_plan)
    command = record_command(args.repo, args.base, args.reason, args.criteria_run, review, *named_plan)
    print(json.dumps({"credit": credit, "credit_command": command}))
    return 0 if credit == CREDIT_RECORDED else 1


if __name__ == "__main__":
    raise SystemExit(main())
