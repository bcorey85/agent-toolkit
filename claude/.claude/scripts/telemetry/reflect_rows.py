#!/usr/bin/env python3
"""reflect_rows.py: log, catch, list, outcome and count the violations /reflect reports and the ones the user catches.

usage: reflect_rows.py log [--stopped] [--branch <name>] [--repo <path>]     (violations JSON on stdin)
       reflect_rows.py catch [--branch <name>] [--repo <path>]               (violations JSON on stdin)
       reflect_rows.py list [--branch <name>] [--repo <path>]
       reflect_rows.py outcome --id <id> fixed|declined [--repo <path>]
       reflect_rows.py counts [--violations]
       reflect_rows.py classes
       reflect_rows.py classify <slug> <id>...
       reflect_rows.py approve <proposed name>

log reads {"findings": [{"section", "file", "line", "component", "pattern", "detail", "failure_class", "reason",
"finding_id"}]}, where finding_id is given only to report an open violation again. failure_class is an approved slug or
no-class-fits, which also needs "proposed_class" and "closest_class_problem". It writes one run row and one row per
violation, and prints id, category and file:line per violation. --stopped writes a run row for a run that judged
nothing. catch takes the same JSON, without finding_id, for violations the user caught: it writes no run row.
--branch records or lists that branch in place of the checked-out one.

list prints the branch's violations. outcome records that one was fixed or declined; a newly declined one is also sent
to agent-evals' sightings ledger. counts groups every repo's violations by failure class, the user's catches apart.
classes prints the approved classes and the proposed names. classify sets the class of logged violations. approve,
run by the user, adds a proposed name to the approved list and moves its violations under it.

Exit 0 on success, 2 for bad input with nothing written, 4 for a failed read or append, with the reason on stderr.
"""

import argparse
import collections
import json
import pathlib
import re
import secrets
import sys
from typing import NamedTuple

TELEMETRY_DIR = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(TELEMETRY_DIR.parent / "lib")]
import branch_identity
import failure_classes
import loop_end
import review_findings_file
import review_row_logger
import script_utils
import telemetry_stream
from reflect_classes import run_approve, run_classes, run_classify, run_counts
from reflect_store import (
    DECLINED,
    FINDING_KIND,
    FIXED,
    OPEN,
    SOURCE_REFLECT,
    SOURCE_USER,
    USER_CATCH_MARK,
    BadInputError,
    FailedError,
    class_names,
    class_of,
    read_stored_rows,
    required_classes,
    source_of,
    stored_classes,
)

GATE = "reflect"
TEXT_ROW_TYPE = "finding_text"
PROPOSAL_FIELDS = ("proposed_class", "closest_class_problem")
SIGHTING_SOURCE = "declined /reflect violation"
SIGHTING_TIMEOUT_SECONDS = 30
ALLOWED_CHANGES = {OPEN: (FIXED, DECLINED), DECLINED: (FIXED,), FIXED: ()}
COMPONENT = re.compile(r"(agent|skill|script|shared|rule|method)/[a-z0-9][a-z0-9._-]*")
COPIED_FIELDS = ("finding_id", "run_id", "category", "component", "file", "line", "branch", "source")
EXIT_BAD_INPUT = 2
EXIT_FAILED = 4


class Violation(NamedTuple):
    category: str
    component: str
    file: str
    line: int
    pattern: str
    detail: str
    finding_id: str | None
    source: str
    failure_class: str
    reason: str
    proposed_class: str | None
    closest_class_problem: str | None


# ---- reads


def category_slug(section):
    name = section.split(":")[0].strip().lower()
    return re.sub(r"[^a-z0-9]+", "-", name).strip("-")


def engineering_path():
    return script_utils.agent_evals_dir() / "ENGINEERING.md"


