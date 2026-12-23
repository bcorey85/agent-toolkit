#!/usr/bin/env python3
"""full_check.py — the review loop's one full check of a phase, under a time limit.

    full_check.py <repo> --log <path> [--timeout <seconds>] [--base <rev>] [--plan <path> --phase <id>]
    full_check.py <repo> --log <path> --close [--plan <path>] [--base <rev>]
    full_check.py <repo> --log <path> --targeted --base <rev> [--plan <path> --phase <id>]

Runs the repo's resolved check (CLAUDE.local.md entry, CLAUDE.md `Quality check:` line, or check_discovery.py;
skipped under `Full suite: CI` or the suites-on-GitHub setting), inside the shared systemd memory-capped slice when
available. Prints `full check: <result>` (`passed`, `passed (check only; CI runs the full suite)`,
`passed (lint only; no test result)`, `unverified`, `failed`, `setup fault`, or `not run (...)`), `summary:`, `tree:`,
and `command:`, and writes the full-check receipt
(lib/full_check_receipt.py). A failed whole check is compared with `--base` and prints `pre-existing failure:` when
every failed part fails the same way there; it still fails. With `--targeted`, runs only changed-path commands and
writes targeted evidence instead.
Exit 0, 1 on failure or setup fault, 2 on usage error. With `--targeted`: 0 when it passed or every failure is on the
base, 1 on a failure or a tree that stays changed, 2 on a setup fault or usage error, 3 on no result (timed out,
interrupted, a suite killed by a stop signal, or the wait for another targeted check ran out)."""

import argparse
import contextlib
import os
import pathlib
import shlex
import signal
import subprocess
import sys
import time
from typing import NamedTuple

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(SCRIPT_DIR.parent / folder) for folder in (".", "review", "code", "lib", "telemetry")]

import base_failure_run
import check_output
import check_parts
import check_scan
import check_scope
import close_proof
import collision_retry
import expected_red
import format_files
import full_check_receipt
import full_check_targeted
import gate_env
import github_run
import lint_commands
import memory_cap_scope
import plan_format
import process_group
import reviewed_tree
import script_utils
import suites_on_github
from check_output import (
    is_setup_fault,
    missing_path,
    missing_tool_text,
    tail_with_failing_tests,
)
from ci_run import RUN_BEHIND_TREE, RUN_VERIFIED, run_verdict
from full_check_base import (
    CHECK_COMMAND_ERROR_PREFIX,
    CHECK_ONLY_PASSED,
    DEFAULT_DIFF_BASE,
    DEFAULT_TIMEOUT_SECONDS,
    ENVIRONMENT_GAP_PREFIX,
    FAILED_EXIT_ZERO,
    FAILED_LINT_SETTING_SKIPPED,
    LINT_ONLY_PASSED,
    LINT_RULE_LINE,
    NOT_RUN_CALLER_SKIPPED,
    NOT_RUN_CI,
    NOT_RUN_INTERRUPTED,
    NOT_RUN_NO_CHECK,
    NOT_RUN_NO_PART,
    NOT_RUN_SETTING_SKIPPED,
    NOT_RUN_TIMEOUT,
    PASSED,
    SETUP_FAULT,
    SOURCE_DISCOVERED,
    TAIL_LINES,
    UNFILLED_LOG_NAME,
    UNVERIFIED,
    caller_ci_result,
    changed_paths_since,
    declared_missing_modules,
    empty_details,
    existed_at_base,
    failing_step_lines,
    full_suite_runs_in_ci,
    is_setup_fault_result,
    not_run_wrong_part_result,
    print_result,
    pyproject_names,  # noqa: F401
    resolved_check,
    resolved_check_command,
)
from full_check_base import (
    fault_note as fault_note,
)
from full_check_base import (
    is_unverified as is_unverified,
)
from test_run_output import MAX_RUNNER_SUMMARIES, passed_test_count, runner_summaries
from worktree_snapshot import CHANGE_KINDS, WorkTreeTreeError, changes_since, take


def close_refusal(repo, plan):
    """Why the whole check of a close may not start, or "". A close state that cannot be read refuses."""
    try:
        root = pathlib.Path(repo).resolve()
        checkout = close_proof.read_checkout(root, root / plan if plan else None)
        return close_proof.long_run_refusal(checkout) or close_proof.quick_refusal(checkout)
    except (plan_format.PlanFormatError, WorkTreeTreeError, OSError, ValueError) as error:
        return f"the close state cannot be read: {error}"


