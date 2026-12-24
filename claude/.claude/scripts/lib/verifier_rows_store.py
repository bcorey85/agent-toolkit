"""State storage, review-finding row logging, and credit checks for plan-verifier verdict rows."""

import collections
import datetime
import hashlib
import json
import os
import pathlib
import re
import sys
import typing
import uuid

LIB_DIR = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(LIB_DIR), str(LIB_DIR.parent / "telemetry")]
import branch_identity
import close_proof
import iso_time
import markdown_spans
import plan_format
import review_findings_file
import review_row_logger
import reviewed_tree
import script_utils
import worktree_snapshot
from ask_outcome_words import REJECTED
from review_row_vocab import LEVEL_KEY, RESULT_NEEDS_CHANGES, RESULT_PASS, RULE_ID_KEY
from review_scope_names import SCOPE_BRANCH_EXIT
from verifier_report import WAITING, has_signoff

STATE_DIR_ENV = "TOOLKIT_STATE_DIR"
STATE_FOLDER = "verifier-rows"
PENDING_RECORD = "pending_record"
OWED = "owed"
RESULT_NA = "NA"
FAILED_CHECK = "failed-check"
LEADING_MARKS = r"[\s*_`]*"
OPEN_FINDINGS = "open_findings"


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
    result word, whether the verifier found no criteria in scope, and the items of an earlier report that this one left
    out."""

    rows: list
    deferred: list
    gaps: list
    result: str
    not_applicable: bool
    left_out: list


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
    if row["verdict"] in ("partial", "missing", FAILED_CHECK):
        return True
    return row["verdict"] == "overridden" and not has_signoff(row)


def verdict_result(rows, not_applicable):
    """A waiting row is no gap and no pass: its proof has not run yet."""
    if not_applicable:
        return RESULT_NA
    open_rows = any(is_gap(row) or row["verdict"] == WAITING for row in rows)
    return RESULT_NEEDS_CHANGES if open_rows else RESULT_PASS


def state_path(repo_name, branch):
    folder = pathlib.Path(os.environ.get(STATE_DIR_ENV) or pathlib.Path.home() / ".claude" / "state") / STATE_FOLDER
    return script_utils.state_file_path(folder, f"{repo_name}-{branch}", ".json")


def checkout_state_path(repo, branch):
    """The state file of a branch of the checkout, or of the checkout itself when `branch` is None."""
    repo_name = script_utils.repo_name(pathlib.Path(repo))
    path = state_path(repo_name, branch)
    if branch is not None:
        return path
    checkout_id = hashlib.sha256(str(pathlib.Path(repo).resolve()).encode()).hexdigest()
    return path.parent / "unresolved" / f"{checkout_id}.json"


def owed_items(repo, branch):
    """The items once reported `waiting` that no report has proven or overridden since."""
    path = checkout_state_path(repo, branch)
    return script_utils.read_json_object(path, strict=True).get(OWED, [])


def open_requirements(repo, branch, task):
    """The items of the last report's gap rows for the same `task` (`task_key`), less its failed checks: those are
    results of one run, which the next run replaces."""
    state = script_utils.read_json_object(checkout_state_path(repo, branch), strict=True)
    if state.get("task") != task:
        return []
    return [gap["item"] for gap in state.get("gaps", []) if gap["verdict"] != FAILED_CHECK]


def criteria_source(task_dir):
    """The file that gives the task folder its criteria, its ticket or its acceptance-criteria.md, or None."""
    if task_dir is None:
        return None
    folder = plan_format.PlanFolder.of(task_dir)
    return folder.ticket or folder.criteria


def criteria_digest(task_dir):
    """The digest of the folder's ticket and acceptance-criteria.md as they stand."""
    folder = plan_format.PlanFolder.of(task_dir)
    return digest([folder.ticket_text, folder.criteria_text])


