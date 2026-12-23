"""Which commands a plan owes at the close, the stored result of each, whether it counts, and whether the long tests
may start.

review/close_commands.py writes the rows of `full-check/close-commands.jsonl` in the git dir. The credit guard
(review/loop_credit.py), the done guard (lib/close_state.py), review/full_check.py and tools/criteria_dry_run.py read
them here. Rows never expire. A quick command's row counts only for its own tree, HEAD and plan text. Any other row
also counts for a tree that differs only in paths that never move review credit, or in the plan file. A store or plan
that cannot be read is a problem, never a pass."""

import json
import pathlib
import shlex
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
import iso_time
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
from criteria_verdict import is_search_ban, item_verdict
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
SEARCH_PROGRAMS = frozenset({"rg", "grep", "egrep"})
TEST_PROGRAMS = (("test",), ("[",))
MASKED_EXIT = (
    "its exit code can hide a failure; write plain commands joined by `&&`, one search (piped only into searches, or "
    "for a no-match item into `wc -l`), or `test` around one search in `$(...)`"
)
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
    """`quick` and `long` items must have a result. `moved` commands and `not_owed` items (`<tag>: <item>`, run by CI,
    an agent or a person) are named as not owed. `blocked` holds one line per item whose command cannot be read, that
    holds more than one test command, whose named test file is gone or whose exit code can hide a failure."""

    quick: list
    long: list
    moved: list
    not_owed: list
    blocked: list

    @property
    def owed(self):
        return self.quick + self.long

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
    """What one call judges against: the plan read once, and the tree and HEAD it is read on."""

    repo: pathlib.Path
    plan: pathlib.Path | None
    tree: str
    head: str
    plan_digest: str | None
    commands: PlanCommands
    shared_runs: dict


def read_checkout(repo, plan):
    commands = plan_commands(repo, plan)
    shared_runs = command_cover.shared_runs(commands.commands, repo)
    tree = work_tree_id(repo)
    head = full_check_receipt.current_head(repo)
    digest = full_check_receipt.plan_digest(plan)
    return Checkout(repo, plan, tree, head, digest, commands, shared_runs)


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
        refusal = item_refusal(command, line, repo)
        if refusal:
            found.blocked.append(refusal)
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
    return bool(steps) and all(_is_quick_step(words) for words in steps)


def _is_quick_step(words):
    if not words:
        return False
    if _is_search(words) or words[:1] in (*TEST_PROGRAMS, ("wc",)):
        return True
    # A linter called by path is the same linter.
    by_name = shlex.join([pathlib.PurePath(words[0]).name, *words[1:]])
    return lint_commands.runs_only_lint(by_name)


def _is_search(words):
    return words[:2] == ("git", "grep") or (bool(words) and words[0] in SEARCH_PROGRAMS)


def _is_search_pipeline(steps, *, counted):
    """Whether the statements are one search piped only into searches, then `wc -l` when `counted`."""
    first, *rest = steps
    if counted and rest and rest[-1].operator == "|" and rest[-1].words == ("wc", "-l"):
        rest = rest[:-1]
    return _is_search(first.words) and all(step.operator == "|" and _is_search(step.words) for step in rest)


def masks_exit(command, line):
    """Whether the exit code of a command that is no known test command can hide a failure."""
    parsed = bash_ast.read_command(command)
    if not parsed.readable or any(compound.kind != "command_substitution" for compound in parsed.compounds):
        return True

    outer = [statement for statement in parsed.statements if not statement.compound]
    if outer and outer[0].words[:1] == ("cd",):
        outer = outer[1:]
    inner = [statement for statement in parsed.statements if statement.compound]
    piped = any(statement.operator == "|" for statement in outer)
    ban = is_search_ban(command, line)
    hiding = [*inner, *outer] if piped else inner
    if (
        any(statement.negated and statement.words[:1] not in TEST_PROGRAMS for statement in parsed.statements)
        or any(statement.background or statement.operator not in ("", "&&", "|") for statement in outer)
        or ((ban or piped) and not _is_search_pipeline(outer, counted=ban))
        or any(">" in redirect.operator for statement in hiding for redirect in statement.redirects)
        or (parsed.compounds and any(statement.words[:1] not in TEST_PROGRAMS for statement in outer))
    ):
        return True

    substitutions = {}
    for statement in inner:
        substitutions.setdefault(statement.compound, []).append(statement)
    return any(
        len(compound) > 1 or not _is_search_pipeline(steps, counted=True) for compound, steps in substitutions.items()
    )