def run_check_command(repo, check_command, log, timeout, env, on_start):
    """The exit code of the command run through the shell in the repo, output to the log; None when it ran past the
    limit and was killed with its process group. On a machine with a systemd user manager the command runs inside the
    shared capped slice; `systemd-run --scope` execs it in place, so the pid and the process group stay the check's."""
    command, use_shell = memory_cap_scope.shell_popen_args(check_command)
    log_path = pathlib.Path(log)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("w") as handle:
        process = None
        try:
            with process_group.stop_requests.held():
                process = subprocess.Popen(
                    command,
                    shell=use_shell,
                    cwd=repo,
                    stdout=handle,
                    stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL,
                    env=env,
                    start_new_session=True,
                )
                if on_start:
                    on_start(process.pid)
            return process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            kill_check(process)
            return None
        except process_group.StopRequested:
            if process:
                kill_check(process)
            raise


def kill_check(process):
    # The stop can land after the command was reaped, when its group is already gone.
    with contextlib.suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGKILL)
    process.wait()


def run_check_command_retrying_collision(repo, check_command, log, timeout, env, on_start):
    """run_check_command, run once more after a wait when the first run failed on a test-database collision (another
    run of the same tests shares the database). The retry rewrites the log; a second collision stays in it for
    failed_run_result to report. The retry gets what the timeout has left after the first run and the wait; with
    less than collision_retry.MIN_COMMAND_SECONDS left, no retry runs and the collided log stands."""
    started = time.monotonic()
    exit_code = run_check_command(repo, check_command, log, timeout, env, on_start)
    if exit_code in (0, None):
        return exit_code

    first_output = pathlib.Path(log).read_text(errors="replace")
    seconds_left = timeout - (time.monotonic() - started)
    retry_timeout = collision_retry.collision_retry_seconds(exit_code, first_output, seconds_left)
    if retry_timeout is None:
        return exit_code

    collision_retry.wait_out_collision()
    return run_check_command(repo, check_command, log, retry_timeout, env, on_start)


def replay_recorded_run(recorded, log):
    """Put a recorded run's output in the log, as a fresh run would, and return its exit code."""
    log_path = pathlib.Path(log)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    script_utils.write_text_atomically(log_path, recorded.output)
    return recorded.row["exit"]


def record_changes(details, before, log):
    """Fill each CHANGE_KINDS list in `details` with the files the check changed since `before`, leaving out the log."""
    log_path = pathlib.Path(log).resolve()
    for kind, paths in zip(CHANGE_KINDS, changes_since(before), strict=True):
        details[kind] = [path for path in paths if (before["root"] / path).resolve() != log_path]


def skip_outcome(skipped, setting_skipped):
    if skipped:
        return NOT_RUN_CALLER_SKIPPED, ""
    if setting_skipped:
        return NOT_RUN_SETTING_SKIPPED, full_check_receipt.SKIPPED_BY_SETTING
    return None


def pre_run_outcome(repo, check_command, base, left_out, in_ci, gate, skipped, setting_skipped):
    """(result, satisfied, is_skipped, skipped_by) when no check command should run, else None. `gate` is the
    (ci_run, verdict) of a CI gate that stands, else None."""
    if gate:
        gate_run, verdict = gate
        return caller_ci_result(gate_run, verdict.reason), verdict.kind == RUN_VERIFIED, False, ""
    skip = skip_outcome(skipped, setting_skipped)
    if skip:
        skipped_result, skipped_by = skip
        return skipped_result, True, True, skipped_by
    if check_command is None:
        narrowed_away = not in_ci and not left_out and discovered_check_narrowed_away(repo, base)
        return no_command_result(in_ci, left_out, narrowed_away), True, False, ""
    mismatch = check_parts.uncovered_diff_parts(check_command, repo, changed_paths_since(repo, base))
    if mismatch and in_ci:
        return NOT_RUN_CI, True, False, ""
    if mismatch:
        covered, untouched = mismatch
        return not_run_wrong_part_result(covered, untouched), False, False, ""
    return None


