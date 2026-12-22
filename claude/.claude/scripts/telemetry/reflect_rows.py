#!/usr/bin/env python3
"""reflect_rows.py: log, catch, list, outcome and count the violations /reflect reports and the ones the user catches.

usage: reflect_rows.py log [--stopped] [--repo <path>]     (the violations JSON is read from stdin)
       reflect_rows.py catch [--repo <path>]               (the violations JSON is read from stdin)
       reflect_rows.py list [--repo <path>]
       reflect_rows.py outcome --id <id> fixed|declined [--repo <path>]
       reflect_rows.py counts

log reads {"findings": [{"section", "file", "line", "component", "pattern", "detail", "finding_id"}]}, where
finding_id is given only to report an open violation again. It writes one run row and one row per violation, and
prints id, category and file:line per violation. --stopped writes a run row for a run that judged nothing. catch takes
the same JSON, without finding_id, for violations the user caught: it writes no run row.

list prints the current branch's violations. outcome records that one was fixed or declined; a newly declined one is
also sent to agent-evals' sightings ledger. counts covers every repo in the file, the user's catches apart.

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
import loop_end
import review_findings_file
import review_row_logger
import script_utils

RUN_KIND = "reflect-run"
FINDING_KIND = "reflect-finding"
GATE = "reflect"
OPEN = "open"
FIXED = "fixed"
DECLINED = "declined"
SOURCE_REFLECT = "reflect"
SOURCE_USER = "user"
SIGHTING_SOURCE = "declined /reflect violation"
SIGHTING_TIMEOUT_SECONDS = 30
ALLOWED_CHANGES = {OPEN: (FIXED, DECLINED), DECLINED: (FIXED,), FIXED: ()}
COMPONENT = re.compile(r"(agent|skill|script|shared|rule|method)/[a-z0-9][a-z0-9._-]*")
COPIED_FIELDS = ("finding_id", "run_id", "category", "component", "file", "line", "branch", "source")
COUNT_COLUMNS = ("category", "violations", "per run", FIXED, DECLINED, OPEN)
USER_COUNT_COLUMNS = ("category", "violations", FIXED, DECLINED, OPEN)
USER_CATCH_MARK = "caught by the user"
EXIT_BAD_INPUT = 2
EXIT_FAILED = 4


class BadInputError(Exception):
    """The command's input is wrong; nothing was written."""


class FailedError(Exception):
    """A read or an append failed."""


class Violation(NamedTuple):
    category: str
    component: str
    file: str
    line: int
    pattern: str
    detail: str
    finding_id: str | None
    source: str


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


def read_stored_rows():
    """(rows, skipped line count) of the findings file; a missing file holds neither."""
    path = review_findings_file.findings_path()
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return [], 0
    except OSError as error:
        raise FailedError(f"could not read {path}: {error}") from error

    return script_utils.parse_jsonl(text)


def source_of(row):
    """Who found the violation; rows logged before the field existed are /reflect's."""
    return row.get("source") or SOURCE_REFLECT


def logged_violations(root):
    """{finding id: newest row} of the violations logged for the repo of `root`."""
    rows, _skipped = read_stored_rows()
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


def finding_problems(finding, sections):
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
    if not isinstance(file_path, str) or not file_path.strip() or len(file_path.splitlines()) != 1:
        problems.append(f"file {file_path!r} is not a one-line path")
    pattern = finding.get("pattern")
    if not isinstance(pattern, str) or not pattern.strip() or len(pattern.splitlines()) != 1:
        problems.append(f"pattern {pattern!r} is not one line of text")
    if not isinstance(finding.get("detail"), str):
        problems.append("detail is not text")
    if not isinstance(finding.get("finding_id", ""), str):
        problems.append("finding_id is not text")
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

    problems = []
    logged = None
    for number, finding in enumerate(findings, start=1):
        found = finding_problems(finding, sections)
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


def append_violation(root, run_id, finding_id, violation):
    fields = {
        "finding_id": finding_id,
        "category": violation.category,
        "component": violation.component,
        "file": violation.file,
        "line": violation.line,
        "outcome": OPEN,
        "source": violation.source,
    }
    if run_id is not None:
        fields["run_id"] = run_id
    desc_argument = None
    if violation.finding_id is None:
        desc_argument = review_row_logger.desc_word(violation.pattern, violation.detail)
    return send_reflect_row(root, "finding", fields, desc_argument)


def report_not_logged(violation, reason):
    location = f"{violation.file}:{violation.line}"
    print(f"reflect_rows: not logged: {violation.category} {location}: {reason.strip()}", file=sys.stderr)


def append_violations(root, violations, run_id=None):
    """Appends each violation and prints its line; the exit code."""
    exit_code = 0
    for violation in violations:
        finding_id = violation.finding_id or secrets.token_hex(8)
        problem = append_violation(root, run_id, finding_id, violation)
        if problem is not None:
            report_not_logged(violation, problem)
            exit_code = EXIT_FAILED
            continue
        print(finding_id, violation.category, f"{violation.file}:{violation.line}", sep="\t")
    return exit_code


def log_stopped_run(repo):
    if not pathlib.Path(repo).is_dir():
        raise BadInputError(f"{repo} is not a directory")

    directory = script_utils.repo_root(repo) or pathlib.Path(repo)
    problem = send_reflect_row(directory, "run", {"run_id": secrets.token_hex(8), "n_findings": "null"})
    if problem is not None:
        raise FailedError(f"the run was not logged: {problem.strip()}")
    return 0


