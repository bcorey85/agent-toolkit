"""Which test commands a plan owes at the close, the stored result of each, and whether it counts.

review/close_commands.py writes the rows of `full-check/close-commands.jsonl` in the git dir. The credit guard
(review/loop_credit.py), the done guard (lib/close_state.py) and tools/criteria_dry_run.py read them here. Rows never
expire. A row counts for a tree that differs from its own only in paths that never move review credit, or in the plan
file. A store or plan that cannot be read is a problem, never a pass."""

import json
import pathlib
import time
from typing import NamedTuple

import bash_ast
import check_scope
import ci_run
import coder_gate_commands
import command_cover
import full_check_receipt
import github_run
import local_check
import named_test_targets
import notes_paths
import plan_format
import review_credit
import script_utils
import whole_suite_steps
import worktree_snapshot

STORE_GIT_PATH = "full-check/close-commands.jsonl"

PASSED = "passed"
FAILED_AS_BASE = "failed as on the base"
SETTLED = "settled by rerun"
# The branch run finished and its comparison with the base has not.
UNJUDGED = "not yet compared"
FAILED = "failed"
NOT_COMPARABLE = "not comparable"
CANNOT_RUN = "cannot run here"
ANSWERED = "answered by a person"
MISSING = "no result"
# The stored row of a command the suites-on-GitHub setting leaves to CI; CI is read again at every status.
DEFERRED = "deferred to CI"
CI_PENDING = "waiting for CI"
CI_UNREACHABLE = "CI cannot cover this checkout"
# A command that stands on one run shared with other owed commands is not run itself.
COVERED = "covered"
SHARED_RUN_NOT_GREEN = "its shared run is not green"
GREEN = (PASSED, FAILED_AS_BASE, SETTLED)
SATISFIED = (*GREEN, COVERED, DEFERRED, ANSWERED)
ANSWERABLE = (NOT_COMPARABLE, CANNOT_RUN)

RESULT_ROW = "result"
ANSWER_ROW = "answer"


class PlanCommands(NamedTuple):
    """`owed` commands must have a result. `moved` commands and `not_owed` items (`<tag>: <item>`, run by CI, an agent
    or a person) are named as not owed. `blocked` holds one line per item whose command cannot be read, that holds
    more than one test command, or whose named test file is gone. `uncounted` holds the commands not read as tests."""

    owed: list
    moved: list
    not_owed: list
    blocked: list
    uncounted: list


class Status(NamedTuple):
    verdict: str
    reason: str = ""
    row: dict | None = None
    # CI may still start the run this status misses.
    awaiting: bool = False


class Checkout(NamedTuple):
    repo: pathlib.Path
    plan: pathlib.Path | None
    tree: str
    head: str


def is_owed(command, repo):
    return check_scope.runs_tests(command) or whole_suite_steps.whole_verification_command(command, str(repo))


def _missing_targets(command, repo):
    folder = pathlib.Path(coder_gate_commands.command_directory(command, str(repo)))
    targets = named_test_targets.named_test_targets(command)
    paths = [target.split(named_test_targets.NODE_SEPARATOR, 1)[0] for target in targets]
    return [path for path in paths if "/" in path and "*" not in path and not (folder / path).exists()]


def _item_rows(lines, plan_name):
    """(phase id or None, is a closing phase, item line) of every item to read."""
    spans, _ = plan_format.phase_spans(lines)
    if not spans:
        return [(None, False, line) for _, line in plan_format.automated_verification_rows(lines, plan_name)]

    rows = []
    for phase_id, section in spans:
        closing = bool(plan_format.closing_skill(section["title"]))
        found = plan_format.phase_verification_rows(lines, section, closing, plan_name, phase_id)
        rows.extend((phase_id, closing, line) for _, line in found)
    return rows


def plan_commands(repo, plan):
    """The PlanCommands of the plan file `plan`, or an empty one for no plan."""
    found = PlanCommands([], [], [], [], [])
    if plan is None:
        return found

    text = pathlib.Path(plan).read_text()
    moved_ids = {entry["number"] for entry in plan_format.moved_phases(text, str(plan))}
    for phase_id, closing, line in _item_rows(text.splitlines(), str(plan)):
        spans = script_utils.backticked_spans(line)
        tests = [span for span in spans if is_owed(span, repo)]
        _name_tagged(found, line, tests)
        if plan_format.runs_no_command(line):
            continue
        command, problem = plan_format.verification_item(line, repo)
        if command is None:
            if _must_be_readable(spans, closing):
                found.blocked.append(f"cannot read the command of `{line.strip()}`: {problem}")
            continue
        if any(span != command for span in tests):
            found.blocked.append(f"write one test command per item: `{line.strip()}`")
        if not is_owed(command, repo):
            found.uncounted.append(command)
            continue
        if phase_id in moved_ids:
            found.moved.append(command)
        elif command not in found.owed:
            _add_owed(found, command, repo)
    return found


