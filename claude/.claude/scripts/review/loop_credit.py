#!/usr/bin/env python3
"""loop_credit.py: the review credit write at the end of a close.

    loop_credit.py record <repo> --base <ref> [--scope S --reviewers ROLE ...]

It judges nothing: the close decides when to write. lib/credited_review.py reads the row to call a later defect a
review escape, and merge_gate.py and the push check read it. Prints a JSON object with a `credit` key: "recorded" with
exit 0, or why nothing was written with exit 1. When reviewers were named but no run of theirs is logged for the
credit, a warning goes to stderr and the credit stands."""

import argparse
import datetime
import json
import os
import pathlib
import sys

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(SCRIPTS_DIR / "lib"), str(SCRIPTS_DIR / "telemetry")]
import agent_names
import branch_identity
import credited_review
import review_credit
import review_row_vocab
import script_utils

CREDIT_RECORDED = "recorded"
NO_WRITE_TEXT = "no credit was recorded: no default base ref, or the tree could not be fingerprinted"
REVIEWER_ROLES = (
    "none",
    agent_names.BUG_REVIEWER_AGENT_TYPE,
    "copy-reviewer",
    "test-reviewer",
    "test-intent-reviewer",
    "docs-reviewer",
    "domain-language-reviewer",
    "smell-reviewer",
)
NO_RUN_TEXT = (
    "the credit is recorded, but no review run is logged for it, so a later escape cannot name the review it got past. "
    "For each reviewer that ran, log its run row, then record the credit again"
)


def warn_without_logged_run(repo, credit_at):
    """Warn when log_escape.py would find no review run behind the credit written at `credit_at`."""
    now = datetime.datetime.now(datetime.timezone.utc)
    try:
        branch = branch_identity.branch_of(repo)
        found = credited_review.lookup(repo, branch, now)
        unread = found.get("problem") if "credit" in found.get("failed", []) else None
    except (branch_identity.BranchUnresolvedError, OSError, ValueError, TypeError) as error:
        unread = error
    if unread:
        print(f"loop_credit: cannot check that a review run is logged for the credit: {unread}", file=sys.stderr)
        return

    if found.get("credit_at") == credit_at and found.get("run_id"):
        return
    print(f"loop_credit: {NO_RUN_TEXT}", file=sys.stderr)


def record_credit(repo, base_ref, by, review=None):
    """'recorded', or why no credit was recorded."""
    written = review_credit.write_credit(repo, base_ref=base_ref, by=by, target=None, review=review)
    if written is None:
        return NO_WRITE_TEXT

    reviewers_ran = bool(review and review["reviewers"])
    if reviewers_ran and script_utils.telemetry_switch_on():
        warn_without_logged_run(repo, written["at"])
    return CREDIT_RECORDED


def main(argv=None):
    parser = argparse.ArgumentParser(description="Record review credit for a close.")
    sub = parser.add_subparsers(dest="command", required=True)
    rec = sub.add_parser("record", help="Record the credit for the repo's work tree.")
    rec.add_argument("repo")
    rec.add_argument("--base", required=True)
    rec.add_argument("--scope", choices=review_row_vocab.SCOPES)
    rec.add_argument(
        "--reviewers",
        nargs="+",
        type=agent_names.canonical_agent_name,
        choices=REVIEWER_ROLES,
    )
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
    credit = record_credit(args.repo, args.base, by, review)
    print(json.dumps({"credit": credit}))
    return 0 if credit == CREDIT_RECORDED else 1


if __name__ == "__main__":
    raise SystemExit(main())