def shape_refusal(command):
    """Why the close cannot run the test command as written, or ""."""
    parsed = bash_ast.read_command(command)
    if not parsed.readable or any(statement.operator not in {"", "&&"} for statement in parsed.statements):
        return "its steps must propagate failure with &&"
    if len(check_scope.test_steps(command)) > 1:
        return "list each test command separately"
    return ""


def item_refusal(command, line, repo):
    """The blocked line of an item whose command the close does not run, or ""."""
    if is_owed(command, repo):
        refusal = shape_refusal(command)
    elif masks_exit(command, line):
        refusal = MASKED_EXIT
    else:
        refusal = ""
    return f"`{command}`: {refusal}; edit the plan item" if refusal else ""


def needs_passed_test(command, lines):
    """Whether a command that is no known test command is tagged as a test or runs test files."""
    if any(plan_format.is_test_verified(line) for line in lines):
        return True
    steps = check_scope.step_words_after_wrappers(command)
    return any(whole_suite_steps.no_file_test_arguments(words) for words in steps)


def _add_owed(found, item, repo):
    command = item.command
    if command not in found.commands and is_owed(command, repo):
        gone = _missing_targets(command, repo)
        if gone:
            found.blocked.append(f"`{command}` names a test file that is gone: {', '.join(gone)}")
    bucket = found.quick if is_quick(command) else found.long
    if item not in bucket:
        bucket.append(item)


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


def _is_red(row):
    verdict = row.get("verdict")
    if verdict == RAN:
        return row["exit"] != 0
    return verdict in (FAILED, NOT_COMPARABLE, UNJUDGED)


def _met_by_full_check(checkout, command, result):
    """The proof the repo's full check gives the command now, or ""; a newer red `result` of its own wins."""
    repo = checkout.repo
    declared = local_check.declared_quality_check(repo)
    if declared is None or declared.command != command:
        return ""

    red_at = result["at"] if result and _is_red(result) else None
    problem, finished = full_check_receipt.check_latest_receipt(repo)
    if not problem and finished.get("result") == PASSED:
        older = red_at is not None and iso_time.parse_iso_timestamp(finished["ts"]).timestamp() < red_at
        lines = [item.line for item in checkout.commands.owed if item.command == command]
        needed = finished.get("log") and (is_owed(command, repo) or needs_passed_test(command, lines))
        log = pathlib.Path(finished.get("log") or "")
        untested = needed and not (log.is_file() and shows_passed_test(log.read_text(errors="replace")))
        usable = not older and not untested
        if usable:
            return "the full-check receipt on this tree"
    # CI stores no time to compare with, so the command's own red result wins.
    if red_at is None and not ci_run.head_tree_runs_reason(repo):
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


def command_status(checkout, command):
    """The Status of one command: its own green result, else that of the run it shares."""
    own = _own_status(checkout, command)
    run = checkout.shared_runs.get(command)
    if own.verdict in GREEN or not run:
        return own

    shared = _own_status(checkout, run)
    result, _answer = _latest_rows(checkout, run)
    # No row yet means waiting, never red; a run left to CI or not runnable here proves nothing, even if answered.
    if result is None or result["verdict"] in (DEFERRED, CANNOT_RUN):
        return own
    if not command_cover.ran_any_of(command, checkout.repo, result.get("ran_labels", [])):
        return own
    if shared.verdict in GREEN:
        if own.row and _is_red(own.row) and own.row["at"] > shared.row["at"]:
            return own
        covered_by = f"green in `{run}`"
        if shared.verdict != PASSED:
            covered_by = f"{covered_by}, {shared.verdict}: {shared.reason}"
        return Status(COVERED, covered_by, shared.row)
    if shared.verdict == ANSWERED:
        return Status(ANSWERED, f"{shared.reason}, for `{run}`", shared.row)
    step = "answer or fix" if shared.verdict in ANSWERABLE else "fix"
    return Status(SHARED_RUN_NOT_GREEN, f"{step} `{run}`, which is {shared.verdict}", own.row)


