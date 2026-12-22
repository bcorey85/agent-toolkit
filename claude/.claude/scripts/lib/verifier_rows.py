#!/usr/bin/env python3
"""Plan-verifier verdict rows: the inputs a verifier is given, the checks on what it returns, and the logged rows.

Library: resolve_inputs, verifier_prompt, record_verdict, checklist; review/review_driver.py --criteria calls them.
CLI: verifier_rows.py record --repo <repo> --base <commit> --criteria <ticket|dir|plan> --report <file> [--branch <b>]
  Records the verifier's JSON reply or a legacy Markdown report and stores the verdict in the branch's state.
  `--branch` defaults to the branch of the checkout. Prints {"criteria": <result>, "gaps": n, "deferred": m}.
  Exit 0 done, 2 bad input, 4 write failure or branch unresolved (rows marked failed=["branch"]).
"""

import argparse
import functools
import json
import os
import pathlib
import re
import shutil
import sys
import typing

LIB_DIR = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(LIB_DIR), str(LIB_DIR.parent / "telemetry")]
import branch_identity
import close_pass_boxes
import gate_env
import markdown_spans
import numstat
import plan_format
import queue_ticket_text
import script_utils
import verifier_report
from review_row_vocab import (
    LEVEL_KEY,
    LEVELS,
    RESULT_NEEDS_CHANGES,
    RESULT_PASS,
    RULE_ID_KEY,
    RULE_ID_PATTERN,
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
    finding_prefix,
    grade_args,
    is_gap,
    log_rows,
    log_text,
    row_labels,
    save_rows_state,
    state_path,
    state_rows,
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
    "finding_prefix",
    "grade_args",
    "is_gap",
    "log_rows",
    "log_text",
    "save_rows_state",
    "state_path",
    "state_rows",
    "verdict_result",
    "write_all",
]