def current_sections():
    """{category slug: heading name} of every heading below the title. Raises OSError."""
    lines = engineering_path().read_text(encoding="utf-8").splitlines()
    fenced = script_utils.fenced_line_indexes(lines)
    sections = {}
    for index, line in enumerate(lines):
        heading = None if index in fenced else script_utils.MARKDOWN_HEADING.match(line)
        if heading is None or len(heading.group(1)) < 2:
            continue

        name = heading.group(2).split(":")[0].strip()
        sections[category_slug(name)] = name
    return sections


def logged_violations(root):
    """{finding id: newest row} of the violations logged for the repo of `root`."""
    rows, _skipped = read_stored_rows()
    return repo_violations(rows, root)


def repo_violations(rows, root):
    repo_name = script_utils.repo_name(root)
    repo_rows = [row for row in rows if row.get("repo") == repo_name]
    latest = review_findings_file.latest_findings(repo_rows, FINDING_KIND)
    return {row["finding_id"]: row for row in latest if row.get("finding_id")}


def current_branch_or_none(root):
    try:
        return branch_identity.branch_of(root)
    except (branch_identity.BranchUnresolvedError, OSError, ValueError) as error:
        print(f"reflect_rows: branch: {error}", file=sys.stderr)
        return None


def required_repo_root(repo):
    root = script_utils.repo_root(repo) if pathlib.Path(repo).is_dir() else None
    if root is None:
        raise BadInputError(f"{repo} is not inside a git work tree")
    return root


# ---- writes


def send_reflect_row(directory, kind, fields, desc_argument=None):
    """None when the row was written, else the logger's stderr."""
    arguments = [f"kind={kind}", f"gate={GATE}", "strict=1"]
    arguments.extend(f"{key}={value}" for key, value in fields.items())
    if desc_argument:
        arguments.append(desc_argument)
    return review_row_logger.finding_failure_stderr(arguments, directory)


# ---- log


def is_one_line(value):
    return isinstance(value, str) and bool(value.strip()) and len(value.splitlines()) == 1


def class_problems(finding, classes):
    problems = []
    reason = finding.get("reason")
    if not is_one_line(reason):
        problems.append(f"reason {reason!r} is not one line of text")

    slug = finding.get("failure_class")
    valid = [*classes, failure_classes.NO_CLASS_FITS]
    if slug not in valid:
        problems.append(f"failure_class {slug!r} is not one of: {', '.join(valid)}")
        return problems

    if slug != failure_classes.NO_CLASS_FITS:
        extra = [field for field in PROPOSAL_FIELDS if finding.get(field) is not None]
        problems.extend(f"{field} belongs only with {failure_classes.NO_CLASS_FITS}" for field in extra)
        return problems

    for field in PROPOSAL_FIELDS:
        if not is_one_line(finding.get(field)):
            problems.append(f"{field} {finding.get(field)!r} is not one line of text")

    proposed = finding.get("proposed_class")
    if is_one_line(proposed):
        approved = failure_classes.approved_slug(classes, proposed)
        if approved is not None:
            problems.append(f"proposed_class {proposed!r} is already the approved class {approved}")
    return problems


def finding_problems(finding, sections, classes):
    if not isinstance(finding, dict):
        return ["is not an object"]

    problems = []
    section = finding.get("section")
    if not isinstance(section, str) or category_slug(section) not in sections:
        problems.append(f"section {section!r} is not a current section (current: {', '.join(sections.values())})")
    component = finding.get("component")
    if not isinstance(component, str) or not COMPONENT.fullmatch(component):
        form = "<agent|skill|script|shared|rule|method>/<name>, the name in lower-case letters, digits, '.', '_' or '-'"
        problems.append(f"component {component!r} is not {form}")
    line = finding.get("line")
    if not script_utils.is_int(line) or line < 1:
        problems.append(f"line {line!r} is not a positive whole number")
    file_path = finding.get("file")
    if not is_one_line(file_path):
        problems.append(f"file {file_path!r} is not a one-line path")
    pattern = finding.get("pattern")
    if not is_one_line(pattern):
        problems.append(f"pattern {pattern!r} is not one line of text")
    if not isinstance(finding.get("detail"), str):
        problems.append("detail is not text")
    if not isinstance(finding.get("finding_id", ""), str):
        problems.append("finding_id is not text")
    problems.extend(class_problems(finding, classes))
    return problems


