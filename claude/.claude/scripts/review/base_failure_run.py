"""Runs of a test command on a clean temporary worktree of a commit, the store of the base commit's results, and the
judgment of a failure against them.

`judge_against_base` compares the failed tests of a run with those of the same command on the base commit. unittest and
Django print their report, so the finished run is read. Other runners write one, so the command runs again on a snapshot
of the work tree (`run_on_branch_snapshot`), which gets a copy of the checkout's ignored files; a first base run does
not. A failure that the first base run would excuse is compared with a second base run that has the copy, when the
checkout has ignored files; its row is also keyed by a digest of them.
`confirmed_base_failure` checks a full check's excused failure again before review credit, and runs nothing.
`base_run_result` also tells the targeted check which tracked files the command changes or
deletes on the base (`changed`) and which untracked files it creates (`created`). That ask runs the command as written,
since an added report flag can change which files a run writes. The base run happens at most once per (base, command,
environment digest, whether report flags were added): its row is stored in `full-check/base-failures.jsonl` of the
repo's git dir. A run that timed out or was killed by a stop signal stores no row, so the next ask runs the base again.
A row from another environment or another reader version is never reused. A command that uses a variable the digest
leaves out reuses only a row this process wrote.

The worktree lives in a folder named `base-run-<digest of this checkout's git dir>` under the system temp dir, outside
`.git` because jest finds no test under it, and is gone once `git worktree list` no longer lists it. It is removed
after every run, also on error or timeout, and a leftover one from a killed run is swept before the next. One lock per
checkout covers a branch run, and the store lookup through the row write of a base run.
Fail policy: the base never excuses a failure unless its blocks matched; a store that cannot be read or written raises
ValueError or OSError, which the caller turns into a setup fault. A worktree that cannot be made or removed is reported
and never raised past the run's own result."""

import contextlib
import hashlib
import json
import os
import pathlib
import sys
import tempfile
import time
import uuid
from collections.abc import Callable
from typing import NamedTuple

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent / folder) for folder in (".", "../lib")]

import base_environment
import command_targets
import comparison_guards
import failure_report
import file_lock
import full_check_receipt
import named_test_targets
import report_command
import script_utils
import worktree_snapshot
from failure_report import READER_VERSION, FailureReport
from full_check_base import CHECK_ONLY_PASSED, NO_RESULT_RESULTS, NOT_RUN_INTERRUPTED, NOT_RUN_TIMEOUT, PASSED
from gate_env import env_digest, uses_excluded_variable
from test_run_output import failed_count, missing_names

STORE_GIT_PATH = "full-check/base-failures.jsonl"
LOCK_GIT_PATH = "full-check/base-run.lock"
# git keeps refs under refs/worktree apart for each linked worktree.
SNAPSHOT_REF = "refs/worktree/base-run/snapshot"
WORKTREE_LINE_PREFIX = "worktree "
LOCKED_PROBLEM = "another base run of this checkout is still running"
CHANGED_ON_RERUN = "the failures changed when the command ran again on a copy of this branch"
NO_REPORT_FLAGS = "it ran without report flags"
# Why a failure is not excused.
ONLY_HERE, DIFFERS, NOT_COMPARED = "only here", "differs", "not compared"
# The run ids of the rows this process wrote.
_OWN_RUN_IDS = set()


class BaseResult(NamedTuple):
    """`unfinished` is the NO_RESULT_RESULTS value of a base run that ended with no result, else empty."""

    row: dict | None
    reason: str
    unfinished: str = ""


class ReportedRun(NamedTuple):
    """One run on a commit. `result` is empty when nothing ran; `report.problem` then says why, as it says how a run
    with a NO_RESULT_RESULTS result ended."""

    report: FailureReport
    result: str
    output: str
    details: dict
    changed: dict
    created: list


class BaseJudgment(NamedTuple):
    """`difference` is empty when excused, else ONLY_HERE, DIFFERS or NOT_COMPARED. `note` is for a person."""

    excused: bool
    difference: str
    entry: dict | None
    note: str


class _Comparison(NamedTuple):
    """This branch's failure and what a base run of `command` needs to be compared with it."""

    repo: str
    base: str
    command: str
    env: dict
    timeout: int
    run_fn: Callable
    blocks: dict
    exit_code: int