def _name_tagged(found, line, tests):
    """Name an item someone else runs: every CI-verified one, and the others when they hold a test command."""
    tag = plan_format.deferred_verification_tag(line)
    if tag == "CI-verified" or (tag and tests):
        found.not_owed.append(f"{tag}: {plan_format.automated_item_text(line)}")


def _must_be_readable(spans, closing):
    """Whether an item with no readable command could hide a test. A lint or type check cannot, and a closing phase
    also lists checks in prose."""
    if any(check_scope.runs_tests(span) for span in spans):
        return True
    return not closing and not any(
        check_scope.is_check(span) and not check_scope.has_unread_folder_flag(span) for span in spans
    )


def shape_refusal(command):
    """Why the close cannot run `command` as written, or ""."""
    parsed = bash_ast.read_command(command)
    if not parsed.readable or any(statement.operator not in {"", "&&"} for statement in parsed.statements):
        return "its steps must propagate failure with &&"
    if len(check_scope.test_steps(command)) > 1:
        return "list each test command separately"
    return ""


def _add_owed(found, command, repo):
    gone = _missing_targets(command, repo)
    if gone:
        found.blocked.append(f"`{command}` names a test file that is gone: {', '.join(gone)}")
    found.owed.append(command)


def close_store_path(repo):
    return script_utils.required_git_path(repo, STORE_GIT_PATH)


def close_rows(repo):
    path = close_store_path(repo)
    if not path.exists():
        return []

    rows = []
    for number, line in enumerate(path.read_text().splitlines(), 1):
        try:
            row = json.loads(line)
            row["kind"], row["command"], row["tree"], row["head"]
        except (json.JSONDecodeError, KeyError, TypeError) as error:
            raise ValueError(f"{path}:{number}: not a close command row: {error!r}") from error
        rows.append(row)
    return rows


def append_close_row(repo, kind, command, tree, **fields):
    head = full_check_receipt.current_head(repo)
    row = {"kind": kind, "command": command, "tree": tree, "head": head, "at": time.time(), **fields}
    path = close_store_path(repo)
    path.parent.mkdir(parents=True, exist_ok=True)
    script_utils.append_jsonl(path, row)
    return row


def _same_work(repo, saved_tree, tree, plan):
    if saved_tree == tree:
        return True
    changed = script_utils.diff_paths(repo, saved_tree, tree)
    if changed is None:
        return False

    notes_entries = notes_paths.reported_notes_list(repo, "close commands")
    plan_file = pathlib.Path(plan).resolve() if plan else None
    return not any(
        review_credit.counts_for_credit(path, notes_entries) and (pathlib.Path(repo) / path).resolve() != plan_file
        for path in changed
    )


def _met_by_full_check(repo, command):
    """How the repo's full check already proves this command now, or "" when it does not."""
    declared = local_check.declared_quality_check(repo)
    if declared is None or declared.command != command:
        return ""

    problem, finished = full_check_receipt.check_latest_receipt(repo)
    if not problem and finished.get("result") == PASSED:
        return "the full-check receipt on this tree"
    if not ci_run.head_tree_runs_reason(repo):
        return "green CI on this HEAD"
    return ""


def _unreachable_by_ci(checkout, row):
    """The Status when CI cannot have run on this checkout's code, else None."""
    repo, head = checkout.repo, checkout.head
    head_tree = script_utils.git_output(repo, "rev-parse", "HEAD^{tree}")
    if not head_tree or not _same_work(repo, head_tree, checkout.tree, checkout.plan):
        return Status(CI_UNREACHABLE, "there is an uncommitted change; commit and push it", row)
    if not script_utils.git_output(repo, "for-each-ref", "--count=1", "--contains", "HEAD", "refs/remotes"):
        return Status(CI_UNREACHABLE, f"HEAD {head} is not pushed", row)
    if not script_utils.current_branch(repo):
        return Status(CANNOT_RUN, "HEAD is detached, so its CI runs cannot be read", row)
    return None


def _deferred_status(checkout, row):
    """The Status of a command left to CI, read once from the runs on HEAD itself."""
    repo, head = checkout.repo, checkout.head
    unreachable = _unreachable_by_ci(checkout, row)
    if unreachable:
        return unreachable

    run, why = ci_run.suite_run(repo, head)
    if why:
        return Status(CANNOT_RUN, why, row)
    others = ci_run.head_tree_run_state(repo, only_head=head)
    if others and ci_run.is_red(others):
        return Status(FAILED, others["reason"], row)
    if run is None:
        workflow = github_run.workflow_for(repo)
        return Status(CANNOT_RUN, f"no {workflow} run on HEAD {head}", row, awaiting=True)

    named = f"CI run {run['databaseId']}"
    if run["status"] != github_run.COMPLETED:
        return Status(CI_PENDING, f"{named} is {run['status']}", row)
    if run["conclusion"] in github_run.NO_VERDICT_CONCLUSIONS:
        return Status(CANNOT_RUN, f"{named} ended {run['conclusion']}", row)
    if run["conclusion"] != github_run.SUCCESS:
        return Status(FAILED, f"{named} concluded {run['conclusion']}", row)
    if others is None:
        return Status(CANNOT_RUN, f"the other workflows on HEAD {head} cannot be read", row)
    return Status(DEFERRED, f"green on {head}", row)