def standing_gate(repo, ci_run, log, setting_on):
    """(ci_run, lib/ci_run.py's verdict) when the caller's CI gate decides this run, else None. With the
    suites-on-GitHub setting on, a green run the tree moved past (a fix pass) drops the gate: the run goes on as one
    with no --ci-gate. Fails closed: any other unverified run keeps the gate and leaves the receipt unsatisfied."""
    if not ci_run:
        return None

    verdict = run_verdict(repo, ci_run, log)
    if verdict.kind == RUN_BEHIND_TREE and setting_on:
        return None

    return ci_run, verdict


def run(
    repo,
    check_command,
    log,
    timeout,
    env=None,
    on_start=None,
    base=None,
    left_out=(),
    receipt=True,
    source=None,
    ci_run="",
    skipped=False,
    setting_skipped=False,
    setting_on=False,
    targeted=False,
    check_only=False,
    recorded=None,
):
    """Run the full check once. With `recorded` (a lib/command_runs.py RecordedRun of this command) no process starts:
    the stored output goes to the log and is judged as a fresh run's is. A targeted run's `details["exit_code"]` is the
    command's exit code. With `ci_run` (the caller's ruling that this CI run is the test gate) no command runs:
    lib/ci_run.py asks GitHub about the named run, the receipt row is satisfied only when the run is green on the
    reviewed head and the work tree equals HEAD apart from the log and the notes paths, and the result is
    caller_ci_result(ci_run) with `; not verified: <reason>` otherwise, unless `setting_on` or `setting_skipped` and
    the run is green but behind the tree: then the run goes on as one with no `ci_run` and `details["ci_gate"]` is
    False. With `skipped` (the caller turned the check
    off) or `setting_skipped` no command runs either: a satisfied receipt marked `skipped` (only the review loop's
    hand-back gate accepts it) and NOT_RUN_CALLER_SKIPPED, or NOT_RUN_SETTING_SKIPPED with `skipped_by: setting`. A
    `setting_skipped` run still lints the files changed against `base`: a lint failure is
    FAILED_LINT_SETTING_SKIPPED with an unsatisfied receipt.

    Returns (result, the log's last lines, details). The details hold `summaries` (the
    runner's own summary lines), `changed` (tracked files the command rewrote) and `created` (files it created), all
    lists, both kinds of file left in place. On a lint
    failure the lines are the failing step's lines, not the log's last lines. `on_start`, when given, is called with
    the pid of the process group the check leads.

    `check_command` is the declared `Quality check:` command, or it with the Expected red steps in `left_out` taken out
    (phase_check); None when there is none, the entries leave out all of it, or the diff against `base` touches
    none of the discovered check's parts (NOT_RUN_NO_PART). The command is run as given: the
    caller takes it from resolved_check_command(repo, base), so a discovered check is already narrowed to the parts
    the diff against `base` touches. `source` names where a command the
    caller overrode came from (the started row records it; default the resolved check's source). It runs in one
    shell. With `receipt` the run writes its receipt rows and
    `details["tree"]` holds the fingerprint of the tree after the check (None without a receipt, outside a git work
    tree, or when git cannot fingerprint it)."""
    gate = standing_gate(repo, ci_run, log, setting_on or setting_skipped)
    details = {**empty_details(), "tree": None, "ci_gate": gate is not None}
    in_ci = gate is not None or full_suite_runs_in_ci(repo)
    run_id = None
    start = None
    if receipt and not targeted:
        # Only the receipt rows read the resolution; a bare run needs no discovery.
        whole = resolved_check(repo, base)
        # A CI-gated or skipped run starts no command, so the started row names none.
        started_command = None if gate or skipped or setting_skipped else check_command
        narrowed_or_remote = in_ci or ci_run or left_out or source
        start = state_to_compare(repo, log, started_command, whole.command, narrowed_or_remote)
        run_id = full_check_receipt.write_started_row(
            repo, whole.command, started_command, left_out, source=source or whole.source
        )

    def finish(result, tail, exit_code=0, satisfied=False, is_skipped=False, skipped_by=""):
        if run_id:
            details["tree"] = checked_tree_fingerprint(repo, log)
            full_check_receipt.write_finished_row(
                repo,
                run_id,
                result,
                exit_code,
                result == NOT_RUN_TIMEOUT,
                in_ci,
                satisfied,
                details["tree"],
                log,
                is_skipped,
                skipped_by,
                ci_gate=gate is not None,
                base_failure=details.get("base_failure"),
            )
        return result, tail, details

    early = (
        None
        if targeted
        else pre_run_outcome(repo, check_command, base, left_out, in_ci, gate, skipped, setting_skipped)
    )
    if early is not None:
        early_result, satisfied, is_skipped, skipped_by = early
        lint_output = setting_skip_lint_output(repo, base, skipped_by)
        if lint_output:
            return finish(FAILED_LINT_SETTING_SKIPPED, lint_output, 1)
        return finish(early_result, "", satisfied=satisfied, is_skipped=is_skipped, skipped_by=skipped_by)

    if run_id:
        write_step_rows(repo, run_id, check_command)

    env = env if targeted else gate_env.repo_check_env(repo, env=env)
    if recorded is None:
        before = take(repo)
        exit_code = run_check_command_retrying_collision(repo, check_command, log, timeout, env, on_start)
        record_changes(details, before, log)
    else:
        exit_code = replay_recorded_run(recorded, log)
    details["exit_code"] = exit_code

    output = pathlib.Path(log).read_text(errors="replace")
    tail = "\n".join(output.splitlines()[-TAIL_LINES:])
    all_summaries = runner_summaries(output, limit=None)
    details["summaries"] = all_summaries[:MAX_RUNNER_SUMMARIES]
    verdict = check_output.check_verdict(check_command, exit_code, output)
    unfinished = unfinished_result(verdict, exit_code, targeted)
    if unfinished:
        return finish(unfinished, tail, exit_code)
    if exit_code == 0:
        # An exit 0 satisfies the receipt unless the runner's summary reports failures (a swallowed red suite) or the
        # run ran no test: the output says so and shows no passed test. A step or package that ran none beside tests
        # that passed keeps the receipt. No summary at all leaves the verdict to the exit code.
        ran_no_test = not check_only and verdict == check_output.NO_TESTS_RAN and passed_test_count(output) == 0
        fallback = no_summary_result(check_command, targeted, in_ci, check_only)
        result, result_tail = clean_exit_result(verdict, output, tail, bool(all_summaries), fallback, ran_no_test)
        satisfied = result != FAILED_EXIT_ZERO and not ran_no_test
        return finish(result, result_tail, 0, satisfied=satisfied)

    result, failure_lines = failed_run_result(repo, base or DEFAULT_DIFF_BASE, exit_code, output, tail)
    compare_failed_check(repo, check_command, log, base, start, result, output, details, env, timeout)
    return finish(result, failure_lines, exit_code)