class BaseRunNoResultError(Exception):
    """A base run or report run the verdict needs timed out or was killed, so the check has no result."""


def store_path(repo):
    return script_utils.required_git_path(repo, STORE_GIT_PATH)


def parse_row(path, number, line):
    try:
        row = json.loads(line)
    except json.JSONDecodeError as error:
        raise ValueError(f"{path}:{number}: torn row: {error}") from error
    if not isinstance(row, dict):
        raise ValueError(f"{path}:{number}: row is not an object")

    expected_types = {"run_id": str, "base": str, "command": str, "timed_out": bool, "at": (int, float)}
    if row.get("reader") == READER_VERSION:
        expected_types |= {"problem": str, "exit": int, "report_flags": bool}
    expected_types |= {key: str for key in ("env_digest", "ignored_digest") if key in row}
    for key, expected in expected_types.items():
        if key not in row or not isinstance(row[key], expected):
            raise ValueError(f"{path}:{number}: row has no valid {key!r}")

    blocks = row.get("blocks", "missing")
    blocks_valid = blocks is None or (
        isinstance(blocks, dict)
        and all(isinstance(key, str) and isinstance(value, str) for key, value in blocks.items())
    )
    if not blocks_valid:
        raise ValueError(f"{path}:{number}: row has no valid 'blocks'")

    created = row.get("created")
    created_valid = created is None or (isinstance(created, list) and all(isinstance(item, str) for item in created))
    if not created_valid:
        raise ValueError(f"{path}:{number}: row has no valid 'created'")

    changed = row.get("changed")
    changed_valid = changed is None or (
        isinstance(changed, dict)
        and all(isinstance(key, str) and isinstance(value, (str, type(None))) for key, value in changed.items())
    )
    if not changed_valid:
        raise ValueError(f"{path}:{number}: row has no valid 'changed'")
    return row