def _latest_rows(checkout, command):
    """(result row, answer row) that count for the command, each None when there is none."""
    quick = is_quick(command)
    exact = (checkout.tree, checkout.head, checkout.plan_digest)
    result = None
    answer = None
    for row in close_rows(checkout.repo):
        if row["command"] != command:
            continue
        if quick and (row["tree"], row["head"], row.get("plan_digest")) != exact:
            continue
        if not quick and not _same_work(checkout.repo, row["tree"], checkout.tree, checkout.plan):
            continue
        if row["kind"] == RESULT_ROW:
            result = row
        elif row["head"] == checkout.head:
            answer = row
    return result, answer


def _own_status(checkout, command):
    """The Status the command's own rows and proofs give it."""
    result, answer = _latest_rows(checkout, command)
    # A run that only ran is judged from its log, so without the log there is no result.
    if result and result["verdict"] == RAN and not pathlib.Path(result["log"]).is_file():
        result = None

    settled = _status_from_rows(checkout, result, answer)
    if settled:
        return settled
    proof = _met_by_full_check(checkout, command, result)
    if proof:
        return Status(PASSED, proof, result)
    if result:
        return Status(result["verdict"], result.get("reason", ""), result)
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
    if needs_passed_test(item.command, [item.line]) and not shows_passed_test(output):
        return Status(FAILED, f"{NO_PASSED_TEST}; log {log}", status.row)
    # The only substitutions the close runs are inside `test`, which prints nothing itself.
    if output.strip() and bash_ast.read_command(item.command).compounds:
        return Status(FAILED, f"the command inside `$(...)` printed an error; log {log}", status.row)
    return Status(PASSED, status.reason, status.row)


def item_status(checkout, item):
    """The Status of one item: FAILED for one the close does not run."""
    refusal = item_refusal(item.command, item.line, checkout.repo)
    if refusal:
        return Status(FAILED, refusal)
    status = command_status(checkout, item.command)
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


def record_triage(repo, criteria, problems):
    """Store what the close still knows to be wrong on the current tree: `problems`, empty for nothing."""
    tree = work_tree_id(repo)
    append_close_row(repo, TRIAGE_ROW, "", tree, criteria=criteria, problems=problems)


def long_run_refusal(checkout):
    """Why the long tests may not start, or "". A long item with no result is no reason: that run is there to get
    it."""
    repo = checkout.repo
    statement = next((row for row in reversed(close_rows(repo)) if row["kind"] == TRIAGE_ROW), None)
    if statement is None:
        return "no triage statement is recorded (review/close_commands.py triage)"
    if not _same_work(repo, statement["tree"], checkout.tree, checkout.plan):
        return "the triage statement was made on another tree; record it again"
    if statement["problems"]:
        return "the triage statement lists open problems: " + "; ".join(statement["problems"])
    if checkout.commands.blocked:
        return "; ".join(checkout.commands.blocked)

    if not statement["criteria"]:
        return ""
    return verifier_rows.credit_problem(repo) or ""


def quick_refusal(checkout):
    """Why the quick items do not yet let the long tests start, or ""."""
    for item in checkout.commands.quick:
        status = item_status(checkout, item)
        if status.verdict not in SATISFIED:
            line = status_line(item.command, status)
            return f"a quick check is not satisfied (review/close_commands.py run --quick): {line}"
    return ""


def checkout_problem(checkout):
    """ "" when every item the plan owes has a result that counts, else one line each."""
    lines = list(checkout.commands.blocked)
    for item in checkout.commands.owed:
        status = item_status(checkout, item)
        if status.verdict not in SATISFIED:
            lines.append(status_line(item.command, status))
    if not lines:
        return ""
    unique_lines = dict.fromkeys(lines)
    header = "the close run does not cover every plan check"
    header = f"{header} (review/close_commands.py run, or run --quick for a quick check):\n"
    return header + "\n".join(unique_lines)


def problem(repo, plan):
    """checkout_problem of the current work tree, or why it cannot be checked."""
    try:
        checkout = read_checkout(repo, plan)
        return checkout_problem(checkout)
    except (plan_format.PlanFormatError, worktree_snapshot.WorkTreeTreeError, OSError, ValueError) as error:
        return f"the close run cannot be checked: {error}"
