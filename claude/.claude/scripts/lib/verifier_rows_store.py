"""State storage, review-finding row logging, and credit checks for plan-verifier verdict rows."""

import datetime
import hashlib
import json
import os
import pathlib
import sys
import typing
import uuid

LIB_DIR = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(LIB_DIR), str(LIB_DIR.parent / "telemetry")]
import branch_identity
import iso_time
import review_findings_file
import review_row_logger
import reviewed_tree
import script_utils
from review_row_vocab import LEVEL_KEY, RESULT_NEEDS_CHANGES, RESULT_PASS, RULE_ID_KEY
from review_scope_names import SCOPE_BRANCH_EXIT

STATE_DIR_ENV = "TOOLKIT_STATE_DIR"
STATE_FOLDER = "verifier-rows"
PENDING_RECORD = "pending_record"
RESULT_NA = "NA"


class CriteriaError(Exception):
    """A criteria input or a plan-verifier reply that cannot be used; the message says what and where."""


class RowWriteError(CriteriaError):
    """A verifier write or retry lookup failed."""


class BranchChoice(typing.NamedTuple):
    """The branch rows are written for: `name` is None, and `problem` says why, when no branch resolves."""

    name: str | None
    problem: str | None


class VerdictRecord(typing.NamedTuple):
    """What `record_verdict` logged: the kept rows, the deferred close-pass rows, the gap rows among the kept ones, the
    result word, and whether the verifier found no criteria in scope."""

    rows: list
    deferred: list
    gaps: list
    result: str
    not_applicable: bool


def branch_for_rows(repo):
    """The BranchChoice of the checkout in `repo`, on a detached HEAD too."""
    try:
        return BranchChoice(branch_identity.branch_of(repo), None)
    except branch_identity.BranchUnresolvedError as error:
        return BranchChoice(None, str(error))


def log_text(text, limit=200):
    """One line of `text` with no double quote, for a logger argument."""
    return script_utils.one_line(text or "", limit).replace('"', "'")


def is_gap(row):
    """True for a row that is a plan gap: partial, missing, failed-check, or overridden with no sign-off."""
    if row["verdict"] in ("partial", "missing", "failed-check"):
        return True
    return row["verdict"] == "overridden" and not str(row.get("signoff") or "").strip()


def verdict_result(rows, not_applicable):
    if not_applicable:
        return RESULT_NA
    return RESULT_NEEDS_CHANGES if any(is_gap(row) for row in rows) else RESULT_PASS


def state_path(repo_name, branch):
    folder = pathlib.Path(os.environ.get(STATE_DIR_ENV) or pathlib.Path.home() / ".claude" / "state") / STATE_FOLDER
    return script_utils.state_file_path(folder, f"{repo_name}-{branch}", ".json")


def credit_problem(repo):
    """Only a completed verifier record for this branch and tree covers a criteria run."""
    branch = branch_for_rows(repo)
    if not branch.name:
        return f"cannot verify criteria: {branch.problem}"
    path = state_path(script_utils.repo_name(pathlib.Path(repo)), branch.name)
    state = script_utils.read_json_object(path)
    if PENDING_RECORD in state or not state.get("result"):
        return "no completed criteria verdict; rerun plan-verifier"
    if state["result"] not in (RESULT_PASS, RESULT_NA):
        return f"criteria: {state['result']}"
    tree = reviewed_tree.reviewed_fingerprint(repo)
    if not tree or state.get("head") != script_utils.head_commit(repo) or state.get("tree") != tree[1]:
        return "criteria verdict does not cover this tree; rerun plan-verifier"
    return None


def state_rows(rows):
    return [{"item": row["item"], "verdict": row["verdict"], "evidence": row["evidence"]} for row in rows]


def save_rows_state(path, state, head, rows, result, gaps):
    state.pop(PENDING_RECORD, None)
    state["head"] = head
    state["at"] = iso_time.utc_millisecond_text(datetime.datetime.now(datetime.timezone.utc))
    state["lastRows"] = state_rows(rows)
    state["result"] = result
    state["gaps"] = state_rows(gaps)
    path.parent.mkdir(parents=True, exist_ok=True)
    script_utils.write_text_atomically(path, json.dumps(state, indent=1))


def check_all(writes, cwd):
    """Run every logger call once with `--check` first. Nothing is written; one refusal stops the run."""
    for write in writes:
        argv = write["argv"]
        failure = review_row_logger.call_logger([*argv[:2], "--check", *argv[2:]], cwd)
        if failure:
            raise CriteriaError(f"{failure}\n  rejected row: {write['label']}\n  nothing was written")