def reuse_problem(finding_id, logged, branch):
    row = logged.get(finding_id)
    if row is None:
        return f"finding_id {finding_id} is not a violation logged in this repo"
    if row.get("branch") != branch:
        return f"finding_id {finding_id} was logged on branch {row.get('branch')}"
    if row.get("outcome") != OPEN:
        return f"finding_id {finding_id} is {row.get('outcome')}, not open"
    return None


def violation_of(finding, source):
    return Violation(
        category=category_slug(finding["section"]),
        component=finding["component"],
        file=finding["file"].removeprefix("./"),
        line=finding["line"],
        pattern=finding["pattern"],
        detail=finding["detail"],
        finding_id=finding.get("finding_id") or None,
        source=source,
        failure_class=finding["failure_class"],
        reason=finding["reason"],
        proposed_class=finding.get("proposed_class"),
        closest_class_problem=finding.get("closest_class_problem"),
    )


def reported_findings(text):
    try:
        payload = json.loads(text)
    except ValueError as error:
        raise BadInputError(f"stdin is not JSON: {error}") from error

    findings = payload.get("findings") if isinstance(payload, dict) else None
    if not isinstance(findings, list):
        raise BadInputError('stdin is not an object with a "findings" list')
    return findings


def checked_violations(findings, root, branch, new_source):
    """The violations to log, or BadInputError naming every problem."""
    if not findings:
        return []

    try:
        sections = current_sections()
    except OSError as error:
        raise FailedError(f"could not read {engineering_path()}: {error}") from error

    classes = required_classes()
    problems = []
    logged = None
    for number, finding in enumerate(findings, start=1):
        found = finding_problems(finding, sections, classes)
        finding_id = finding.get("finding_id") if isinstance(finding, dict) else None
        if finding_id and isinstance(finding_id, str):
            if logged is None:
                logged = logged_violations(root)
            reuse = reuse_problem(finding_id, logged, branch)
            if reuse:
                found.append(reuse)
        problems.extend(f"finding {number}: {problem}" for problem in found)

    if problems:
        raise BadInputError("\n".join(problems))
    violations = []
    for finding in findings:
        finding_id = finding.get("finding_id")
        # A violation reported again keeps who found it first: the newest row per id is the one counted.
        source = source_of(logged[finding_id]) if finding_id else new_source
        violations.append(violation_of(finding, source))
    return violations


def store_reason(root, finding_id, violation):
    """Writes the prose about a violation's class, only with the text switch on. A lost row never fails the
    violation."""
    if not script_utils.telemetry_switch_on():
        return

    row = {"finding_id": finding_id, "reason": violation.reason}
    if violation.failure_class == failure_classes.NO_CLASS_FITS:
        row["proposed_class"] = violation.proposed_class
        row["closest_class_problem"] = violation.closest_class_problem
    done = telemetry_stream.append_row(TEXT_ROW_TYPE, row, cwd=root, strict=True)
    if done.returncode != 0:
        print(f"reflect_rows: reason not stored for {finding_id}: {done.stderr.strip()}", file=sys.stderr)


def append_violation(root, run_id, finding_id, violation, branch):
    fields = {
        "finding_id": finding_id,
        "category": violation.category,
        "component": violation.component,
        "file": violation.file,
        "line": violation.line,
        "outcome": OPEN,
        "source": violation.source,
        "failure_class": violation.failure_class,
    }
    if run_id is not None:
        fields["run_id"] = run_id
    if branch:
        fields["branch"] = branch
    desc_argument = None
    if violation.finding_id is None:
        desc_argument = review_row_logger.desc_word(violation.pattern, violation.detail)
    return send_reflect_row(root, "finding", fields, desc_argument)