def read_rows(path):
    """Every row of the store, oldest first. A torn line, a non-object or a row with a missing or mistyped key raises
    ValueError naming the file and line."""
    if not path.exists():
        return []

    rows = []
    with path.open(encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            rows.append(parse_row(path, number, line))
    return rows


def recorded_row(rows, base, command, digest, report_flags, ignored_digest=""):
    """The newest row for this base, command and environment digest whose run added report flags or not, as
    `report_flags` says, and had the ignored files of `ignored_digest` (none when empty), or None. A timed-out row, a
    row with no digest and a row of another reader version never match."""
    for row in reversed(rows):
        if row.get("reader") != READER_VERSION or row["timed_out"] or row["report_flags"] != report_flags:
            continue
        if row.get("ignored_digest", "") != ignored_digest:
            continue
        if row["base"] == base and row["command"] == command and row.get("env_digest") == digest:
            return row
    return None


def owned_folder(repo):
    """The temp folder of this checkout's base runs; each linked worktree has its own, so no sweep reaches another's."""
    git_dir = script_utils.git_output(repo, "rev-parse", "--absolute-git-dir")
    if not git_dir:
        raise OSError(f"git cannot name the git dir of {repo}")
    digest = hashlib.sha256(git_dir.encode()).hexdigest()[:12]
    temp_dir = pathlib.Path(tempfile.gettempdir()).resolve()
    return temp_dir / f"base-run-{digest}"


def claim_folder(folder):
    """Make `folder` for this user alone, or return why it cannot be used: the temp folder is shared."""
    if not folder.is_symlink():
        folder.mkdir(mode=0o700, exist_ok=True)
    if folder.is_symlink():
        return f"{folder} is a symlink"
    if folder.lstat().st_uid != os.getuid():
        return f"{folder} belongs to another user"
    folder.chmod(0o700)
    return ""


def listed_worktrees(repo):
    listing = script_utils.git_output(repo, "worktree", "list", "--porcelain")
    if not listing:
        return []
    return [
        pathlib.Path(line[len(WORKTREE_LINE_PREFIX) :])
        for line in listing.splitlines()
        if line.startswith(WORKTREE_LINE_PREFIX)
    ]


def remove_worktree(repo, worktree):
    """`git worktree remove --force` then `prune`. A failure is reported on stderr with the path, never raised."""
    for args in (("worktree", "remove", "--force", str(worktree)), ("worktree", "prune")):
        try:
            finished = script_utils.run_git(repo, *args)
        except OSError as error:
            print(f"base failure run: {' '.join(args)} failed for {worktree}: {error}", file=sys.stderr)
            continue
        if finished.returncode != 0:
            print(
                f"base failure run: {' '.join(args)} failed for {worktree}: {finished.stderr.strip()}", file=sys.stderr
            )


def sweep_leftovers(repo, folder):
    """Remove the worktrees a killed run left under the owned folder, and its scratch logs."""
    owned = folder.resolve()
    for worktree in listed_worktrees(repo):
        if worktree.resolve().parent == owned:
            remove_worktree(repo, worktree)
    for log_file in folder.glob("*.log"):
        log_file.unlink(missing_ok=True)


def run_on_commit(repo, commit, command, env, timeout, base, run_fn, *, with_report=True, fill=None):
    """The ReportedRun of `command` on a fresh worktree of `commit`. Without `with_report` the command runs as written;
    `fill(worktree)` adds what the run gets beyond the installed packages and the named environment folders. The caller
    holds the base run lock, so the sweep never removes a live worktree."""
    folder = owned_folder(repo)
    refusal = claim_folder(folder)
    if refusal:
        return _not_run(refusal)
    sweep_leftovers(repo, folder)
    worktree = folder / uuid.uuid4().hex
    added = script_utils.run_git(repo, "worktree", "add", "--detach", str(worktree), commit)
    if added.returncode != 0:
        problem = added.stderr.strip() or f"git worktree add exited {added.returncode}"
        return _not_run(problem)
    try:
        return _run_in_worktree(repo, worktree, command, env, timeout, base, run_fn, with_report, fill)
    finally:
        remove_worktree(repo, worktree)


def _not_run(problem):
    return ReportedRun(FailureReport(None, problem), "", "", {}, {}, [])


def _run_in_worktree(repo, worktree, command, env, timeout, base, run_fn, with_report, fill):
    dirs = base_environment.env_dirs(repo, command)
    base_environment.link_packages(repo, worktree)
    base_environment.link_env_dirs(repo, worktree, dirs)
    if fill:
        # After the links, so that no copy takes a link's place.
        try:
            fill(worktree)
        except OSError as error:
            print(f"base failure run: cannot copy the ignored files of {repo}: {error}", file=sys.stderr)
            return _not_run(f"the ignored files cannot be copied: {error}")
    log_file = worktree.parent / f"{worktree.name}.log"
    report_file = worktree.parent / f"{worktree.name}.xml"
    reported = report_command.report_command(repo, command, env, report_file)
    flags_left_out = not with_report and reported is not None and reported.adds_flags
    run_command, run_env = command, env
    if with_report and reported:
        run_command, run_env = reported.command, reported.env

    try:
        result, _tail, details = run_fn(
            worktree, run_command, str(log_file), timeout, env=run_env, base=base, targeted=True
        )
        if result in NO_RESULT_RESULTS:
            ending = "timed out" if result == NOT_RUN_TIMEOUT else "was killed by a stop signal"
            partial = log_file.read_text(errors="replace") if log_file.is_file() else ""
            return ReportedRun(FailureReport(None, ending), result, partial, details, {}, [])

        output = log_file.read_text(errors="replace")
        touched = [*details["changed"], *details["rewrote_edited"]]
        changed = worktree_snapshot.file_hashes(worktree, touched)
        ran = ReportedRun(None, result, output, details, changed, sorted(details["created"]))
        if flags_left_out:
            return ran._replace(report=FailureReport(None, NO_REPORT_FLAGS))
        report = _read_failures(worktree, reported, ran, report_file, dirs)
        return ran._replace(report=report)
    finally:
        log_file.unlink(missing_ok=True)
        report_file.unlink(missing_ok=True)


def _read_failures(worktree, reported, ran, report_file, env_folders):
    if reported is None:
        return FailureReport(None, "the command runs no test")
    if reported.problem:
        return FailureReport(None, reported.problem)
    if ran.details["exit_code"] == 0:
        if ran.result in (PASSED, CHECK_ONLY_PASSED):
            return FailureReport({}, "")
        return FailureReport(None, f"it exits 0 with the result `{ran.result}`")
    if reported.runner == report_command.UNITTEST:
        return failure_report.read_unittest(worktree, ran.output, env_folders)
    return failure_report.read_report(worktree, reported.folder, reported.runner, report_file, ran.output)


@contextlib.contextmanager
def _base_run_lock(repo, timeout):
    lock_path = script_utils.required_git_path(repo, LOCK_GIT_PATH)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with file_lock.hold_exclusive(lock_path, timeout):
        yield


def run_as_written(repo, commit, command, env, timeout, run_fn, fill):
    """The ReportedRun of `command`, with no report flags, on `commit`, under the base run lock."""
    try:
        with _base_run_lock(repo, timeout):
            return run_on_commit(repo, commit, command, env, timeout, commit, run_fn, with_report=False, fill=fill)
    except file_lock.LockTimeoutError as error:
        print(f"base failure run: {error}", file=sys.stderr)
        return _not_run(LOCKED_PROBLEM)


def run_on_branch_snapshot(repo, command, env, timeout, base, run_fn, ignored):
    """The ReportedRun of `command` on a snapshot commit of the work tree, with a copy of `ignored`, the IgnoredCopy of
    the checkout."""
    try:
        with _base_run_lock(repo, timeout):
            return _run_on_snapshot(repo, command, env, timeout, base, run_fn, ignored)
    except file_lock.LockTimeoutError as error:
        print(f"base failure run: {error}", file=sys.stderr)
        return _not_run(LOCKED_PROBLEM)


def _run_on_snapshot(repo, command, env, timeout, base, run_fn, ignored):
    def fill(worktree):
        base_environment.fill_worktree(repo, worktree, ignored, links=[])

    try:
        snapshot = worktree_snapshot.save_snapshot(repo, SNAPSHOT_REF)
        return run_on_commit(repo, snapshot, command, env, timeout, base, run_fn, fill=fill)
    except (worktree_snapshot.WorkTreeTreeError, script_utils.GitCallError) as error:
        print(f"base failure run: no snapshot of {repo}: {error}", file=sys.stderr)
        return _not_run(str(error))
    finally:
        script_utils.run_git(repo, "update-ref", "-d", SNAPSHOT_REF)


def base_run_result(repo, base, command, env, timeout, run_fn, *, why="", with_report=True, ignored=None):
    """BaseResult(row, reason): the stored row of `command` on the base commit under the environment `env` (digest in
    `env_digest`), run once per base, command, environment digest and `report_flags` when none exists. `with_report`
    asks for a run whose failures can be read, else for one of the command as written; `report_flags` says whether the
    run added any, so a command that needs none has one row for both asks. The row's `blocks` are the
    failed tests of the run (None when they cannot be compared, `problem` then saying why), its `exit` the exit code,
    its `changed` the hash of each tracked file the run changed, None for a deleted one, and its `created` the sorted
    untracked files the run left in the worktree. With no row, `reason` says why: the git error, or how the run ended
    with no result, which `unfinished` then names. `run_fn` is review/full_check.run. `why` goes into the line printed
    before a new run. With `ignored`, an IgnoredCopy, the run has a copy of those files and its own row, keyed by their
    digest too."""
    try:
        with _base_run_lock(repo, timeout):
            return _recorded_or_run(repo, base, command, env, timeout, run_fn, why, with_report, ignored)
    except file_lock.LockTimeoutError as error:
        print(f"base failure run: {error}", file=sys.stderr)
        return BaseResult(None, LOCKED_PROBLEM, NOT_RUN_TIMEOUT)


def _recorded_or_run(repo, base, command, env, timeout, run_fn, why, with_report, ignored):
    path = store_path(repo)
    support = report_command.report_support(repo, command)
    report_flags = with_report and support is not None and support.adds_flags
    ignored_digest = ignored.digest if ignored else ""
    recorded = recorded_row(read_rows(path), base, command, env_digest(env), report_flags, ignored_digest)
    if recorded and (not uses_excluded_variable(command) or recorded["run_id"] in _OWN_RUN_IDS):
        return BaseResult(recorded, "")

    def fill(worktree):
        base_environment.copy_ignored(repo, worktree, ignored)

    print(f"base run: started `{command}` on {base[:8]}: {why}", flush=True)
    fill_base = fill if ignored else None
    ran = run_on_commit(repo, base, command, env, timeout, base, run_fn, with_report=with_report, fill=fill_base)
    if not ran.result:
        return BaseResult(None, f"no base run was made: {ran.report.problem}")
    if ran.result in NO_RESULT_RESULTS:
        return BaseResult(None, f"the base run of this command {ran.report.problem}", ran.result)

    row = {
        "run_id": uuid.uuid4().hex,
        "base": base,
        "command": command,
        "env_digest": env_digest(env),
        "reader": READER_VERSION,
        "report_flags": report_flags,
        "blocks": ran.report.blocks,
        "problem": ran.report.problem,
        "exit": ran.details["exit_code"],
        "changed": ran.changed,
        "created": ran.created,
        "timed_out": False,
        "at": time.time(),
    }
    if ignored_digest:
        row["ignored_digest"] = ignored_digest
    script_utils.append_jsonl(path, row)
    _OWN_RUN_IDS.add(row["run_id"])
    return BaseResult(row, "")


def judge_against_base(repo, command, step_output, exit_code, base, timeout, env, run_fn):
    """Whether every failed test of a finished run of `command` fails the same way on the base commit, with the same
    exit code, both without and with the checkout's ignored files. None when the command runs no test. A store that
    cannot be read raises ValueError or OSError."""
    support = report_command.report_support(repo, command)
    if support is None:
        return None
    problem = support.problem or comparison_guards.failure_comparison_problem(repo, base, command, env)
    if problem:
        return _not_compared(problem)

    try:
        linked = base_environment.env_dirs(repo, command)
        ignored = base_environment.survey_ignored(repo, linked)
    except OSError as error:
        print(f"base failure run: cannot read the ignored files of {repo}: {error}", file=sys.stderr)
        return _not_compared(f"an ignored file cannot be read: {error}")
    if ignored.refusal:
        return _not_compared(ignored.refusal)

    branch = _run_for_branch_failures(
        repo, support.runner, command, step_output, exit_code, base, timeout, env, run_fn, ignored
    )
    if branch.blocks is None:
        return _not_compared(branch.problem)

    base_command = _command_on_base(repo, base, command, support.folder)
    if base_command is None:
        note = "fails only here: " + "; ".join(sorted(branch.blocks))
        return BaseJudgment(False, ONLY_HERE, None, note)

    comparison = _Comparison(repo, base, base_command, env, timeout, run_fn, branch.blocks, exit_code)
    bare = _judge_on_base_run(comparison, f"it fails here with {len(branch.blocks)} failed tests")
    if not bare.excused or not ignored.files:
        return bare

    copied = _judge_on_base_run(comparison, "the checkout has ignored files, which that run lacked", ignored)
    if copied.excused:
        return bare
    if copied.difference == NOT_COMPARED:
        return copied
    return _not_compared(f"the base fails otherwise when it has the checkout's ignored files: {copied.note}")


def _judge_on_base_run(comparison, why, ignored=None):
    """The BaseJudgment against one base run, which has a copy of `ignored` when given."""
    repo, base, command, env, timeout, run_fn, blocks, exit_code = comparison
    found = base_run_result(repo, base, command, env, timeout, run_fn, why=why, ignored=ignored)
    if found.unfinished == NOT_RUN_INTERRUPTED:
        raise BaseRunNoResultError(found.reason)
    if found.row is None:
        return _not_compared(found.reason)
    if found.row["blocks"] is None:
        return _not_compared(f"the base run: {found.row['problem']}")
    return _compare_with_base(command, base, blocks, found.row, exit_code)


def _run_for_branch_failures(repo, runner, command, step_output, exit_code, base, timeout, env, run_fn, ignored):
    """The FailureReport of this branch's failure; `problem` says why it cannot be compared. unittest and Django output
    is read as it is; any other runner's command runs again to write its report."""
    if runner == report_command.UNITTEST:
        return failure_report.read_unittest(repo, step_output, base_environment.env_dirs(repo, command))

    first_count = failed_count(runner, step_output)
    if first_count is None:
        return FailureReport(None, "the output shows no count of failed tests, so the tests may not have run")

    print(f"report run: started `{command}`", flush=True)
    ran = run_on_branch_snapshot(repo, command, env, timeout, base, run_fn, ignored)
    if ran.result == NOT_RUN_INTERRUPTED:
        raise BaseRunNoResultError(f"the report run of this command {ran.report.problem}")
    problem = _rerun_problem(runner, ran, step_output, first_count, exit_code)
    if problem:
        return FailureReport(None, problem)
    return ran.report


def _command_on_base(repo, base, command, folder):
    """`command` without the test files it names that the base commit lacks, None when that leaves it no target."""
    root = pathlib.Path(repo).resolve()
    missing = set()
    for target in named_test_targets.named_test_targets(command):
        named = target.split(named_test_targets.NODE_SEPARATOR, 1)[0]
        relative = os.path.normpath(os.path.join(folder, named))
        file = root / relative
        if not file.is_file() or not file.resolve().is_relative_to(root):
            continue
        if script_utils.run_git(repo, "cat-file", "-e", f"{base}:{relative}").returncode != 0:
            missing.add(file.resolve())
    if not missing:
        return command
    return command_targets.without_files(command, root, missing)


def _rerun_problem(runner, ran, first_output, first_count, exit_code):
    """Why the report run cannot stand for the run that failed, or ""."""
    if not ran.result:
        return f"no run on a copy of this branch was made: {ran.report.problem}"
    if ran.result in NO_RESULT_RESULTS:
        return f"the report run of this command {ran.report.problem}"

    second_count = failed_count(runner, ran.output)
    if ran.details["exit_code"] != exit_code or first_count != second_count:
        return CHANGED_ON_RERUN
    # The worktree can still lack what the checkout reaches, such as `../../<name>`, and so can the base run.
    if missing_names(ran.output) - missing_names(first_output):
        return CHANGED_ON_RERUN
    return ""


def _not_compared(reason):
    return BaseJudgment(False, NOT_COMPARED, None, f"cannot compare with the base: {reason}")


def _compare_with_base(command, base, blocks, row, exit_code):
    on_base = row["blocks"]
    only_here = failure_report.tests_failing_only_on_branch(blocks, on_base)
    differing = sorted(test for test, digest in blocks.items() if test not in only_here and on_base.get(test) != digest)
    notes = []
    if only_here:
        notes.append("fails only here: " + "; ".join(only_here))
    if differing:
        notes.append("fails differently on the base: " + "; ".join(differing))
    if notes:
        difference = ONLY_HERE if only_here else DIFFERS
        return BaseJudgment(False, difference, None, "; ".join(notes))
    if exit_code != row["exit"]:
        note = f"exits {exit_code} here and {row['exit']} on the base"
        return BaseJudgment(False, DIFFERS, None, note)

    tests = {test: blocks[test] for test in sorted(blocks)}
    entry = {"command": command, "base": base, "base_run": row["run_id"], "tests": tests}
    return BaseJudgment(True, "", entry, "")


def confirmed_base_failure(repo, base):
    """Whether the latest full check excused its failure against `base` and that still holds for this HEAD and tree.
    It never turns the check into a passing one."""
    started, rows = full_check_receipt.latest_run(repo)
    finished = full_check_receipt.finished_row(rows)
    base_failure = finished.get("base_failure") if finished else None
    # A row with no `runs` is of the older shape and earns nothing.
    if not base_failure or not base_failure.get("runs"):
        return False

    sha = full_check_receipt.comparison_ancestor(repo, base)
    if sha != base_failure["commit"] or finished["head"] != full_check_receipt.current_head(repo):
        return False
    if not finished["tree"] or finished["tree"] != full_check_receipt.current_fingerprint(repo, finished.get("log")):
        return False

    try:
        stored = {row["run_id"]: row for row in read_rows(store_path(repo))}
    except (OSError, ValueError) as error:
        print(f"base failure run: cannot read the base results for {sha}: {error}", file=sys.stderr)
        return False
    if not all(_row_holds(stored.get(run["run_id"]), sha, run) for run in base_failure["runs"]):
        return False
    return started["run_id"] == full_check_receipt.latest_run_id(repo)


def _row_holds(row, base, run):
    """Whether the stored base row still shows every failure the full check excused with it."""
    if not row or row.get("reader") != READER_VERSION or row["timed_out"] or row["blocks"] is None:
        return False
    if (row["base"], row["command"], row["exit"]) != (base, run["command"], run["exit"]):
        return False
    return all(row["blocks"].get(test) == digest for test, digest in run["tests"].items())
