#!/usr/bin/env python3
"""loop_credit.py: the review credit write at the end of a close.

    loop_credit.py record <repo> --base <ref> [--scope S --reviewers ROLE ...]

It judges nothing: the close decides when to write. lib/credited_review.py reads the row to call a later defect a
review escape, and merge_gate.py and the push check read it. Prints a JSON object with a `credit` key: "recorded" with
exit 0, or why nothing was written with exit 1."""

import argparse
import json
import os
import pathlib
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / "lib")]
import review_credit
import review_row_vocab

CREDIT_RECORDED = "recorded"
NO_WRITE_TEXT = "no credit was recorded: no default base ref, or the tree could not be fingerprinted"


def record_credit(repo, base_ref, by, review=None):
    """'recorded', or why no credit was recorded."""
    written = review_credit.write_credit(repo, base_ref=base_ref, by=by, target=None, review=review)
    if written is None:
        return NO_WRITE_TEXT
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
        choices=(
            "none",
            "code-reviewer",
            "copy-reviewer",
            "repair-reviewer",
            "test-reviewer",
            "test-intent-reviewer",
            "docs-reviewer",
            "domain-language-reviewer",
            "smell-reviewer",
        ),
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