def report_not_logged(violation, reason):
    location = f"{violation.file}:{violation.line}"
    print(f"reflect_rows: not logged: {violation.category} {location}: {reason.strip()}", file=sys.stderr)


def append_violations(root, violations, branch, run_id=None):
    """Appends each violation and prints its line; the exit code. `branch` is None to record the checked-out one."""
    exit_code = 0
    for violation in violations:
        finding_id = violation.finding_id or secrets.token_hex(8)
        problem = append_violation(root, run_id, finding_id, violation, branch)
        if problem is not None:
            report_not_logged(violation, problem)
            exit_code = EXIT_FAILED
            continue
        store_reason(root, finding_id, violation)
        print(finding_id, violation.category, f"{violation.file}:{violation.line}", sep="\t")
    return exit_code


def send_run_row(directory, run_id, n_findings, branch):
    fields = {"run_id": run_id, "n_findings": n_findings}
    if branch:
        fields["branch"] = branch
    return send_reflect_row(directory, "run", fields)


def log_stopped_run(repo, branch):
    if not pathlib.Path(repo).is_dir():
        raise BadInputError(f"{repo} is not a directory")

    directory = script_utils.repo_root(repo) or pathlib.Path(repo)
    problem = send_run_row(directory, secrets.token_hex(8), "null", branch)
    if problem is not None:
        raise FailedError(f"the run was not logged: {problem.strip()}")
    return 0


def run_log(args):
    if args.stopped:
        return log_stopped_run(args.repo, args.branch)

    root = required_repo_root(args.repo)
    findings = reported_findings(sys.stdin.read())
    branch = args.branch or current_branch_or_none(root)
    violations = checked_violations(findings, root, branch, SOURCE_REFLECT)

    run_id = secrets.token_hex(8)
    run_problem = send_run_row(root, run_id, len(violations), args.branch)
    if run_problem is not None:
        for violation in violations:
            report_not_logged(violation, run_problem)
        raise FailedError(f"the run was not logged: {run_problem.strip()}")

    return append_violations(root, violations, args.branch, run_id)


# ---- catch


def run_catch(args):
    root = required_repo_root(args.repo)
    findings = reported_findings(sys.stdin.read())
    if not findings:
        raise BadInputError("the findings list is empty: catch logs at least one violation")
    if any(isinstance(finding, dict) and finding.get("finding_id") for finding in findings):
        raise BadInputError("catch takes no finding_id: it logs new violations")

    branch = args.branch or current_branch_or_none(root)
    violations = checked_violations(findings, root, branch, SOURCE_USER)
    return append_violations(root, violations, args.branch)


# ---- list and outcome


def list_violations(args):
    root = required_repo_root(args.repo)
    branch = args.branch or current_branch_or_none(root)
    if branch is None:
        raise FailedError("the branch is unknown, so its violations cannot be listed")

    stored_rows, _skipped = read_stored_rows()
    logged = repo_violations(stored_rows, root)
    rows = [row for row in logged.values() if row.get("branch") == branch]
    classes = stored_classes(stored_rows)
    names = class_names()
    if names.problem:
        print(f"reflect_rows: {names.problem}", file=sys.stderr)

    text_path = review_findings_file.finding_text_path()
    try:
        texts = review_findings_file.read_finding_texts(text_path)
    except OSError as error:
        raise FailedError(f"could not read {text_path}: {error}") from error

    for row in rows:
        slug = class_of(row, classes)
        columns = [
            row["finding_id"],
            row.get("outcome"),
            row.get("category"),
            names.by_slug.get(slug, slug),
            f"{row.get('file')}:{row.get('line')}",
            row.get("component"),
        ]
        text = texts.get(row["finding_id"])
        if source_of(row) == SOURCE_USER:
            # The text column stays in place when there is no text.
            columns.extend([text or "", USER_CATCH_MARK])
        elif text:
            columns.append(text)
        print(*columns, sep="\t")
    return 0


