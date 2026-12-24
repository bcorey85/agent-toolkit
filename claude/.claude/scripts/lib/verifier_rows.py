#!/usr/bin/env python3
"""Plan-verifier verdict rows: the inputs a verifier is given, the checks on what it returns, and the logged rows.

Library: resolve_inputs, record_verdict.
CLI: verifier_rows.py record --repo <repo> --base <commit> --criteria <ticket|dir|plan> --report <file> [--branch <b>]
  Records the verifier's JSON reply or a legacy Markdown report and stores the verdict in the branch's state.
  `--branch` defaults to the branch of the checkout. Prints
  {"criteria": <result>, "gaps": n, "deferred": m, "unchecked": [{"item", "evidence"}],
  "waiting": [{"item", "evidence"}]}, where `unchecked` lists the kept `needs-manual` rows and `waiting` the rows whose
  proof has not run yet.
  Exit 0 done, 2 bad input, 4 write failure or branch unresolved (rows marked failed=["branch"]).
"""

import argparse
import functools
import json
import os
import pathlib
import re
import sys
import typing

LIB_DIR = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(LIB_DIR), str(LIB_DIR.parent / "telemetry")]
import branch_identity
import close_pass_boxes
import markdown_spans
import plan_format
import queue_ticket_text
import script_utils
import verifier_report
from review_row_vocab import (
    RESULT_NEEDS_CHANGES,
    RESULT_PASS,
)
from verifier_rows_store import (
    LEADING_MARKS,
    PENDING_RECORD,
    RESULT_NA,
    STATE_DIR_ENV,
    STATE_FOLDER,
    BranchChoice,
    CriteriaError,
    RowWriteError,
    VerdictRecord,
    begin_record,
    branch_for_rows,
    check_all,
    credit_problem,
    criteria_source,
    finding_prefix,
    grade_args,
    is_gap,
    log_rows,
    log_text,
    open_criteria_problem,
    open_requirements,
    other_criteria_problem,
    owed_items,
    row_labels,
    save_rows_state,
    state_path,
    state_rows,
    task_key,
    verdict_result,
    write_all,
)

__all__ = [
    "PENDING_RECORD",
    "RESULT_NA",
    "RESULT_NEEDS_CHANGES",
    "RESULT_PASS",
    "STATE_DIR_ENV",
    "STATE_FOLDER",
    "BranchChoice",
    "CriteriaError",
    "RowWriteError",
    "VerdictRecord",
    "begin_record",
    "branch_for_rows",
    "check_all",
    "credit_problem",
    "criteria_source",
    "finding_prefix",
    "grade_args",
    "is_gap",
    "log_rows",
    "log_text",
    "open_criteria_problem",
    "other_criteria_problem",
    "save_rows_state",
    "state_path",
    "state_rows",
    "verdict_result",
    "write_all",
]