def unfinished_result(verdict, exit_code, targeted):
    """The result of a command that ran to no verdict, else None. Only a targeted run reads a stop signal that way."""
    if verdict == check_output.NOT_RUN:
        return NOT_RUN_TIMEOUT
    if targeted and process_group.is_stop_exit(exit_code):
        return NOT_RUN_INTERRUPTED
    return None


class FailedPart(NamedTuple):
    """`name` is empty for a check that is not a joined one."""

    name: str
    command: str
    output: str
    exit_code: int


def checkout_state(repo, log):
    return script_utils.head_commit(repo), full_check_receipt.current_fingerprint(repo, log)


def failed_parts(command, output, exit_code):
    """Each failed part of a joined check, or the whole check when it is not joined. None when the output's PART lines
    do not name every part once, in order."""
    parts = check_parts.part_commands(command)
    if parts is None:
        return [FailedPart("", command, output, exit_code)]

    results = check_parts.part_results(output)
    if [result.name for result in results] != [name for name, _part_command in parts]:
        return None

    commands = dict(parts)
    return [
        FailedPart(result.name, commands[result.name], result.text, result.code) for result in results if result.code
    ]


def judged_runs(repo, parts, base, env, timeout):
    """(the receipt's entry for each failed part, "") when all are excused, else (None, why one is not)."""
    runs = []
    for part in parts:
        label = f"part `{part.name}`: " if part.name else ""
        judgment = base_failure_run.judge_against_base(
            repo, part.command, part.output, part.exit_code, base, timeout, env, run
        )
        if judgment is None:
            return None, f"{label}no test runner can be read from the command, so its failure is never excused"
        if not judgment.excused:
            return None, f"{label}{judgment.note}"

        entry = judgment.entry
        # The entry's command is the one that ran on the base, which the stored row is keyed by.
        runs.append(
            {"command": entry["command"], "run_id": entry["base_run"], "exit": part.exit_code, "tests": entry["tests"]}
        )
    return runs, ""