def run_outcome(args):
    root = required_repo_root(args.repo)
    row = logged_violations(root).get(args.id)
    if row is None:
        raise BadInputError(f"{args.id} is not a violation logged in this repo")

    if row.get("outcome") == args.outcome:
        print("unchanged")
        return 0

    sighting_note = change_outcome(root, row, args.outcome)
    if sighting_note:
        print(f"reflect_rows: {sighting_note}", file=sys.stderr)
    return 0


def change_outcome(root, row, outcome):
    """Appends the new outcome of a logged violation. Returns why a decline could not be sent as a sighting, else
    None."""
    finding_id = row["finding_id"]
    current = row.get("outcome")
    if outcome not in ALLOWED_CHANGES.get(current, ()):
        raise BadInputError(f"{finding_id} is {current} and cannot become {outcome}")

    fields = {key: row[key] for key in COPIED_FIELDS if row.get(key) is not None}
    fields["outcome"] = outcome
    problem = send_reflect_row(root, "finding", fields)
    if problem is not None:
        raise FailedError(f"the outcome of {finding_id} was not logged: {problem.strip()}")

    if outcome == DECLINED:
        return send_sighting(row)
    return None


def send_sighting(row):
    """Sends a declined violation's pattern to agent-evals' sightings ledger. Returns why that failed, else None:
    also with the text switch off, no stored text, or no agent-evals on this machine."""
    if not script_utils.telemetry_switch_on():
        return None

    finding_id = row["finding_id"]
    failure = f"no sighting recorded for {finding_id}"
    try:
        texts = review_findings_file.stored_finding_texts(review_findings_file.finding_text_path())
    except OSError as error:
        return f"{failure}: {error}"

    text = texts.get(finding_id)
    if text is None:
        return None

    # The first line is the pattern; the rest is detail.
    pattern = text.strip().splitlines()[0]
    # The ledger's component names use hyphens where a script's file name has underscores.
    component = str(row.get("component")).replace("_", "-")
    arguments = ["sighting", "--components", component]
    arguments += ["--source", SIGHTING_SOURCE, "--evidence", finding_id, "--", pattern]
    try:
        finished = script_utils.run_agent_evals(
            "gh_queue.py",
            arguments,
            FailedError,
            cwd=script_utils.agent_evals_dir(),
            timeout=SIGHTING_TIMEOUT_SECONDS,
        )
    except FileNotFoundError:
        return None
    except (FailedError, OSError) as error:
        return f"{failure}: {error}"

    if finished.returncode != 0:
        return f"{failure}: {script_utils.failed_run_message('gh_queue.py', finished)}"
    return None


# ---- ids and outcomes of a fix loop


def attach_reflect_ids(items, root, branch):
    """Sets reflect_id on each seeded item that sits alone on the file and line of exactly one open violation."""
    branch = branch or current_branch_or_none(root)
    if branch is None:
        return
    try:
        logged = logged_violations(root)
    except FailedError as error:
        print(f"reflect_rows: no reflect_id attached: {error}", file=sys.stderr)
        return

    open_ids = collections.defaultdict(list)
    for row in logged.values():
        if row.get("branch") == branch and row.get("outcome") == OPEN:
            open_ids[(row.get("file"), row.get("line"))].append(row["finding_id"])

    items_at = collections.Counter(loop_end.place_of(item) for item in items)
    for item in items:
        place = loop_end.place_of(item)
        candidates = open_ids.get(place, [])
        if item.get("reflect_id") or items_at[place] > 1 or len(candidates) != 1:
            continue
        item["reflect_id"] = candidates[0]


def settled_outcome(result):
    """The outcome a loop-end finding settles, or None when it leaves the violation as it is."""
    if result is None:
        return None
    if result["status"] == loop_end.FIXED:
        return FIXED
    if result["status"] == loop_end.REJECTED and result.get("ruled_by") == loop_end.RULED_BY_USER:
        return DECLINED
    return None