def _status_from_rows(checkout, result, answer):
    """The Status the stored rows settle by themselves or with CI, else None."""
    if result and result["verdict"] in GREEN:
        return Status(result["verdict"], result.get("reason", ""), result)
    answered = Status(ANSWERED, f"{answer['by']}: {answer['reason']}", answer) if answer else None
    if result and result["verdict"] == DEFERRED:
        status = _deferred_status(checkout, result)
        return answered if answered and status.verdict in (CI_PENDING, CANNOT_RUN) else status
    if answered and (result is None or result["verdict"] in ANSWERABLE):
        return answered
    return None


def command_status(repo, plan, command, tree):
    """The Status of one command on `tree`: its own green result, else that of the run it shares."""
    own = _own_status(repo, plan, command, tree)
    if own.verdict in GREEN:
        return own
    owed = plan_commands(repo, plan).owed
    run = command_cover.shared_runs(owed, repo).get(command)
    if not run:
        return own

    shared = _own_status(repo, plan, run, tree)
    result, _answer = _latest_rows(repo, plan, run, tree, full_check_receipt.current_head(repo))
    if result is None:
        # A proof with no row of the run's own names no test.
        if shared.verdict != MISSING:
            return own
        return Status(SHARED_RUN_NOT_GREEN, f"fix `{run}`, which is {shared.verdict}", own.row)
    # A run left to CI or one that could not run here proves nothing, whatever a person answered for it.
    if result["verdict"] in (DEFERRED, CANNOT_RUN):
        return own
    if not command_cover.ran_any_of(command, repo, result.get("ran_labels", [])):
        return own
    if shared.verdict in GREEN:
        covered_by = f"green in `{run}`"
        if shared.verdict != PASSED:
            covered_by = f"{covered_by}, {shared.verdict}: {shared.reason}"
        return Status(COVERED, covered_by, shared.row)
    if shared.verdict == ANSWERED:
        return Status(ANSWERED, f"{shared.reason}, for `{run}`", shared.row)
    step = "answer or fix" if shared.verdict in ANSWERABLE else "fix"
    return Status(SHARED_RUN_NOT_GREEN, f"{step} `{run}`, which is {shared.verdict}", own.row)


def _latest_rows(repo, plan, command, tree, head):
    """(result row, answer row) that count for the command on `tree`, each None when there is none."""
    result = None
    answer = None
    for row in close_rows(repo):
        if row["command"] != command or not _same_work(repo, row["tree"], tree, plan):
            continue
        if row["kind"] == RESULT_ROW:
            result = row
        elif row["head"] == head:
            answer = row
    return result, answer


def _own_status(repo, plan, command, tree):
    """The Status the command's own rows and proofs give it."""
    head = full_check_receipt.current_head(repo)
    result, answer = _latest_rows(repo, plan, command, tree, head)

    settled = _status_from_rows(Checkout(repo, plan, tree, head), result, answer)
    if settled:
        return settled
    proof = _met_by_full_check(repo, command)
    if proof:
        return Status(PASSED, proof, result)
    if result:
        return Status(result["verdict"], result.get("reason", ""), result)
    refusal = shape_refusal(command)
    if refusal:
        return Status(FAILED, f"{refusal}; edit the plan item")
    return Status(MISSING)


def status_line(command, status):
    if status.verdict == DEFERRED:
        return f"{DEFERRED}, {status.reason}: `{command}`"
    reason = f" ({status.reason})" if status.reason else ""
    return f"{status.verdict}: `{command}`{reason}"


def work_tree_id(repo):
    tree = worktree_snapshot.work_tree_tree(repo)
    if not tree:
        raise ValueError(f"{repo}: the work tree cannot be fingerprinted")
    return tree


def problem(repo, plan):
    """ "" when every command the plan owes has a result that counts on the current tree, else one line each."""
    try:
        commands = plan_commands(repo, plan)
        lines = list(commands.blocked)
        if commands.owed:
            tree = work_tree_id(repo)
            for command in commands.owed:
                status = command_status(repo, plan, command, tree)
                if status.verdict not in SATISFIED:
                    lines.append(status_line(command, status))
    except (plan_format.PlanFormatError, worktree_snapshot.WorkTreeTreeError, OSError, ValueError) as error:
        return f"the close run cannot be checked: {error}"
    if not lines:
        return ""
    return "the close run does not cover every plan test command (review/close_commands.py run):\n" + "\n".join(lines)