def run_log(args):
    if args.stopped:
        return log_stopped_run(args.repo)

    root = required_repo_root(args.repo)
    findings = reported_findings(sys.stdin.read())
    branch = current_branch_or_none(root)
    violations = checked_violations(findings, root, branch, SOURCE_REFLECT)

    run_id = secrets.token_hex(8)
    run_problem = send_reflect_row(root, "run", {"run_id": run_id, "n_findings": len(violations)})
    if run_problem is not None:
        for violation in violations:
            report_not_logged(violation, run_problem)
        raise FailedError(f"the run was not logged: {run_problem.strip()}")

    return append_violations(root, violations, run_id)


# ---- catch


def run_catch(args):
    root = required_repo_root(args.repo)
    findings = reported_findings(sys.stdin.read())
    if not findings:
        raise BadInputError("the findings list is empty: catch logs at least one violation")
    if any(isinstance(finding, dict) and finding.get("finding_id") for finding in findings):
        raise BadInputError("catch takes no finding_id: it logs new violations")

    branch = current_branch_or_none(root)
    violations = checked_violations(findings, root, branch, SOURCE_USER)
    return append_violations(root, violations)


# ---- list and outcome


def list_violations(args):
    root = required_repo_root(args.repo)
    branch = current_branch_or_none(root)
    if branch is None:
        raise FailedError("the branch is unknown, so its violations cannot be listed")

    rows = [row for row in logged_violations(root).values() if row.get("branch") == branch]
    text_path = review_findings_file.finding_text_path()
    try:
        texts = review_findings_file.read_finding_texts(text_path)
    except OSError as error:
        raise FailedError(f"could not read {text_path}: {error}") from error

    for row in rows:
        columns = [
            row["finding_id"],
            row.get("outcome"),
            row.get("category"),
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


# ---- counts


def count_line(name, violations, counted_runs):
    """One table row. With counted_runs None it has no per-run column."""
    outcomes = [row.get("outcome") for row in violations]
    columns = [name, len(violations)]
    if counted_runs is not None:
        rate = f"{len(violations) / counted_runs:.2f}" if counted_runs else "-"
        columns.append(rate)
    columns += [outcomes.count(FIXED), outcomes.count(DECLINED), outcomes.count(OPEN)]
    return "\t".join(str(column) for column in columns)


def print_table(header, violations, sections, counted_runs=None):
    by_category = {}
    for row in violations:
        by_category.setdefault(str(row.get("category")), []).append(row)

    print("\t".join(header))
    for category, rows_of_category in sorted(by_category.items(), key=lambda entry: (-len(entry[1]), entry[0])):
        line = count_line(category, rows_of_category, counted_runs)
        if sections is not None and category not in sections:
            line += "\tnot a current section"
        print(line)
    print(count_line("total", violations, counted_runs))


def run_counts(_args):
    rows, skipped = read_stored_rows()
    runs = [row for row in rows if row.get("kind") == RUN_KIND]
    stopped_runs = sum(1 for row in runs if row.get("n_findings") is None)
    counted_runs = len(runs) - stopped_runs

    violations = review_findings_file.latest_findings(rows, FINDING_KIND)
    reflect_violations = [row for row in violations if source_of(row) == SOURCE_REFLECT]
    user_catches = [row for row in violations if source_of(row) == SOURCE_USER]

    try:
        sections = current_sections()
    except FileNotFoundError:
        sections = None
    except OSError as error:
        raise FailedError(f"could not read {engineering_path()}: {error}") from error

    print(f"counted runs: {counted_runs}")
    print(f"stopped early: {stopped_runs}")
    if sections is None:
        print(f"{engineering_path()} is missing, so no category is checked against it")
    print_table(COUNT_COLUMNS, reflect_violations, sections, counted_runs)
    if user_catches:
        print()
        print(f"{USER_CATCH_MARK} (not in the runs or rate above)")
        print_table(USER_COUNT_COLUMNS, user_catches, sections)
    if skipped:
        print(f"skipped unreadable lines: {skipped}")
    return 0


# ---- command line


def reflect_parser():
    repo_option = argparse.ArgumentParser(add_help=False)
    repo_option.add_argument("--repo", default=".", help="the audited repo (default: the current directory)")

    parser = argparse.ArgumentParser(prog="reflect_rows.py", description="The rows of /reflect runs.")
    verbs = parser.add_subparsers(required=True)

    log_verb = verbs.add_parser("log", parents=[repo_option], help="log a run and its violations")
    log_verb.add_argument("--stopped", action="store_true", help="log a run that stopped early")
    log_verb.set_defaults(run=run_log)

    catch_verb = verbs.add_parser("catch", parents=[repo_option], help="log violations the user caught")
    catch_verb.set_defaults(run=run_catch)

    list_verb = verbs.add_parser("list", parents=[repo_option], help="print this branch's violations")
    list_verb.set_defaults(run=list_violations)

    outcome_verb = verbs.add_parser("outcome", parents=[repo_option], help="record that one was fixed or declined")
    outcome_verb.add_argument("--id", required=True)
    outcome_verb.add_argument("outcome", choices=(FIXED, DECLINED))
    outcome_verb.set_defaults(run=run_outcome)

    counts_verb = verbs.add_parser("counts", help="count violations by category")
    counts_verb.set_defaults(run=run_counts)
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