VERIFIER_OUTPUT_FOLDER = "verify-output"
VERDICTS = verifier_report.VERDICTS
VERDICT_SCHEMA = {
    "type": "object",
    "required": ["rows"],
    "properties": {
        "rows": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["item", "verdict", "evidence"],
                "properties": {
                    "item": {"type": "string"},
                    "verdict": {"enum": list(VERDICTS)},
                    "file": {"type": "string"},
                    "line": {"anyOf": [{"type": "integer"}, {"type": "string"}]},
                    "evidence": {"type": "string"},
                    "signoff": {"type": "string"},
                    LEVEL_KEY: {"enum": list(LEVELS)},
                    RULE_ID_KEY: {"type": "string", "pattern": RULE_ID_PATTERN},
                },
            },
        },
        "not_applicable": {"type": "boolean"},
    },
}
NOT_VERDICTED = "not verdicted by plan-verifier"
LEADING_INT = re.compile(r"^\s*(\d+)")
HOTSPOT_COUNT = 5
PLAN_ONLY_MODE = "plan-only"
ISSUE_MODE = "issue"
FOLDER_MODES = ("dir", PLAN_ONLY_MODE)
HASH_ISSUE_REF = re.compile(r"^#(\d+)$")
GITHUB_REMOTE = re.compile(r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?$")
VERIFIER_RUN_RULES = (
    "Run no test command that `criteria_dry_run.py --scoped-only` gives a `CLOSE_RUN_` line: the close run does; cite "
    "a verdict it has. Run the plan's other Automated Verification commands as written. Beyond those, run only the "
    "file of a covering test that the plan's commands do not run. Run no other test and no suite sweep of your own.",
    "Outside the plan's own commands, never run a test or command that snapshots, edits, creates or deletes files "
    "outside this checkout (the home config folders, sibling repos). A tool reading its own config (git, npm) is "
    "fine. A covering test file this forbids is not run: its AC can still be covered by reading the test; "
    "note that it was not run. A Manual Verification item whose command does this is human-only: do not run it.",
    "Run every command in the foreground and read its output from the call. Start no background run, and leave "
    "no process running when you report. A Manual Verification item that needs a process left running (a "
    "server, a watcher) is human-only: do not start it.",
    "Delete, move or kill nothing. Create no file yourself: your only write is a Manual Verification "
    "checkbox line, and command output you redirect to a file, which goes only under {output_dir}. Test runs "
    "keep the default TMPDIR: never set TMPDIR.",
    "An `Agent-run` item is yours: run it as its text says and record pass/fail with its output; never mark it "
    "human-only. Start that row's `item` with the plan line's words from the tag on, for example "
    "`**Agent-run**: time the import`.",
)


class CriteriaInputs(typing.NamedTuple):
    """What a plan-verifier run is given. `ticket` and `plan` are paths (None when absent); `labels` are the ticket
    AC labels; `ids` the criteria-file ids; `manual_count` the plan's open Manual Verification items."""

    mode: str
    ticket: str | None
    plan: str | None
    plan_rel: str
    criteria_path: str | None
    labels: list
    ticket_lines: list
    owner: dict
    ids: list
    manual_count: int
    criterion_texts: dict[str, list[str]]


run = functools.partial(script_utils.run_or_raise, error_type=CriteriaError)


def ticket_label(ticket):
    """The ticket as printed: its path, or `none (plan-only)` when the run has no ticket."""
    return ticket if ticket else "none (plan-only)"


def partition_manual_items(plan_text, name):
    """Unchecked items owed here and (phase, unchecked count) for every moved phase in Phase Status order."""
    parsed = plan_format.manual_verification(plan_text, name)
    moved = plan_format.moved_phases(plan_text, name)
    counts = dict.fromkeys((entry["number"] for entry in moved), 0)
    retained = []
    for item in parsed:
        if item["checked"]:
            continue
        if item["phase"] in counts:
            counts[item["phase"]] += 1
        else:
            retained.append({"text": item["text"], "humanOnly": item["humanOnly"]})
    return retained, [(entry, counts[entry["number"]]) for entry in moved]


def manual_items(plan_text, name):
    """Unchecked Manual Verification items this branch owes, tagged human-only from the heading or the item."""
    retained, _ = partition_manual_items(plan_text, name)
    return retained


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
    criteria = [criterion for item in items for criterion in item.criteria]
    labels = [f"Ticket #{index}" for index in range(1, len(criteria) + 1)]
    ticket_lines = [f"Ticket #{index}: {criterion}" for index, criterion in enumerate(criteria, 1)]
    criterion_texts = {f"Ticket #{index}": [criterion] for index, criterion in enumerate(criteria, 1)}
    return CriteriaInputs(
        mode=ISSUE_MODE,
        ticket=ticket_ref,
        plan=None,
        plan_rel=ticket_ref,
        criteria_path=None,
        labels=labels,
        ticket_lines=ticket_lines,
        owner=owner,
        ids=[],
        manual_count=0,
        criterion_texts=criterion_texts,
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
        ids = sorted({entry["id"] for entry in [*entries, *manual_entries]}, key=plan_format.criterion_id_order)
    manual_count = 0
    if plan_path is not None:
        manual_count = len(manual_items(plan_path.read_text(), str(plan_path)))
    plan_file = plan_path or ticket_path
    criterion_texts = {entry["label"]: [entry["text"]] for entry in labelled if entry["label"] not in ids}
    for entry in [*entries, *manual_entries]:
        criterion_texts.setdefault(entry["id"], []).append(entry["text"])
    return CriteriaInputs(
        mode=mode,
        ticket=str(ticket_path) if ticket_path else None,
        plan=str(plan_path) if plan_path else None,
        plan_rel=script_utils.repo_relative(top.resolve(), plan_file) or str(plan_file),
        criteria_path=None if criteria_path is None else str(criteria_path),
        labels=[entry["label"] for entry in labelled],
        ticket_lines=[f"{entry['label']}: {entry['text']}" for entry in labelled],
        owner=plan_folder.owner(),
        ids=ids,
        manual_count=manual_count,
        criterion_texts=criterion_texts,
    )


# ---------- the verifier's prompt ----------


def fresh_output_dir(repo):
    """An empty folder in this checkout's git dir for the plan-verifier's command output. The git dir keeps it out of
    `git status`, the diff and the tree fingerprint; each call empties it so no run's output outlives the next."""
    git_dir = run(["git", "rev-parse", "--absolute-git-dir"], cwd=repo, check=True).stdout.strip()
    output_dir = pathlib.Path(git_dir) / VERIFIER_OUTPUT_FOLDER
    shutil.rmtree(output_dir, ignore_errors=True)
    output_dir.mkdir(parents=True)
    return output_dir


def verifier_prompt(inputs, repo, head, base):
    """The plan-verifier's dispatch: scope, repo, head, ticket, plan, diff scope, the criteria it must verdict, the
    owner of the criteria and the run rules."""
    output_dir = fresh_output_dir(repo)
    plan_rel_for_env = script_utils.repo_relative(pathlib.Path(repo).resolve(), inputs.plan) if inputs.plan else None
    try:
        env_text = plan_format.gate_env_text(gate_env.repo_gate_env(repo, plan_rel_for_env))
    except ValueError as error:
        raise CriteriaError(str(error)) from error
    decisions = pathlib.Path(inputs.ticket or inputs.plan).with_name(plan_format.DECISION_LOG_NAME)
    lines = [
        "scope: branch",
        f"repo: {repo}",
        f"head: {head}",
        f"ticket: {ticket_label(inputs.ticket)}",
        f"plan: {inputs.plan or 'none'}",
        *([f"decision log: {decisions} (read for sign-offs)"] if decisions.is_file() else []),
        f"diff scope: base {base}; `git diff {base}` covers committed and uncommitted changes",
        *env_text.splitlines(),
        *inputs.ticket_lines,
        *criteria_id_lines(inputs),
        f"criteria owner: {inputs.owner['owner']} — {inputs.owner['rule']}",
        "run rules:",
        *[f"- {rule.format(output_dir=output_dir)}" for rule in VERIFIER_RUN_RULES],
    ]
    return "\n".join(lines)


def criteria_id_lines(inputs):
    """The dispatch line naming the criteria-file ids that no ticket line lists, or [] when there are none."""
    unlisted = [ac_id for ac_id in inputs.ids if ac_id not in inputs.labels]
    if not unlisted:
        return []
    return [
        f"criteria file ids: {', '.join(unlisted)} ({inputs.criteria_path}): one row each besides the ticket "
        "label rows, its `item` starting with the id"
    ]


def hotspots(repo, base):
    """The top paths of the diff against `base` by lines added plus removed."""
    raw = run(["git", "diff", "--numstat", "-z", base], cwd=repo, check=True).stdout
    churn = [((added or 0) + (removed or 0), name) for added, removed, name in numstat.numstat_rows(raw)]
    return [name for _, name in sorted(churn, key=lambda pair: (-pair[0], pair[1]))[:HOTSPOT_COUNT]]


# ---------- the verifier's rows ----------


def is_done_without_output(row):
    """True for a `done` row of an Agent-run item whose `evidence` is empty: such a row is never accepted."""
    if row["verdict"] != "done":
        return False
    is_agent_run = plan_format.deferred_verification_tag(f"- [ ] {row['item']}") == plan_format.AGENT_RUN_TAG
    return is_agent_run and not str(row.get("evidence") or "").strip()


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
            row.pop(verifier_report.NO_REPORTED_EVIDENCE, None)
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
        if is_done_without_output(row):
            raise CriteriaError(
                f"row {index}: the Agent-run item `{log_text(row['item'], 120)}` is marked done with "
                "no command output in `evidence`; run it and paste its output, or use another verdict"
            )
        if line_text:
            if row["verdict"] == "done" and not row["evidence"].strip():
                row[verifier_report.NO_REPORTED_EVIDENCE] = True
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
    """(rows, deferred) from a plan-verifier reply. A headingless manual-only ticket still needs its declared IDs
    covered when a reply says no criteria are in scope; other runs take that reply as ([], []).

    An id or ticket label with no row becomes a `missing` row. A `done` row for the plan's open close pass moves from
    `rows` to `deferred`. Raises CriteriaError for a malformed reply, rows beside `not_applicable`, or rows that
    break a row rule."""
    rows, not_applicable = reply_rows(reply, set(inputs.ids))
    if not_applicable and rows:
        raise CriteriaError("the plan-verifier sent `not_applicable` with rows: the gate had nothing to check")
    # Only headingless manual-only tickets have file IDs and no ordinary labels.
    if not_applicable and not (inputs.ticket and inputs.ids and not inputs.labels):
        return [], []
    if not rows and not not_applicable:
        raise CriteriaError("the plan-verifier sent no rows and did not say no criteria are in scope")
    rows = normalized(rows, inputs.plan_rel)
    fallback_ids = set(inputs.ids).intersection(inputs.labels) if inputs.ticket else set()
    if fallback_ids:
        for row in rows:
            row["item"] = canonical_fallback_item(row["item"], fallback_ids)
    deferred = open_close_pass_rows(rows, plan_lines, inputs.plan_rel)
    labels = dict.fromkeys([*inputs.ids, *inputs.labels])
    for absent in labels_without_verdict_row(rows, labels):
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


def record_verdict(repo, branch, base, inputs, reply, *, report_id=None):
    """Check a plan-verifier reply, log its rows and store the verdict. `branch` is None when none resolves: the rows
    are then written with failed=["branch"]. Raises CriteriaError."""
    rows, deferred = checked_rows(reply, inputs, plan_lines_of(inputs))
    not_applicable = not rows and not deferred
    result = verdict_result(rows, not_applicable)
    log_rows(repo, branch, base, inputs, rows, result, report_id=report_id, deferred=deferred)
    for row in [*rows, *deferred]:
        row.pop(verifier_report.NO_REPORTED_EVIDENCE, None)
    gaps = [row for row in rows if is_gap(row)]
    return VerdictRecord(rows, deferred, gaps, result, not_applicable)


def checklist(inputs, rows, hotspot_paths):
    """The review-packet skeleton as lines. The ticket, the criteria file and the plan are read again here, so an edit
    since resolve_inputs reaches the checklist. Raises CriteriaError."""
    try:
        return checklist_lines(inputs, rows, hotspot_paths)
    except plan_format.PlanFormatError as error:
        raise CriteriaError(str(error)) from error


def _ticket_checklist_entries(inputs, criteria_entries, manual_entries):
    if inputs.mode == ISSUE_MODE:
        return [{"label": label, "text": texts[0]} for label, texts in inputs.criterion_texts.items()]
    ticket_text = None if inputs.ticket is None else read_source(inputs.ticket, "ticket")
    return plan_format.run_criteria_entries(
        ticket_text, inputs.ticket, criteria_entries, inputs.criteria_path, manual_entries=manual_entries
    )


def checklist_lines(inputs, rows, hotspot_paths):
    criteria_entries, manual_entries = [], []
    if inputs.criteria_path:
        criteria_text = read_source(inputs.criteria_path, "criteria file")
        criteria_entries, manual_entries = plan_format.parse_criteria_file(criteria_text, inputs.criteria_path)
    ticket_entries = _ticket_checklist_entries(inputs, criteria_entries, manual_entries)
    lines = ["## Smoke-test checklist (fill each steps: with concrete steps)"]
    for entry in ticket_entries:
        lines.append(f"- [ ] {entry['label']}: {entry['text']}\n      steps: <model>")
    for entry in manual_entries:
        lines.append(f"- [ ] (manual-only) {entry['id']}: {entry['text']}\n      steps: <model>")
    moved = []
    if inputs.plan:
        plan_text = read_source(inputs.plan, "plan")
        retained, moved = partition_manual_items(plan_text, inputs.plan)
        lines.extend(
            f"- [ ] (human-only) {item['text']}\n      steps: <model>" for item in retained if item["humanOnly"]
        )
    manual_ids = {entry["id"] for entry in manual_entries}
    for row in rows:
        if row["verdict"] == "needs-manual" and not row_labels(row["item"], manual_ids):
            lines.append(f"- [ ] (needs-manual) {log_text(row['item'], 300)}\n      steps: <model>")
    if moved:
        lines.append("")
        lines.append("## Moved phases (another ticket owns them; not checked on this branch)")
        for entry, unchecked in moved:
            lines.append(
                f"- Phase {entry['number']} moved to {entry['movedTo']}: {unchecked} unchecked Manual Verification "
                "item(s) go with it"
            )
    lines.append("")
    lines.append("## Diff hotspots (read these first, skim the rest)")
    lines.extend(f"- {name}" for name in hotspot_paths or ["none"])
    evidence = [row for row in rows if row["verdict"] == "done" and row.get("file")]
    if evidence:
        lines.append("")
        lines.append("## Evidence to post (hunk-notes, table order)")
        lines.extend(f"- {row['file']}:{row['line']}  {log_text(row['item'], 120)}" for row in evidence)
    return lines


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


def record_report(args):
    """Record the verdict of the report `args` names; returns (the printed counts, the BranchChoice used)."""
    top = str(pathlib.Path(args.repo).resolve())
    inputs = resolve_inputs(top, args.criteria)
    reply = report_reply(args.report)
    choice = BranchChoice(args.branch, None) if args.branch else branch_for_rows(top)
    record = record_verdict(
        top, choice.name, args.base, inputs, reply, report_id=str(pathlib.Path(args.report).resolve())
    )
    counts = {"criteria": record.result, "gaps": len(record.gaps), "deferred": len(record.deferred)}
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
