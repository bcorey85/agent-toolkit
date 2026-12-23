"""Which commands a plan owes at the close, the stored result of each, whether it counts, and whether the long tests
may start.

review/close_commands.py writes the rows of `full-check/close-commands.jsonl` in the git dir. The credit guard
(review/loop_credit.py), the done guard (lib/close_state.py), review/full_check.py and tools/criteria_dry_run.py read
them here. Rows never expire. A row counts for a tree that differs from its own only in paths that never move review
credit, or in the plan file. A store or plan that cannot be read is a problem, never a pass."""

import json
import pathlib
import sys
import time
from typing import NamedTuple

sys.path.append(str(pathlib.Path(__file__).resolve().parent.parent / "code"))

import bash_ast
import check_scope
import ci_run
import coder_gate_commands
import command_cover
import full_check_receipt
import github_run
import lint_commands
import local_check
import named_test_targets
import notes_paths
import plan_format
import review_credit
import script_utils
import verifier_rows
import whole_suite_steps
import worktree_snapshot
from criteria_verdict import item_verdict
from test_run_output import shows_passed_test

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
# A command that is no known test command only ran; each item judges its exit code and log (`judged_for_item`).
RAN = "ran"
NO_PASSED_TEST = "ran no test: the output shows no passed test"
SEARCH_AND_TEST_PROGRAMS = frozenset({"rg", "grep", "egrep", "test", "[", "wc"})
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
TRIAGE_ROW = "triage"


class OwedItem(NamedTuple):
    """A plan item the close owes: its command, and its line, which says how to judge the command's result."""

    command: str
    line: str


class PlanCommands(NamedTuple):
    """`owed` items must have a result. `moved` commands and `not_owed` items (`<tag>: <item>`, run by CI, an agent
    or a person) are named as not owed. `blocked` holds one line per item whose command cannot be read, that holds
    more than one test command, or whose named test file is gone."""

    owed: list
    moved: list
    not_owed: list
    blocked: list

    @property
    def commands(self):
        """Each owed command once, however many items list it."""
        return list(dict.fromkeys(item.command for item in self.owed))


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
    found = PlanCommands([], [], [], [])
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
            # A closing phase also lists checks in prose, so there only an item naming a test could hide a run.
            if not closing or any(check_scope.runs_tests(span) for span in spans):
                found.blocked.append(f"cannot read the command of `{line.strip()}`: {problem}")
            continue
        if any(span != command for span in tests):
            found.blocked.append(f"write one test command per item: `{line.strip()}`")
        test_command = is_owed(command, repo)
        # A closing phase's other items stay with its skill.
        if closing and not test_command:
            continue
        if phase_id in moved_ids:
            found.moved.append(command)
            continue
        _add_owed(found, OwedItem(command, line), repo)
    return found


def _name_tagged(found, line, tests):
    """Name an item someone else runs: every CI-verified one, and the others when they hold a test command."""
    tag = plan_format.deferred_verification_tag(line)
    if tag == "CI-verified" or (tag and tests):
        found.not_owed.append(f"{tag}: {plan_format.automated_item_text(line)}")


def is_quick(command):
    """Whether the command only lints, searches or tests a file, so it can run before the long tests."""
    if lint_commands.runs_only_lint(command):
        return True

    parsed = bash_ast.read_command(command)
    if not parsed.readable:
        return False
    steps = [statement.words for statement in parsed.statements if statement.words[:1] != ("cd",)]
    return bool(steps) and all(_is_search_or_test(words) for words in steps)


def _is_search_or_test(words):
    if words[:2] == ("git", "grep"):
        return True
    return bool(words) and words[0] in SEARCH_AND_TEST_PROGRAMS


def ran_no_test(command, output):
    """Whether a `playwright test`, `ava` or `node --test` step of the command shows no passed test in its output."""
    steps = check_scope.step_words_after_wrappers(command)
    if not any(words and whole_suite_steps.no_file_test_arguments(words) for words in steps):
        return False
    return not shows_passed_test(output)


def shape_refusal(command):
    """Why the close cannot run `command` as written, or ""."""
    parsed = bash_ast.read_command(command)
    if not parsed.readable or any(statement.operator not in {"", "&&"} for statement in parsed.statements):
        return "its steps must propagate failure with &&"
    if len(check_scope.test_steps(command)) > 1:
        return "list each test command separately"
    return ""