def write_all(writes, cwd):
    """Run every logger call in order. A failure stops the run and names the rows that were not logged."""
    for position, write in enumerate(writes):
        failure = review_row_logger.call_logger(write["argv"], cwd)
        if failure:
            not_logged = "\n".join(f"  NOT logged: {pending['label']}" for pending in writes[position:])
            raise RowWriteError(f"{failure}\n{not_logged}")


def finding_prefix(repo_name, branch, gate="plan-verifier"):
    """The logger arguments every verify-lane row carries. With no `branch` the logger resolves it itself and writes
    failed=["branch"] when it cannot."""
    branch_args = [f"branch={branch}"] if branch else []
    return [
        f"repo={repo_name}",
        *branch_args,
        "lane=verify",
        f"scope={SCOPE_BRANCH_EXIT}",
        "phase=-",
        "iter=0",
        f"gate={gate}",
    ]


def grade_args(row):
    """The `level=` and `rule_id=` logger arguments for the keys the verifier set on the row."""
    args = []
    for key in (LEVEL_KEY, RULE_ID_KEY):
        value = row.get(key)
        if value:
            args.append(f"{key}={value}")
    return args


def verdict_writes(prefix, base, inputs, gaps, result):
    finder = review_row_logger.finding_logger()
    run_argv = ["bash", finder, "kind=run", *prefix, f"n_findings={len(gaps)}", f"diff_base={base}"]
    if result != RESULT_NA:
        run_argv.append(f"result={result}")
    writes = [{"label": "plan-verifier run row", "argv": run_argv}]
    for row in gaps:
        argv = [
            "bash",
            finder,
            "kind=finding",
            *prefix,
            "disposition=fix",
            "class=plan-drift",
            f"file={row['file'] or inputs.plan_rel}",
            f"line={row['line']}",
            "actioned=none",
            f"desc={log_text(row['item'])}",
            *grade_args(row),
        ]
        writes.append({"label": f"plan-drift finding: {log_text(row['item'], 80)}", "argv": argv})
    for write in writes:
        write["argv"].append("strict=1")
    return writes


def logged_row_ids(repo):
    path = pathlib.Path(repo) / review_findings_file.findings_path()
    try:
        logged = script_utils.read_jsonl(path, strict_read=True)
    except OSError as error:
        raise RowWriteError(f"cannot read {path} to resume verifier logging: {error}") from error
    return {row.get(f"{row.get('kind')}_id") for row in logged}


def pending_report_writes(writes, attempt_id, logged_ids):
    pending = []
    for position, write in enumerate(writes):
        key = "finding_id" if position else "run_id"
        row_id = hashlib.sha256(json.dumps([attempt_id, position]).encode()).hexdigest()
        if row_id not in logged_ids:
            write["argv"].append(f"{key}={row_id}")
            pending.append(write)
    return pending


def begin_record(path, identity):
    """Checkpoint before writing rows. Only an unfinished recording reuses its attempt ID."""
    state = script_utils.read_json_object(path, strict=True)
    fingerprint = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
    pending = state.get(PENDING_RECORD)
    if isinstance(pending, dict) and pending.get("fingerprint") == fingerprint and pending.get("id"):
        return state, True

    attempt_id = uuid.uuid4().hex
    state[PENDING_RECORD] = {"fingerprint": fingerprint, "id": attempt_id}
    path.parent.mkdir(parents=True, exist_ok=True)
    script_utils.write_text_atomically(path, json.dumps(state, indent=1))
    return state, False


def log_rows(repo, branch, base, inputs, rows, result, *, report_id=None):
    """Check every verdict row before writing; publish state only after all rows are recorded."""
    repo_name = script_utils.repo_name(pathlib.Path(repo))
    head = script_utils.git_output(repo, "rev-parse", "HEAD") or ""
    gaps = [row for row in rows if is_gap(row)]
    writes = verdict_writes(finding_prefix(repo_name, branch), base, inputs, gaps, result)
    path = state_path(repo_name, branch)
    if branch is None:
        checkout_id = hashlib.sha256(str(pathlib.Path(repo).resolve()).encode()).hexdigest()
        path = path.parent / "unresolved" / f"{checkout_id}.json"
    tree = reviewed_tree.reviewed_fingerprint(repo)
    identity = [report_id, repo_name, branch, head, base, result, rows]
    try:
        state, resuming = begin_record(path, identity)
        check_all(writes, repo)
        existing_ids = logged_row_ids(repo) if resuming else set()
        write_all(pending_report_writes(writes, state[PENDING_RECORD]["id"], existing_ids), repo)
        state["tree"] = tree[1] if tree else None
        save_rows_state(path, state, head, rows, result, gaps)
    except (OSError, ValueError) as error:
        raise RowWriteError(f"could not update verifier state {path}: {error}") from error