def state_to_compare(repo, log, command, whole_command, narrowed_or_remote):
    """checkout_state before a check that can be compared with the base (the whole resolved command, run here), else
    None."""
    if not command or command != whole_command or narrowed_or_remote:
        return None
    return checkout_state(repo, log)


def comparison_base(repo, log, base, start, details):
    """(the base commit to compare a failed check with, "") or (None, why nothing is compared)."""
    if not base:
        return None, "no --base was given"
    if any(details[kind] for kind in CHANGE_KINDS):
        return None, "the check changed files"
    if not all(start) or start != checkout_state(repo, log):
        return None, "HEAD or the work tree changed during the check"
    sha = full_check_receipt.comparison_ancestor(repo, base)
    if not sha:
        return None, f"`{base}` is not an ancestor of HEAD"
    return sha, ""


def compare_failed_check(repo, command, log, base, start, result, output, details, env, timeout):
    """Set details["base_failure"] when every failed part of the whole check fails the same way on the base commit, else
    say why in details["base_notes"]. `start` is state_to_compare from before the check."""
    if not start or result != "failed (exit 1)":
        return
    notes = details["base_notes"] = []
    sha, refusal = comparison_base(repo, log, base, start, details)
    if refusal:
        notes.append(f"nothing was compared with the base: {refusal}")
        return
    parts = failed_parts(command, output, details["exit_code"])
    if parts is None:
        notes.append("nothing was compared with the base: the failed parts of the check cannot be told apart")
        return

    try:
        runs, reason = judged_runs(repo, parts, sha, env, timeout)
    except base_failure_run.BaseRunNoResultError as error:
        runs, reason = None, str(error)
    except (ValueError, OSError) as error:
        runs, reason = None, f"the base evidence cannot be read: {error}"
    if reason:
        notes.append(reason)
        return
    if start != checkout_state(repo, log):
        notes.append("nothing is excused: HEAD or the work tree changed during the comparison")
        return

    details["base_failure"] = {"commit": sha, "runs": runs}
    details["base_failure_tests"] = [test for entry in runs for test in entry["tests"]]


def changed_files_lint_output(repo, base):
    """Each failing linter's command and output for the files changed against `base` (HEAD with none), or "" when
    the repo's linters pass or none applies."""
    changed = script_utils.changed_files(repo, base or DEFAULT_DIFF_BASE)
    problems = format_files.lint_problems(str(repo), changed)
    return "\n".join(f"$ {command}\n{output}" for command, output in problems)


def setting_skip_lint_output(repo, base, skipped_by):
    """The lint failures of a run the suites-on-GitHub setting skipped, "" for any other run."""
    if skipped_by != full_check_receipt.SKIPPED_BY_SETTING:
        return ""
    return changed_files_lint_output(repo, base)


def no_summary_result(check_command, targeted, in_ci, check_only):
    """The result of a clean exit that shows no runner summary."""
    allows_check_only = check_only or (
        (not check_scope.runs_tests(check_command) if targeted else in_ci) and check_scope.is_readable(check_command)
    )
    if allows_check_only:
        return CHECK_ONLY_PASSED
    if not targeted and not in_ci and lint_commands.runs_only_lint(check_command):
        return LINT_ONLY_PASSED
    return UNVERIFIED


def clean_exit_result(verdict, output, tail, has_summaries, fallback, ran_no_test):
    """(result, the lines that show it) for a check whose command exited 0, from check_output.check_verdict. A run
    that ran no test is UNVERIFIED, whatever `fallback` says."""
    if verdict == check_output.FAILED_EXIT_ZERO:
        return FAILED_EXIT_ZERO, tail_with_failing_tests(output, tail)
    if ran_no_test:
        return UNVERIFIED, tail
    if verdict == check_output.PASSED and has_summaries:
        return PASSED, tail
    return fallback, tail


def discovered_check_narrowed_away(repo, base):
    """Called by run() when check_command is None, nothing is left out and the run is not in CI: True when the repo
    gives a whole-repo check (no base) but the paths changed against `base` touch none of its parts. False with no
    base."""
    if not base:
        return False

    return resolved_check(repo).command is not None