def record_outcomes(items, state):
    """Records what a finished fix loop settled for each seeded item with a reflect_id; returns the report notes."""
    reflect_items = [item for item in items if item.get("reflect_id")]
    if not reflect_items:
        return []
    try:
        root = required_repo_root(state["repo"])
        logged = logged_violations(root)
    except (BadInputError, FailedError) as error:
        return [f"reflect outcomes not recorded: {error}"]

    notes = []
    for item in reflect_items:
        finding_id = item["reflect_id"]
        row = logged.get(finding_id)
        if row is None:
            notes.append(f"reflect_id {finding_id} matches no logged violation")
            continue

        result = loop_end.result_at(state["findings"], item["file"], item["line"], item["title"])
        outcome = settled_outcome(result)
        if outcome is None:
            if row.get("outcome") == OPEN:
                notes.append(f"violation {finding_id} stays open")
            continue
        if outcome == row.get("outcome"):
            continue

        try:
            sighting_note = change_outcome(root, row, outcome)
        except (BadInputError, FailedError) as error:
            notes.append(str(error))
            continue
        if sighting_note:
            notes.append(sighting_note)
        logged[finding_id] = {**row, "outcome": outcome}
    return notes


# ---- command line


def reflect_parser():
    repo_option = argparse.ArgumentParser(add_help=False)
    repo_option.add_argument("--repo", default=".", help="the audited repo (default: the current directory)")

    parser = argparse.ArgumentParser(prog="reflect_rows.py", description="The rows of /reflect runs.")
    verbs = parser.add_subparsers(required=True)

    branch_option = argparse.ArgumentParser(add_help=False)
    branch_option.add_argument("--branch", help="the violations' branch (default: the checked-out one)")
    branch_parents = [repo_option, branch_option]

    log_verb = verbs.add_parser("log", parents=branch_parents, help="log a run and its violations")
    log_verb.add_argument("--stopped", action="store_true", help="log a run that stopped early")
    log_verb.set_defaults(run=run_log)

    catch_verb = verbs.add_parser("catch", parents=branch_parents, help="log violations the user caught")
    catch_verb.set_defaults(run=run_catch)

    list_verb = verbs.add_parser("list", parents=branch_parents, help="print a branch's violations")
    list_verb.set_defaults(run=list_violations)

    outcome_verb = verbs.add_parser("outcome", parents=[repo_option], help="record that one was fixed or declined")
    outcome_verb.add_argument("--id", required=True)
    outcome_verb.add_argument("outcome", choices=(FIXED, DECLINED))
    outcome_verb.set_defaults(run=run_outcome)

    counts_verb = verbs.add_parser("counts", help="count violations by failure class")
    counts_verb.add_argument("--violations", action="store_true", help="list each class's violations and reasons")
    counts_verb.set_defaults(run=run_counts)

    classes_verb = verbs.add_parser("classes", help="print the approved classes and the proposed names")
    classes_verb.set_defaults(run=run_classes)

    classify_verb = verbs.add_parser("classify", help="set the class of logged violations")
    classify_verb.add_argument("slug")
    classify_verb.add_argument("ids", nargs="+", metavar="id")
    classify_verb.set_defaults(run=run_classify)

    approve_verb = verbs.add_parser("approve", help="add a proposed name to the approved classes")
    approve_verb.add_argument("name", metavar="proposed name")
    approve_verb.set_defaults(run=run_approve)
    return parser


def main(argv):
    args = reflect_parser().parse_args(argv)
    try:
        return args.run(args)
    except BadInputError as error:
        print(f"reflect_rows: {error}", file=sys.stderr)
        return EXIT_BAD_INPUT
    except FailedError as error:
        print(f"reflect_rows: {error}", file=sys.stderr)
        return EXIT_FAILED


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