VERDICTS = verifier_report.VERDICTS
NOT_VERDICTED = "not verdicted by plan-verifier"
LEADING_INT = re.compile(r"^\s*(\d+)")
PLAN_ONLY_MODE = "plan-only"
FOLDER_MODES = ("dir", PLAN_ONLY_MODE)
HASH_ISSUE_REF = re.compile(r"^#(\d+)$")
GITHUB_REMOTE = re.compile(r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?$")


class CriteriaInputs(typing.NamedTuple):
    """What a plan-verifier run is given. `ticket` and `plan` are paths (None when absent); `labels` are the ticket
    AC labels; `ids` the criteria-file ids."""

    ticket: str | None
    plan: str | None
    plan_rel: str
    labels: list
    owner: dict
    ids: list
    ac_texts: dict[str, list[str]]

    @property
    def known_labels(self):
        return dict.fromkeys([*self.ids, *self.labels])


run = functools.partial(script_utils.run_or_raise, error_type=CriteriaError)


def check_manual_sections(plan_text, name):
    """Raise PlanFormatError on a Manual Verification section or a moved Phase Status line that does not parse."""
    plan_format.manual_verification(plan_text, name)
    plan_format.moved_phases(plan_text, name)


# ---------- inputs ----------


def criteria_target(target, top):
    """Give the directory resolver a folder for a ticket or plan file. Never let an explicit ticket path
    fall through to the branch's ticket, or select a different ticket in the same folder."""
    if not target:
        return target
    candidate = top.absolute() / target
    if candidate.name.endswith(plan_format.TICKET_FILE_NAME):
        if not candidate.is_file() or plan_format.ticket_beside(candidate) != candidate:
            raise CriteriaError(f"{candidate}: not the ticket of this task directory")
        return str(candidate.parent)
    if not candidate.exists() and pathlib.Path(target).exists():
        candidate = pathlib.Path.cwd() / target
    if candidate.name in plan_format.PLAN_FILE_NAMES and candidate.is_file():
        return str(candidate.parent)
    return str(candidate) if candidate.is_dir() else target


def ticket_only_steps(ticket_path):
    """The exit-4 steps that put a ticket at `ticket_path`: GitHub issues through queue_ticket.py, any other ticket
    through the Jira ticket file."""
    return (
        "no plan or task dir found. Ticket-only: for GitHub issues run "
        f"`python3 ~/.claude/scripts/tools/queue_ticket.py {ticket_path} <issue>...`; for any other ticket, fetch "
        f"it per _shared/jira-ticket.md and write its raw fields to {ticket_path}. Then rerun; "
        "`--criteria ''` finds the branch's folder."
    )


def ticket_file_advice(resolver, top, steps_for=ticket_only_steps):
    """The exit-4 instruction: put the ticket in the folder the resolver's `--branch-home` names.
    `steps_for(ticket_path)` words the steps."""
    home = run(["bash", resolver, "--branch-home"], cwd=top)
    if home.returncode != 0:
        return (
            steps_for("<ticket file>") + f" The resolver could not name a folder for it "
            f"(exit {home.returncode}): {home.stderr.strip()}"
        )
    ticket_path = f"{home.stdout.strip()}/00-ticket.md"
    return steps_for(ticket_path)


def plan_only_inputs(task_dir):
    """(mode, ticket, plan) of a folder with `plan.md` and `acceptance-criteria.md` and no ticket."""
    plan = task_dir / plan_format.PLAN_ONLY_PLAN_NAME
    missing = plan_format.plan_author_criteria_missing(plan)
    if missing:
        raise CriteriaError(
            f"{task_dir}: no 00-ticket.md or *-00-ticket.md; missing for a plan-only run: " + " and ".join(missing)
        )
    return PLAN_ONLY_MODE, None, plan


def resolve_files(top, target):
    """(mode, ticket path|None, plan path|None) for `target`. Exit 3 of the resolver asks which; exit 4 gives the
    ticket-only steps."""
    resolver = script_utils.toolkit_script("RESOLVE_TASK_DIR_SCRIPT", "scripts/tools/resolve-task-dir.sh")
    done = run(["bash", resolver, criteria_target(target, top)], cwd=top)
    output = done.stdout.strip()
    code = done.returncode
    if code == 3:
        raise CriteriaError("several matches; ask which, and rerun with the answer:\n" + output)
    if code == 4:
        raise CriteriaError(ticket_file_advice(resolver, top) + "\n" + done.stderr.strip())
    if code not in (0, 5):
        raise CriteriaError(f"resolve-task-dir.sh exited {code}: {done.stderr.strip()}")
    if code == 5:
        flat = top / output
        return "flat", flat, flat

    task_dir = top / output
    plan_folder = plan_format.PlanFolder.of(task_dir)
    ticket = plan_folder.ticket
    if ticket is None:
        return plan_only_inputs(task_dir)
    spec = plan_folder.plan
    return "dir", ticket, spec if spec.is_file() else None


def default_issue_repo(top):
    """Default `owner/name` for bare GitHub issue numbers: GH_QUEUE_REPO, else the checkout's GitHub origin."""
    configured = os.environ.get("GH_QUEUE_REPO")
    if configured:
        return configured
    remote = script_utils.git_output(top, "remote", "get-url", "origin") or ""
    match = GITHUB_REMOTE.search(remote.strip())
    return match.group(1) if match else None


def issue_refs_from_target(top, target):
    """Normalized GitHub issue refs when `target` is not an existing path and every token is an issue ref; else None."""
    if not target or (top.absolute() / target).exists() or pathlib.Path(target).exists():
        return None
    tokens = [token for token in re.split(r"[\s,]+", target.strip()) if token]
    if not tokens:
        return None
    refs = []
    for token in tokens:
        hash_match = HASH_ISSUE_REF.match(token)
        normalized = hash_match.group(1) if hash_match else token
        if not queue_ticket_text.is_issue_ref(normalized):
            return None
        refs.append(normalized)
    return refs


def resolve_issue_inputs(top, refs):
    """CriteriaInputs read straight from GitHub issues without writing `00-ticket.md` into the repo.
    Issues without a criteria heading resolve with no required labels so plan-verifier verdicts still record."""
    default_repo = default_issue_repo(top)
    items = queue_ticket_text.read_issue_items("<criteria>", refs, default_repo)
    parsed_refs = [
        queue_ticket_text.parse_issue_ref("<criteria>", index, ref, default_repo)
        for index, ref in enumerate(refs, start=queue_ticket_text.FIRST_SOURCE_LINE)
    ]
    ticket_ref = ", ".join(ref.label for ref in parsed_refs)
    text = queue_ticket_text.ticket_text(items)
    owner = queue_ticket_text.checked_owner("<criteria>", text, items)
    criteria = [ac_text for item in items for ac_text in item.criteria]
    labels = [f"Ticket #{index}" for index in range(1, len(criteria) + 1)]
    ac_texts = {f"Ticket #{index}": [ac_text] for index, ac_text in enumerate(criteria, 1)}
    return CriteriaInputs(
        ticket=ticket_ref,
        plan=None,
        plan_rel=ticket_ref,
        labels=labels,
        owner=owner,
        ids=[],
        ac_texts=ac_texts,
    )


def resolve_inputs(repo, target):
    """The CriteriaInputs for `target` (ticket id or file, task dir, plan file, or GitHub issue ref(s); empty means
    the branch's ticket). Every source is read here, so a bad file fails before any model runs. Raises CriteriaError."""
    top = pathlib.Path(repo)
    issue_refs = issue_refs_from_target(top, target)
    if issue_refs is not None:
        try:
            return resolve_issue_inputs(top, issue_refs)
        except plan_format.PlanFormatError as error:
            raise CriteriaError(str(error)) from error
    try:
        mode, ticket_path, plan_path = resolve_files(top, target)
        return read_criteria(top, mode, ticket_path, plan_path)
    except plan_format.NoCriteriaHeadingError as error:
        raise CriteriaError(f"{error}; {plan_format.draft_criteria_step(ticket_path)}") from error
    except plan_format.PlanFormatError as error:
        raise CriteriaError(str(error)) from error


def read_criteria(top, mode, ticket_path, plan_path):
    plan_folder = plan_format.PlanFolder.for_run(ticket_path, plan_path, mode in FOLDER_MODES)
    criteria_path = plan_folder.criteria
    entries, manual_entries = plan_folder.criteria_entries
    labelled = plan_folder.labelled_criteria()
    ids = []
    if criteria_path is not None:
        if not entries and not manual_entries:
            raise CriteriaError(plan_format.no_criteria_message(criteria_path))
        ids = sorted({entry["id"] for entry in [*entries, *manual_entries]}, key=plan_format.ac_id_order)
    if plan_path is not None:
        check_manual_sections(plan_path.read_text(), str(plan_path))
    plan_file = plan_path or ticket_path
    ac_texts = {entry["label"]: [entry["text"]] for entry in labelled if entry["label"] not in ids}
    for entry in [*entries, *manual_entries]:
        ac_texts.setdefault(entry["id"], []).append(entry["text"])
    return CriteriaInputs(
        ticket=str(ticket_path) if ticket_path else None,
        plan=str(plan_path) if plan_path else None,
        plan_rel=script_utils.repo_relative(top.resolve(), plan_file) or str(plan_file),
        labels=[entry["label"] for entry in labelled],
        owner=plan_folder.owner(),
        ids=ids,
        ac_texts=ac_texts,
    )


# ---------- the verifier's rows ----------


def line_number_and_text(value):
    """(the line number, "") for an integer or a range like 12-20, which keeps its first number; (0, the text) for a
    `line` that starts with no number, such as a test name."""
    if value in (None, ""):
        return 0, ""
    if isinstance(value, int) and not isinstance(value, bool):
        return value, ""
    match = LEADING_INT.match(str(value))
    if not match:
        return 0, str(value).strip()
    return int(match.group(1)), ""


def canonical_fallback_item(item, fallback_ids):
    """Accept a ticket-prefixed AC only when the dispatch uses that criteria-file ID as the ticket label."""
    unwrapped = markdown_spans.unwrap_leading_span(item)
    prefix = re.match(rf"{LEADING_MARKS}(?i:ticket)(?:\s*/\s*|\s+)", unwrapped)
    if not prefix:
        return item
    label = markdown_spans.unwrap_leading_span(unwrapped[prefix.end() :])
    match = plan_format.AC_REFERENCE.match(label)
    if match is None or match["ticket"] or match.group() not in fallback_ids:
        return item
    return label


def labels_without_verdict_row(rows, labels):
    """Only a leading label owns the verdict. A ticket row can mention a separate criteria-file ID."""
    covered = set()
    for row in rows:
        covered.update(row_labels(row["item"], labels))
    return [label for label in labels if label not in covered]


def reply_rows(reply, declared_ids):
    """(rows, not_applicable) from a harness reply: a schema object, or {"text": report} parsed as the markdown report.
    Raises CriteriaError for any other shape."""
    if not isinstance(reply, dict):
        raise CriteriaError("the plan-verifier reply is not a JSON object")
    if isinstance(reply.get("rows"), list):
        if not isinstance(reply.get("not_applicable", False), bool):
            raise CriteriaError("`not_applicable` must be a boolean")
        rows = [dict(row) if isinstance(row, dict) else row for row in reply["rows"]]
        for index, row in enumerate(rows):
            if not isinstance(row, dict) or row.get("verdict") not in VERDICTS or not row.get("item"):
                raise CriteriaError(f"row {index} needs `item` and a verdict in {', '.join(VERDICTS)}")
            if not isinstance(row.get("evidence"), str):
                raise CriteriaError(f"row {index} needs `evidence` as text")
            if not isinstance(row.get("signoff", ""), str):
                raise CriteriaError(f"row {index}: `signoff` must be text")
            row["item"] = str(row["item"])
        collapsed = verifier_report.collapse_split_labels(rows, declared_ids)
        return collapsed, reply.get("not_applicable") is True
    if isinstance(reply.get("text"), str):
        try:
            rows = verifier_report.parse_report_rows(reply["text"], declared_ids)
        except ValueError as error:
            raise CriteriaError(f"the plan-verifier report cannot be read: {error}") from error
        return rows, not rows
    raise CriteriaError("the plan-verifier reply has neither `rows` nor `text`")


def normalized(rows, plan_rel):
    """The rows with `file` and `evidence` text, `line` an integer, and a gap with no file naming the plan. A `line`
    that holds no number becomes 0 and its text joins the evidence."""
    built = []
    for index, row in enumerate(rows):
        line, line_text = line_number_and_text(row.get("line"))
        row = {
            **row,
            "item": str(row["item"]),
            "evidence": str(row.get("evidence") or ""),
            "file": str(row.get("file") or ""),
            "line": line,
        }
        if row["verdict"] == "done" and not row["evidence"].strip():
            raise CriteriaError(
                f"row {index}: `{log_text(row['item'], 120)}` is marked done with empty `evidence`; "
                "give the output or the test that proves it, or use another verdict"
            )
        if row["verdict"] == "needs-manual" and not row["evidence"].strip():
            raise CriteriaError(
                f"row {index}: `{log_text(row['item'], 120)}` is marked needs-manual with empty `evidence`; "
                "say who checks it and why the verifier could not"
            )
        if line_text:
            row["evidence"] = f"{row['evidence']} (line given as `{line_text}`)".strip()
        if is_gap(row) and not row["file"]:
            row["file"] = plan_rel
        built.append(row)
    return built


def open_close_pass_rows(rows, plan_lines, plan_rel):
    """The `done` rows that name a close-pass phase of the plan whose criteria boxes are open. Raises CriteriaError
    when such a row exists and the plan does not parse. No plan, or no such row, gives []."""
    rows_by_number = {}
    for row in rows:
        if row["verdict"] != "done":
            continue
        number = close_pass_boxes.close_pass_row_number(row["item"])
        if number is not None:
            rows_by_number[number] = row
    if not rows_by_number or plan_lines is None:
        return []
    try:
        phases = close_pass_boxes.close_pass_phases(plan_lines, plan_rel)
    except plan_format.PlanFormatError as error:
        raise CriteriaError(str(error)) from error
    deferred = []
    for entry in phases:
        row = rows_by_number.get(entry["number"])
        if row is not None and close_pass_boxes.open_criteria_boxes(plan_lines, entry):
            deferred.append(row)
    return deferred


def checked_rows(reply, inputs, plan_lines):
    """(rows, deferred) from a plan-verifier reply. A reply that says no criteria are in scope is ([], []) only when
    no id or label is known: with ticket labels it is refused, and with ids alone each becomes `missing`.

    An id or ticket label with no row becomes a `missing` row. A `done` row for the plan's open close pass moves from
    `rows` to `deferred`. Raises CriteriaError for a malformed reply, rows beside `not_applicable`, or rows that
    break a row rule."""
    rows, not_applicable = reply_rows(reply, set(inputs.ids))
    if not_applicable and rows:
        raise CriteriaError("the plan-verifier sent `not_applicable` with rows: the gate had nothing to check")
    if not_applicable and not (inputs.ids or inputs.labels):
        return [], []
    if not_applicable and inputs.labels:
        raise CriteriaError("the plan-verifier said no criteria are in scope, but the ticket names some")
    if not rows and not not_applicable:
        raise CriteriaError("the plan-verifier sent no rows and did not say no criteria are in scope")
    rows = normalized(rows, inputs.plan_rel)
    fallback_ids = set(inputs.ids).intersection(inputs.labels) if inputs.ticket else set()
    if fallback_ids:
        for row in rows:
            row["item"] = canonical_fallback_item(row["item"], fallback_ids)
    deferred = open_close_pass_rows(rows, plan_lines, inputs.plan_rel)
    for absent in labels_without_verdict_row(rows, inputs.known_labels):
        rows.append(
            {"item": absent, "verdict": "missing", "file": inputs.plan_rel, "line": 0, "evidence": NOT_VERDICTED}
        )
    kept = [row for row in rows if not any(row is skipped for skipped in deferred)]
    return kept, deferred


def plan_lines_of(inputs):
    """The plan's lines, or None when the run has no plan. Raises CriteriaError when it cannot be read."""
    if not inputs.plan:
        return None
    return read_source(inputs.plan, "plan").splitlines()


def read_source(path, what):
    try:
        return pathlib.Path(path).read_text()
    except OSError as error:
        raise CriteriaError(f"{what} {path} cannot be read now: {error}") from error


# ---------- the logged rows ----------


def keep_waiting(rows, deferred, owed, inputs):
    """(rows, items still owed). An item once `waiting` is owed until a row gives it `done` or a signed `overridden`;
    a report that leaves it out or says `needs-manual` leaves it `waiting`."""
    labels = inputs.known_labels

    def name_of(item):
        matched = row_labels(item, labels)
        return next(iter(matched), item)

    reported_rows = [*rows, *deferred]
    proven = {
        name_of(row["item"]) for row in reported_rows if row["verdict"] in ("done", "overridden") and not is_gap(row)
    }
    still = {name_of(item): item for item in owed if name_of(item) not in proven}
    still.update({name_of(row["item"]): row["item"] for row in rows if row["verdict"] == verifier_report.WAITING})

    kept = []
    for row in rows:
        unsaid = row["verdict"] == "needs-manual" or row["evidence"] == NOT_VERDICTED
        if unsaid and name_of(row["item"]) in still:
            row = {**row, "verdict": verifier_report.WAITING}
        kept.append(row)
    reported = {name_of(row["item"]) for row in rows}
    for name, item in still.items():
        if name not in reported:
            left_out = {"item": item, "verdict": verifier_report.WAITING, "file": inputs.plan_rel, "line": 0}
            kept.append({**left_out, "evidence": NOT_VERDICTED})
    return kept, list(still.values())


def left_out_requirements(rows, deferred, requirements, inputs):
    """The earlier open `requirements` that this report does not name. Known labels always get a row, so these are what
    only the verifier's own words name, such as a requirement in a ticket comment."""
    labels = dict.fromkeys([*inputs.ids, *inputs.labels])
    named = {row["item"] for row in [*rows, *deferred]}
    return [item for item in requirements if not row_labels(item, labels) and item not in named]


def record_verdict(repo, branch, base, inputs, reply, *, report_id=None):
    """Check a plan-verifier reply, log its rows and store the verdict. `branch` is None when none resolves: the rows
    are then written with failed=["branch"]. Raises CriteriaError."""
    rows, deferred = checked_rows(reply, inputs, plan_lines_of(inputs))
    try:
        owed_before = owed_items(repo, branch)
        open_before = open_requirements(repo, branch, task_key(repo, inputs))
    except (OSError, ValueError) as error:
        raise RowWriteError(f"cannot read the stored criteria verdict: {error}") from error
    rows, owed = keep_waiting(rows, deferred, owed_before, inputs)
    left_out = left_out_requirements(rows, deferred, open_before, inputs)
    still_missing = {"verdict": "missing", "file": inputs.plan_rel, "line": 0, "evidence": NOT_VERDICTED}
    rows += [{"item": item, **still_missing} for item in left_out]
    not_applicable = not rows and not deferred
    result = verdict_result(rows, not_applicable)
    log_rows(repo, branch, base, inputs, rows, result, report_id=report_id, deferred=deferred, owed=owed)
    gaps = [row for row in rows if is_gap(row)]
    return VerdictRecord(rows, deferred, gaps, result, not_applicable, left_out)


# ---------- record ----------


def report_reply(path):
    """Accept JSON under the old .md name, but never interpret a broken .json file as Markdown
    or take an N/A marker from it."""
    text = read_source(path, "report")
    if pathlib.Path(path).suffix != ".json" and not text.lstrip().startswith("{"):
        return {"text": text}
    try:
        reply = json.loads(text)
    except json.JSONDecodeError as error:
        raise CriteriaError(f"{path}:{error.lineno}: expected one JSON object with `rows`: {error.msg}") from error
    if not isinstance(reply, dict) or not isinstance(reply.get("rows"), list):
        raise CriteriaError(f"{path}: expected one JSON object with a `rows` array")
    return reply


def rows_with_verdict(rows, verdict):
    return [{"item": row["item"], "evidence": row["evidence"]} for row in rows if row["verdict"] == verdict]


def record_report(args):
    """Record the verdict of the report `args` names; returns (the printed counts, the BranchChoice used)."""
    top = str(pathlib.Path(args.repo).resolve())
    inputs = resolve_inputs(top, args.criteria)
    reply = report_reply(args.report)
    choice = BranchChoice(args.branch, None) if args.branch else branch_for_rows(top)
    record = record_verdict(
        top, choice.name, args.base, inputs, reply, report_id=str(pathlib.Path(args.report).resolve())
    )
    counts = {
        "criteria": record.result,
        "gaps": len(record.gaps),
        "deferred": len(record.deferred),
        "unchecked": rows_with_verdict(record.rows, "needs-manual"),
        "waiting": rows_with_verdict(record.rows, verifier_report.WAITING),
    }
    for item in record.left_out:
        print(
            f"verifier_rows: not verdicted, still missing from an earlier report: {item}. Ask the verifier for a row "
            "with this item text",
            file=sys.stderr,
        )
    return counts, choice


def main(argv=None):
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    verbs = parser.add_subparsers(dest="verb", required=True)
    record = verbs.add_parser("record", help="log the plan-verifier rows and store the verdict")
    record.add_argument("--repo", required=True)
    record.add_argument("--base", required=True)
    record.add_argument(
        "--criteria",
        required=True,
        help="ticket id, ticket file (absolute or repo-relative), plan folder or plan; empty finds the branch's ticket",
    )
    record.add_argument("--report", required=True, help="verifier JSON object with rows, or a legacy Markdown report")
    record.add_argument("--branch", default=None, help="default: the branch of the checkout")
    args = parser.parse_args(argv)
    try:
        counts, choice = record_report(args)
    except RowWriteError as error:
        print(f"verifier_rows: {error}", file=sys.stderr)
        return branch_identity.UNRESOLVED_EXIT
    except (CriteriaError, ValueError) as error:
        print(f"verifier_rows: {error}", file=sys.stderr)
        return 2
    print(json.dumps(counts))
    if choice.problem:
        print(f"verifier_rows: branch unresolved, rows written with failed=[branch]: {choice.problem}", file=sys.stderr)
        return branch_identity.UNRESOLVED_EXIT
    return 0


if __name__ == "__main__":
    sys.exit(main())