def other_criteria_problem(repo, task_dir):
    """ "" when the branch's last criteria report is about the criteria of the folder `task_dir` as they stand, or the
    folder has none, else why."""
    source = criteria_source(task_dir)
    if source is None:
        return ""
    state = script_utils.read_json_object(checkout_state_path(repo, branch_for_rows(repo).name), strict=True)
    folder = plan_format.PlanFolder.of(task_dir)
    recorded = (state.get("task") or [None])[0]
    if recorded == task_path(repo, folder.ticket or folder.plan):
        if state.get("criteria") == criteria_digest(task_dir):
            return ""
        return f"the criteria in {task_dir} changed after the last report; rerun plan-verifier and record its report"
    return (
        f"the last criteria report is about {recorded or 'no named task'}, not {source}; run plan-verifier on {source} "
        "and record its report"
    )


def criteria_report_problem(repo, task_dir, plan):
    """ "" when nothing of the criteria is open and, for a task with criteria, the last report passed on the code there
    is now, else why. A commit, a note or an edit of the plan file keeps a report."""
    problem = open_criteria_problem(repo)
    source = criteria_source(task_dir)
    if problem or source is None:
        return problem
    problem = other_criteria_problem(repo, task_dir)
    if problem:
        return problem
    state = script_utils.read_json_object(checkout_state_path(repo, branch_for_rows(repo).name), strict=True)
    if state.get("result") not in (RESULT_PASS, RESULT_NA):
        return f"no passing criteria report for {source}; run plan-verifier and record its report"
    current = worktree_snapshot.work_tree_tree(repo)
    if not state.get("work_tree") or not close_proof.same_work(repo, state["work_tree"], current, plan):
        return f"the criteria report for {source} is older than the code; run plan-verifier again and record its report"
    return ""


def open_criteria_problem(repo):
    """ "" unless the branch's last criteria report left a gap, was not saved in full, or still owes a waiting item its
    proof, else one line that names each item. A branch with no criteria report has none."""
    branch = branch_for_rows(repo)
    try:
        state = script_utils.read_json_object(checkout_state_path(repo, branch.name), strict=True)
    except (OSError, ValueError) as error:
        return f"cannot read the stored criteria verdict: {error}"

    if PENDING_RECORD in state:
        return "the last criteria report was not saved in full; record it again"
    gaps = state.get("gaps")
    if gaps:
        names = "; ".join(f"{log_text(gap['item'])} ({gap['verdict']})" for gap in gaps)
        return f"criteria not met: {names}; fix them or get the user's sign-off, then rerun plan-verifier"
    owed = state.get(OWED)
    if not owed:
        return ""
    names = "; ".join(log_text(item) for item in owed)
    return f"criteria still waiting for their proof: {names}; prove them and rerun plan-verifier"


def credit_problem(repo):
    """Only a completed verifier record for this branch and tree covers a criteria run."""
    branch = branch_for_rows(repo)
    if not branch.name:
        return f"cannot verify criteria: {branch.problem}"
    path = checkout_state_path(repo, branch.name)
    state = script_utils.read_json_object(path)
    if PENDING_RECORD in state or not state.get("result"):
        return "no completed criteria verdict; rerun plan-verifier"
    if state["result"] not in (RESULT_PASS, RESULT_NA):
        return f"criteria: {state['result']}"
    tree = reviewed_tree.notes_free_fingerprint(repo)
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
    checkpoint(path, state)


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


def row_labels(item, labels):
    """The known labels at the start of a verdict item, including a leading Markdown span."""
    text = markdown_spans.unwrap_leading_span(str(item))
    return [label for label in labels if re.match(LEADING_MARKS + re.escape(label) + r"\b", text)]


def ac_key(task, item, ac_texts):
    labels = row_labels(item, ac_texts)
    if not labels:
        return digest([task, "item", item])
    if len(labels) == 1 and len(ac_texts[labels[0]]) == 1:
        label = labels[0]
        return digest([task, "label", label, ac_texts[label][0]])
    return None


def digest(value):
    return hashlib.sha256(json.dumps(value).encode()).hexdigest()


def run_write(prefix, base, result, gaps, run_id):
    argv = [
        "bash",
        review_row_logger.finding_logger(),
        "kind=run",
        *prefix,
        f"n_findings={len(gaps)}",
        f"diff_base={base}",
        f"run_id={run_id}",
        "strict=1",
    ]
    if result != RESULT_NA:
        argv.append(f"result={result}")
    return {"label": "plan-verifier run row", "argv": argv}