def no_command_result(in_ci, left_out, narrowed_away=False):
    """The result of a run with no command: the Expected red entries left out all of it, CI runs the suite and the repo
    names no check, the change touches no part of the discovered check (`narrowed_away`), or the repo names no check at
    all."""
    if left_out:
        return expected_red.not_run_result(left_out)
    if in_ci:
        return NOT_RUN_CI
    return NOT_RUN_NO_PART if narrowed_away else NOT_RUN_NO_CHECK


def write_step_rows(repo, run_id, check_command):
    """Write one receipt row per && step of the command (the whole command when it joins its steps another way): its
    text, whether it runs tests and its check scope. A `cd X` step moves the directory the later steps are judged in."""
    step_scopes = check_scan.and_step_scopes(check_command, pathlib.Path(repo))
    for index, (step, scope) in enumerate(step_scopes):
        full_check_receipt.write_step_row(repo, run_id, index, step, check_scope.runs_tests(step), scope)


def environment_gap_text(repo, exit_code, output):
    """What explains a failed check as an environment gap, or None. Each failed part, judged on its own section of the
    output (the whole output for a check that is not a joined one), needs a gap of its own: a declared module it
    misses, or a program it names as missing on a 127 exit. One failed part without a gap makes it a failure. A
    module gap is named ahead of a tool gap."""
    failed_results = [part for part in check_parts.part_results(output) if part.code != 0]
    if not failed_results:
        failed_results = [check_parts.PartResult("check", exit_code, output)]

    module_gaps = [declared_missing_modules(repo, part.text) for part in failed_results]
    tool_gaps = [missing_tool_text(part.code, part.text) for part in failed_results]
    if not all(modules or tool for modules, tool in zip(module_gaps, tool_gaps, strict=True)):
        return None

    first_module_gap = next((modules[0] for modules in module_gaps if modules), None)
    return first_module_gap or next(tool for tool in tool_gaps if tool)


def failed_run_result(repo, base, exit_code, output, tail):
    """(result, the lines that show it) for a check that exited non-zero."""
    log_lines = output.splitlines()
    failed_parts = check_parts.failed_part_names(log_lines)
    # A collision that outlasted the retry is the environment's fault, never a failure. A multi-part check is left
    # out: a setup-fault would hide a real failure in another part.
    if check_output.is_test_db_collision(output) and len(failed_parts) < 2:
        return f"{SETUP_FAULT} ({check_output.TEST_DB_COLLISION_FAULT})", tail_with_failing_tests(output, tail)

    gap = environment_gap_text(repo, exit_code, output)
    if gap:
        return f"{ENVIRONMENT_GAP_PREFIX}{gap})", tail

    # The command is wrong, not the code, when the missing path did not exist at the diff base either. A multi-part
    # check is left out: a not-run result would hide a real failure in another part.
    missing = missing_path(log_lines[-TAIL_LINES:])
    if missing and len(failed_parts) < 2:
        missing_path_line, path = missing
        if not existed_at_base(repo, base, path):
            return f"{CHECK_COMMAND_ERROR_PREFIX}{missing_path_line})", tail

    tail = tail_with_failing_tests(output, tail)
    # An undeclared missing module is a code failure here: the change may use a dependency it did not declare.
    if is_setup_fault(exit_code, output, repo, include_missing_modules=False):
        return f"{SETUP_FAULT} (exit {exit_code})", tail

    failing_lines = failing_step_lines(log_lines)
    if any(LINT_RULE_LINE.match(line) for line in failing_lines):
        return f"failed (exit {exit_code})", "\n".join(failing_lines)
    return f"failed (exit {exit_code})", tail


def is_failure(result):
    return result.startswith("failed")


def phase_check(repo, check_command, plan, phase, base=None):
    """(the command the phase's full check runs, None when the phase's Expected red lines leave out all of it; the
    Expected red entries left out). `plan` is the plan path, relative to the repo or absolute. With no plan or phase
    the command is as given. A plan that cannot be read raises OSError. `base` is the revision `check_command` was
    resolved for: an entry that names one step of a discovered check's parts leaves that step out of its part."""
    if not plan or not phase or not check_command:
        return check_command, []

    plan_lines = (pathlib.Path(repo) / plan).read_text().splitlines()
    command, left_out = expected_red.check_for_phase(check_command, plan_lines, phase)
    if left_out:
        return command, left_out
    return discovered_part_check(repo, check_command, expected_red.active(plan_lines, phase), base)