def _add_owed(found, item, repo):
    command = item.command
    if command not in found.commands and is_owed(command, repo):
        gone = _missing_targets(command, repo)
        if gone:
            found.blocked.append(f"`{command}` names a test file that is gone: {', '.join(gone)}")
    if item not in found.owed:
        found.owed.append(item)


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
    owed = plan_commands(repo, plan).commands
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
    # A run that only ran is judged from its log, so without the log there is no result.
    if result and result["verdict"] == RAN and not pathlib.Path(result["log"]).is_file():
        result = None

    settled = _status_from_rows(Checkout(repo, plan, tree, head), result, answer)
    if settled:
        return settled
    proof = _met_by_full_check(repo, command)
    if proof:
        return Status(PASSED, proof, result)
    if result:
        return Status(result["verdict"], result.get("reason", ""), result)
    refusal = shape_refusal(command) if is_owed(command, repo) else ""
    if refusal:
        return Status(FAILED, f"{refusal}; edit the plan item")
    return Status(MISSING)


def judged_for_item(item, status):
    """The Status of one item: a command that only ran is judged by its exit code, its log and the item's line."""
    if status.verdict != RAN:
        return status

    log = pathlib.Path(status.row["log"])
    output = log.read_text(errors="replace")
    exit_code = status.row["exit"]
    judged = item_verdict(item.command, item.line, exit_code, output)
    if judged.outcome != "GREEN":
        reason = judged.flag or f"{judged.outcome}, exit {exit_code}"
        return Status(FAILED, f"{reason}; log {log}", status.row)
    if exit_code == 0 and ran_no_test(item.command, output):
        return Status(FAILED, f"{NO_PASSED_TEST}; log {log}", status.row)
    return Status(PASSED, status.reason, status.row)


def item_status(repo, plan, item, tree):
    """The Status of one owed item on `tree`."""
    status = command_status(repo, plan, item.command, tree)
    return judged_for_item(item, status)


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


def record_triage(repo, plan, criteria, problems):
    """Store what the close still knows to be wrong on the current tree: `problems`, empty for nothing."""
    branch = script_utils.current_branch(repo)
    if not branch:
        raise ValueError(f"{repo}: check out a branch before recording a triage statement")
    tree = work_tree_id(repo)
    fields = {"branch": branch, "plan": str(plan or ""), "criteria": criteria, "problems": problems}
    append_close_row(repo, TRIAGE_ROW, "", tree, **fields)


def triage_statement(repo):
    """The newest triage statement of the checked-out branch, or None."""
    branch = script_utils.current_branch(repo)
    if not branch:
        return None
    rows = [row for row in close_rows(repo) if row["kind"] == TRIAGE_ROW and row["branch"] == branch]
    return rows[-1] if rows else None


def long_run_refusal(repo):
    """Why the long tests may not start, or "". A long item with no result is no reason: that run is there to get
    it."""
    statement = triage_statement(repo)
    if statement is None:
        return "no triage statement is recorded for this branch (review/close_commands.py triage)"
    plan = pathlib.Path(statement["plan"]) if statement["plan"] else None
    tree = work_tree_id(repo)
    if not _same_work(repo, statement["tree"], tree, plan):
        return "the triage statement was made on another tree; record it again"
    if statement["problems"]:
        return "the triage statement lists open problems: " + "; ".join(statement["problems"])

    for item in plan_commands(repo, plan).owed:
        if not is_quick(item.command):
            continue
        status = item_status(repo, plan, item, tree)
        if status.verdict not in SATISFIED:
            line = status_line(item.command, status)
            return f"a quick check is not satisfied (review/close_commands.py run --quick): {line}"

    if not statement["criteria"]:
        return ""
    return verifier_rows.credit_problem(repo) or ""


def problem(repo, plan):
    """ "" when every item the plan owes has a result that counts on the current tree, else one line each."""
    try:
        commands = plan_commands(repo, plan)
        lines = list(commands.blocked)
        if commands.owed:
            tree = work_tree_id(repo)
            for item in commands.owed:
                status = item_status(repo, plan, item, tree)
                if status.verdict not in SATISFIED:
                    lines.append(status_line(item.command, status))
    except (plan_format.PlanFormatError, worktree_snapshot.WorkTreeTreeError, OSError, ValueError) as error:
        return f"the close run cannot be checked: {error}"
    if not lines:
        return ""
    unique_lines = dict.fromkeys(lines)
    return "the close run does not cover every plan check (review/close_commands.py run):\n" + "\n".join(unique_lines)
