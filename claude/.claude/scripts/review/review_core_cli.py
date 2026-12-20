"""Command-line adapter for review_core.py. The caller supplies the running core module."""

import argparse
import json
import sys

import review_row_vocab


def parse_core_args(core, argv):
    parser = argparse.ArgumentParser(description=(core.__doc__ or "").splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    def command(name, operation, help_text):
        verb = sub.add_parser(name, help=help_text)
        verb.set_defaults(func=operation)
        return verb

    start = command("start", core.start_review_loop, "initialize review state from git diff")
    start.add_argument("--repo", default=".")
    start.add_argument("--base", default="HEAD")
    start.add_argument("--state", required=True)
    start.add_argument("--check", help="optional repo test/lint check command")
    start.add_argument("--notes", help="optional caller run notes passed to reviewers and fixers")
    start.add_argument(
        "--protected-files",
        nargs="*",
        default=(),
        help="harness-supplied basenames or paths whose fix findings downgrade to ask",
    )
    start.add_argument("--max-rounds", type=int, default=core.DEFAULT_MAX_ROUNDS)
    start.add_argument("--plan", help="repo-relative plan path: reviewers get its brief and rulings")
    start.add_argument("--phase", help="the plan phase under review")
    start.add_argument(
        "--lane",
        choices=review_row_vocab.LANES,
        help="the lane this loop's rows are written for; with --scope, opts the loop in to rows",
    )
    start.add_argument("--scope", choices=review_row_vocab.SCOPES, help="the scope of the rows")
    start.add_argument(
        "--seeded-findings-follow",
        action="store_true",
        help="a `record --seeded` follows: write no metrics row at an empty-diff start",
    )

    notes = command("set-notes", core.set_notes, "replace the run notes the reviewers and fixers read")
    notes.add_argument("--state", required=True)
    notes.add_argument("--notes", required=True)

    record = command("record", core.record_findings, "validate and record reviewer findings JSON")
    record.add_argument("--state", required=True)
    record.add_argument("--in", dest="input", required=True)
    record.add_argument("--seeded", action="store_true", help="the findings came from outside the loop")

    rule = command("rule", core.rule_on_finding, "record accept/reject ruling on an ask finding")
    rule.add_argument("--state", required=True)
    rule.add_argument("--id", dest="finding_id", metavar="ID", required=True)
    rule.add_argument("--ruling", required=True, choices=core.VALID_RULINGS)
    rule.add_argument("--reason")
    rule.add_argument("--ruled-by", default=core.RULED_BY_USER, choices=core.RULERS)

    verify = command("verify", core.verify, "verify fix pass, run check command, advance round")
    verify.add_argument("--state", required=True)
    verify.add_argument("--skipped", help='JSON file: {"skipped": {finding id: coder\'s reason}}')

    final = command("check-final", core.check_final, "run the final check a rule marked due, then clear the mark")
    final.add_argument("--check", help="replace the check command of a scoped run on resume")
    final.add_argument("--state", required=True)
    sub.add_parser("schema", help="print strict findings JSON Schema")
    return vars(parser.parse_args(argv))


def main(core, argv):
    options = parse_core_args(core, argv)
    command = options.pop("command")
    if command == "schema":
        print(json.dumps(core.FINDINGS_SCHEMA, indent=2))
        return 0
    operation = options.pop("func")
    try:
        if command == "record":
            with open(options.pop("input"), encoding="utf-8") as handle:
                options["incoming"] = core.validate_finding_payload(json.load(handle))
        elif command == "verify":
            path = options["skipped"]
            options["skipped"] = {}
            if path:
                with open(path, encoding="utf-8") as handle:
                    payload = json.load(handle)
                skips = payload.get("skipped") if isinstance(payload, dict) else None
                options["skipped"] = core.checked_skips(
                    skips, f"{path}: expected a JSON object with a 'skipped' object of finding id to reason"
                )
        status, response = operation(options.pop("state"), **options)
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 2 if isinstance(error, core.StartError) else 1
    print(json.dumps(response, indent=2))
    return status