def discovered_part_check(repo, check_command, entries, base):
    """phase_check for the Expected red `entries` that name a step of a discovered check's parts: the check without
    those steps, and the entries it left out. `check_command` as given when it is no discovered check or no entry
    names a step."""
    unchanged = (check_command, [])
    if not entries:
        return unchanged

    resolved = resolved_check(repo, base)
    if resolved.source != SOURCE_DISCOVERED or resolved.command != check_command:
        return unchanged

    import check_discovery

    steps = check_discovery.discovered_check_steps(repo, changed_paths_since(repo, base))
    left_out = [entry for entry in entries if entry["command"] in steps]
    if not left_out:
        return unchanged

    left_out_steps = {entry["command"] for entry in left_out}
    return resolved_check(repo, base, left_out_steps).command, left_out


def checked_tree_fingerprint(repo, log):
    """The fingerprint (lib/reviewed_tree.py) of the repo's tree as the check left it, the log file left out, or
    None when the repo is no git work tree or git cannot fingerprint it (the result then carries no tree line)."""
    try:
        return reviewed_tree.work_tree_fingerprint(repo, log)
    except reviewed_tree.TreeFingerprintError as error:
        print(f"full_check: tree not fingerprinted: {error}", file=sys.stderr)
        return None


def main(argv, source=suites_on_github.DEFAULT_SOURCE):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("repo")
    parser.add_argument("--log", required=True)
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_SECONDS)
    parser.add_argument("--base", default=None)
    parser.add_argument("--plan")
    parser.add_argument("--phase")
    parser.add_argument("--targeted", action="store_true", help="run changed-path checks without full-check credit")
    ci_gate_help = (
        "a CI run the user ruled is the test gate; no command runs while the gate stands (with the "
        "suites-on-GitHub setting on, a green run behind the tree runs as with no --ci-gate)"
    )
    parser.add_argument("--ci-gate", default="", help=ci_gate_help)
    close_help = "the whole check of a close: ask first whether the long tests may start; --plan needs no --phase"
    parser.add_argument("--close", action="store_true", help=close_help)
    separator = argv.index("--") if "--" in argv else len(argv)
    args = parser.parse_args(argv[:separator])
    if UNFILLED_LOG_NAME.search(pathlib.Path(args.log).name):
        parser.error(f"--log name {pathlib.Path(args.log).name!r} holds an unfilled placeholder (`...`, `<` or `>`)")
    if bool(args.plan) != bool(args.phase) and not (args.close and args.plan):
        parser.error("--plan and --phase go together")
    if args.targeted:
        if args.close or args.ci_gate or separator < len(argv):
            parser.error("--targeted does not take --close, a CI gate or a handed command")
        return full_check_targeted.run_targeted(args, parser, run_fn=run)

    refusal = close_refusal(args.repo, args.plan) if args.close else ""
    if refusal:
        print(f"full check: not run (the long tests may not start: {refusal})")
        return 1

    declared = resolved_check_command(args.repo, args.base)
    command_words = argv[separator + 1 :]
    handed_command = shlex.join(command_words) if len(command_words) > 1 else "".join(command_words)
    if handed_command and handed_command != declared:
        note = f"full check: the handed command is not run; the declared check is: {declared or 'none'}"
        print(note, file=sys.stderr)

    try:
        phase_command, left_out = phase_check(args.repo, declared, args.plan, args.phase, args.base)
    except OSError as error:
        parser.error(f"--plan {args.plan}: {error.strerror}")

    setting = suites_on_github.read_setting(source)
    workflow = pathlib.Path(args.repo) / github_run.WORKFLOW_DIR / github_run.workflow_for(args.repo)
    setting_skipped = suites_on_github.skips_check(
        setting, full_suite_runs_in_ci(args.repo), phase_command, args.repo, workflow.is_file()
    )
    result, tail, details = run(
        args.repo,
        phase_command,
        args.log,
        args.timeout,
        base=args.base,
        left_out=left_out,
        ci_run=args.ci_gate,
        setting_skipped=setting_skipped,
        setting_on=setting.on and workflow.is_file(),
    )
    printed_command = None if setting_skipped or details.get("ci_gate") else phase_command
    print_result(result, details, left_out, details["tree"], printed_command)

    if is_failure(result) or is_setup_fault_result(result):
        print(tail)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