def gap_finding(row, plan_rel, key, finding_id):
    return {
        "criterion": key,
        "id": finding_id,
        "label": f"plan-drift finding: {log_text(row['item'], 80)}",
        "args": [
            "disposition=fix",
            "class=plan-drift",
            f"file={row['file'] or plan_rel}",
            f"line={row['line']}",
            *grade_args(row),
        ],
        "desc": review_row_logger.desc_word(row["item"], row["evidence"]),
    }


def finding_write(prefix, finding, action, *, with_text=False):
    """The logger call of one finding row. Only the first row of a finding carries its text; args saved before the
    text moved to `desc` still hold a one-line `desc=` word, which later rows drop."""
    args = [word for word in finding["args"] if not word.startswith("desc=")]
    text_words = [finding["desc"]] if with_text else []
    argv = [
        "bash",
        review_row_logger.finding_logger(),
        "kind=finding",
        *prefix,
        *args,
        *text_words,
        f"finding_id={finding['id']}",
        *action,
        "strict=1",
    ]
    return {"label": finding["label"], "argv": argv}


def settlement_args(row):
    """Map done to fixed and signed override to a rejected ask; otherwise leave the finding open."""
    if row["verdict"] == "done":
        return ["actioned=fixed"]
    if row["verdict"] == "overridden" and not is_gap(row):
        return ["actioned=ask", f"ask_outcome={REJECTED}"]
    return []


def logged_rows(repo):
    path = pathlib.Path(repo) / review_findings_file.findings_path()
    try:
        return script_utils.read_jsonl(path, strict_read=True)
    except OSError as error:
        raise RowWriteError(f"cannot read {path} to resume verifier logging: {error}") from error


def begin_record(path, identity):
    """Only an unfinished recording of the same report reuses its attempt ID."""
    state = script_utils.read_json_object(path, strict=True)
    fingerprint = digest(identity)
    pending = state.get(PENDING_RECORD)
    if isinstance(pending, dict) and pending.get("fingerprint") == fingerprint and pending.get("id"):
        return state, True
    state[PENDING_RECORD] = {"fingerprint": fingerprint, "id": uuid.uuid4().hex}
    return state, False


def prior_open_findings(candidates, logged, current_ids):
    """Only an initial row actually in the stream is open. A later outcome supersedes it."""
    latest = {row.get("finding_id"): row.get("actioned") for row in logged if row.get("kind") == "finding"}
    open_findings = collections.defaultdict(list)
    for finding in candidates:
        finding_id = finding["id"]
        if finding_id not in current_ids and latest.get(finding_id) == "none":
            open_findings[finding["criterion"]].append(finding)
    return open_findings


def unique_matches(open_findings, counts):
    return {key: matches[0] for key, matches in open_findings.items() if len(matches) == counts[key] == 1}


def finding_writes(prefix, gaps, matches, keyed_rows, logged):
    """Validate every gap, but append only new findings and outcomes with a unique match."""
    checks, writes, new_findings, settled = [], [], [], set()
    initial_ids = {row.get("finding_id") for row in logged if row.get("actioned") == "none"}
    for finding in gaps:
        write = finding_write(prefix, finding, ["actioned=none"], with_text=True)
        checks.append(write)
        if finding["criterion"] in matches:
            continue
        if finding["criterion"] is not None:
            new_findings.append(finding)
        if finding["id"] not in initial_ids:
            writes.append(write)
    for row, key in keyed_rows:
        finding = matches.get(key)
        action = settlement_args(row)
        if finding is not None and action:
            write = finding_write(prefix, finding, action)
            checks.append(write)
            writes.append(write)
            settled.add(finding["id"])
    return FindingWrites(checks, writes, new_findings, settled)


class FindingWrites(typing.NamedTuple):
    checks: list
    writes: list
    new_findings: list
    settled: set


class VerdictLog(typing.NamedTuple):
    prefix: list
    base: str
    plan_rel: str
    result: str
    keyed_rows: list
    counts: collections.Counter


def task_path(repo, source):
    """The ticket, or the plan of a task with no ticket, as a stored report names it."""
    return script_utils.repo_relative(pathlib.Path(repo).resolve(), source) or str(source)


def task_key(repo, inputs):
    return [task_path(repo, inputs.ticket or inputs.plan), inputs.owner["source"]]


def log_rows(repo, branch, base, inputs, rows, result, *, report_id=None, deferred=(), owed=()):
    """Preflight the run, gaps, and outcomes before appending rows. Only successful writes publish credit state."""
    repo_name = script_utils.repo_name(pathlib.Path(repo))
    head = script_utils.git_output(repo, "rev-parse", "HEAD") or ""
    path = checkout_state_path(repo, branch)
    tree = reviewed_tree.notes_free_fingerprint(repo)
    task = task_key(repo, inputs)
    keyed_rows = [(row, ac_key(task, row["item"], inputs.ac_texts) if branch else None) for row in rows]
    counts = collections.Counter(key for _, key in keyed_rows)
    counts.update(ac_key(task, row["item"], inputs.ac_texts) for row in deferred)
    verdict = VerdictLog(finding_prefix(repo_name, branch), base, inputs.plan_rel, result, keyed_rows, counts)
    identity = [report_id, repo_name, branch, head, base, result, keyed_rows, counts]
    try:
        state, resuming = begin_record(path, identity)
        # Every checkpoint of this recording keeps what was owed and what it adds, so a stop loses neither.
        owed_before = state.get(OWED, [])
        state[OWED] = list(dict.fromkeys([*owed_before, *owed]))
        write_verdict(repo, path, state, [repo_name, branch], verdict, resuming=resuming)
        gaps = [row for row in rows if is_gap(row)]
        state[OWED] = list(owed)
        state["tree"] = tree[1] if tree else None
        state["work_tree"] = worktree_snapshot.work_tree_tree(repo)
        state["task"] = task
        criteria_file = pathlib.Path(inputs.ticket or inputs.plan)
        state["criteria"] = criteria_digest(criteria_file.parent) if criteria_file.is_file() else None
        save_rows_state(path, state, head, rows, result, gaps)
    except (OSError, ValueError) as error:
        raise RowWriteError(f"could not update verifier state {path}: {error}") from error


def checkpoint(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    script_utils.write_text_atomically(path, json.dumps(state, indent=1))


def write_verdict(repo, path, state, source, verdict, *, resuming):
    attempt_id = state[PENDING_RECORD]["id"]
    by_scope = state.setdefault(OPEN_FINDINGS, {})
    scope = digest(source)
    candidates = by_scope.get(scope, [])
    try:
        logged = logged_rows(repo) if candidates or resuming else []
    except RowWriteError as error:
        checkpoint(path, state)
        raise error
    gaps = [(row, key) for row, key in verdict.keyed_rows if is_gap(row)]
    findings = [
        gap_finding(row, verdict.plan_rel, key, digest([attempt_id, position]))
        for position, (row, key) in enumerate(gaps, 1)
    ]
    open_findings = prior_open_findings(candidates, logged, {finding["id"] for finding in findings})
    matches = unique_matches(open_findings, verdict.counts)
    changes = finding_writes(verdict.prefix, findings, matches, verdict.keyed_rows, logged)
    run_id = digest([attempt_id, 0])
    run = run_write(verdict.prefix, verdict.base, verdict.result, gaps, run_id)
    older = []
    for group in open_findings.values():
        older.extend(group)
    # Checkpoint the candidate IDs before appending. The stream decides which writes survived an interruption.
    by_scope[scope] = older + changes.new_findings
    checkpoint(path, state)
    check_all([run, *changes.checks], repo)
    writes = changes.writes
    if not any(row.get("run_id") == run_id for row in logged):
        writes = [run, *writes]
    write_all(writes, repo)
    by_scope[scope] = [finding for finding in by_scope[scope] if finding["id"] not in changes.settled]
