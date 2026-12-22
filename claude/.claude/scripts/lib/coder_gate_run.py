"""Runs a hand-back gate's commands and assembles one run's result.

A command that hits COMMAND_TIMEOUT_SECONDS gave no test result: it is stored as timed_out, apart from failed, and
never blocks the call. The whole run has a time budget: a command gets at most the budget left, and one that cannot
start in what is left is stored as not-started. A test-database collision gets one retry 30 s later. A tracked file
that was clean before a command and is gone after it is put back from the index. Each finished command that left the
tree as it found it is recorded (lib/command_runs.py) for the targeted check to reuse; the gate never reads that record.

A denial stores the failed tests of each failure that lib/failed_test_rerun.py can name, and that coder's next run first
runs only them, inside the same budget. A sent test that fails again by name denies (it counts toward the cap) and
every other command is stored as not-run. Any other outcome goes on to all stored commands. The narrowed run is never
recorded."""

import time
from collections import namedtuple

import check_output
import code_run_folder
import collision_retry
import command_runs
import command_targets
import failed_test_rerun
import gate_env
import memory_cap_scope
import worktree_snapshot
from ansi_text import strip_ansi
from check_scope import names_django_test_run
from coder_gate_commands import fill_files, retry_stale_vitest, vitest_run_without_module_cache
from coder_gate_outcomes import (
    RESULT_FAILED,
    SortedFailures,
    classify_failures,
    command_outcomes,
    gate_outcome,
)

MAX_DENIES = 3
COMMAND_TIMEOUT_SECONDS = 1200
MIN_COMMAND_SECONDS = collision_retry.MIN_COMMAND_SECONDS

CommandRun = namedtuple("CommandRun", ["failures", "skipped", "timed_out", "not_started"])
GateFailure = namedtuple("GateFailure", ["command", "outcome", "output"])
GateContext = namedtuple("GateContext", ["repo_root", "environment", "plan", "budget_seconds", "started"])
# The earlier failed tests that fail again: their failures, and {command: selectors} of those tests.
StillFailing = namedtuple("StillFailing", ["failures", "failed_tests"])
GateCounts = namedtuple("GateCounts", ["failed", "timed_out", "setup_faults", "not_started"])
# What one gate run found, before it is counted against the coder. `failed_tests` is {command: selectors}.
GateResult = namedtuple("GateResult", ["commands", "outcome", "counts", "failures", "failed_tests"])
GateRunReport = namedtuple("GateRunReport", ["coder", "seconds", "counts", "failures"])


def _timeout_within_budget(budget_seconds, started):
    # The timeout for the next command, or None when too little budget is left for it to start.
    if budget_seconds is None:
        return COMMAND_TIMEOUT_SECONDS

    seconds_left = budget_seconds - (time.monotonic() - started)
    if seconds_left < MIN_COMMAND_SECONDS:
        return None
    return min(COMMAND_TIMEOUT_SECONDS, seconds_left)


def _failure_of(command, code, output, verdict):
    # The failure that a finished command's verdict makes, else None.
    if verdict == check_output.FAILED:
        return GateFailure(command, f"exit {code}", output)
    if verdict == check_output.FAILED_EXIT_ZERO:
        return GateFailure(command, "exit 0", output + check_output.SUMMARY_FAILURE_NOTE)
    if verdict == check_output.NO_TESTS_RAN:
        return GateFailure(command, "exit 0", output + check_output.NO_TEST_MATCHED_NOTE)
    if names_django_test_run(command) and check_output.NO_TESTS_RAN_OUTPUT.search(strip_ansi(output)):
        return GateFailure(command, "exit 0", output)
    return None


def _run_retrying_collision(command, repo_root, environment, command_timeout, budget_seconds, started):
    # (exit code, output, the timeout the last run used) of the command. A run that collided on a shared test
    # database waits and runs once more, in what the budget has left; when no time is left, or the retry collides
    # too, the collided output stands and classify_failures reads it as a setup-fault.
    if vitest_run_without_module_cache(command) is not None:
        command += " 2>&1"
    code, output = memory_cap_scope.run_capped_command(command, repo_root, environment, command_timeout)
    seconds_left = float("inf")
    if budget_seconds is not None:
        seconds_left = budget_seconds - (time.monotonic() - started)
    retry_seconds = collision_retry.collision_retry_seconds(code, output, seconds_left)
    if retry_seconds is None:
        return code, output, command_timeout

    collision_retry.wait_out_collision()
    retry_timeout = min(COMMAND_TIMEOUT_SECONDS, retry_seconds)
    code, output = memory_cap_scope.run_capped_command(command, repo_root, environment, retry_timeout)
    return code, output, retry_timeout


def _run_and_record(context, command, command_timeout, restored):
    # (exit code, output, the timeout the last run used). Deleted tracked files are put back after each command, so
    # the next one runs on the tree this one found.
    before = worktree_snapshot.take(context.repo_root)
    state = command_runs.state_before(context.repo_root, command, context.environment, context.plan)
    code, output, used_timeout = _run_retrying_collision(
        command, context.repo_root, context.environment, command_timeout, context.budget_seconds, context.started
    )
    retry_timeout = _timeout_within_budget(context.budget_seconds, context.started)
    final_code, final_output = retry_stale_vitest(
        command, context.repo_root, context.environment, retry_timeout, code, output
    )

    changed, rewrote_edited, created = worktree_snapshot.changes_since(before)
    finished = command_runs.finished_run(
        context.repo_root, final_code, final_output, [*changed, *rewrote_edited], created
    )
    restored.extend(worktree_snapshot.restore_deleted(before))
    # A pass of the cache-off retry is not a pass of the command as written.
    if final_code == code:
        command_runs.record_finished_run(command_runs.HAND_BACK_GATE, state, finished)
    return final_code, final_output, used_timeout


def _gate_context(gate, budget_seconds):
    repo_root = gate["repoRoot"]
    # The bound plan, so the gate builds the environment and the tree the targeted check builds.
    plan = code_run_folder.phase_binding(repo_root).get("plan")
    environment = gate_env.repo_check_env(repo_root, plan, overrides=gate.get("env", {}))
    return GateContext(repo_root, environment, plan, budget_seconds, time.monotonic())


def _run_failed_tests_first(gate, budget_seconds, earlier_failed_tests, restored):
    # Runs each command against only the tests it failed before. Nothing here is recorded for the targeted check.
    still_failing = StillFailing([], {})
    if not earlier_failed_tests:
        return still_failing

    context = _gate_context(gate, budget_seconds)
    for command, selectors in earlier_failed_tests.items():
        filled_command = fill_files(command, context.repo_root)
        if filled_command is None:
            continue
        narrowed = command_targets.replace_targets(filled_command, context.repo_root, selectors)
        command_timeout = _timeout_within_budget(context.budget_seconds, context.started)
        if narrowed is None or command_timeout is None:
            continue

        before = worktree_snapshot.take(context.repo_root)
        code, output, _used_timeout = _run_retrying_collision(
            narrowed, context.repo_root, context.environment, command_timeout, context.budget_seconds, context.started
        )
        restored.extend(worktree_snapshot.restore_deleted(before))

        verdict = check_output.check_verdict(command, code, output)
        failure = _failure_of(command, code, output, verdict)
        if failure is None:
            continue
        real_failures = classify_failures([failure], context.repo_root).real_failures
        failing_now = set(failed_test_rerun.failed_tests(narrowed, output, context.repo_root))
        repeated = [selector for selector in selectors if selector in failing_now]
        if real_failures and repeated:
            still_failing.failures.extend(real_failures)
            still_failing.failed_tests[command] = repeated
    return still_failing


def _named_failed_tests(failures, repo_root):
    # {command: selectors} of the failures whose failed tests can be named.
    named = {}
    for command, _outcome, output in failures:
        filled_command = fill_files(command, repo_root)
        if filled_command is None:
            continue
        selectors = failed_test_rerun.failed_tests(filled_command, output, repo_root)
        if selectors:
            named[command] = selectors
    return named


def run_commands(gate, budget_seconds, restored):
    # A command that hit the timeout gave no test result, so timed_out holds (command, output so
    # far, the timeout it got), never failures. With a budget, each command gets at most the budget left, and a
    # command that cannot start with MIN_COMMAND_SECONDS left is in not_started: no command runs past the budget.
    # `restored` gets the tracked files a command deleted and the gate put back.
    run = CommandRun([], [], [], [])
    context = _gate_context(gate, budget_seconds)
    for command in gate["commands"]:
        filled_command = fill_files(command, gate["repoRoot"])
        if filled_command is None:
            run.skipped.append(command)
            continue

        command_timeout = _timeout_within_budget(budget_seconds, context.started)
        if command_timeout is None:
            run.not_started.append(command)
            continue

        code, output, used_timeout = _run_and_record(context, filled_command, command_timeout, restored)
        verdict = check_output.check_verdict(command, code, output)
        if verdict == check_output.NOT_RUN:
            run.timed_out.append((command, output, used_timeout))
            continue

        failure = _failure_of(command, code, output, verdict)
        if failure is not None:
            run.failures.append(failure)
    return run


def _apply_outcome(coder, outcome):
    # Sets the coder's result, and counts a denial, from the gate run's outcome.
    if outcome != RESULT_FAILED:
        coder["result"] = outcome
        return

    if coder["denies"] >= MAX_DENIES:
        coder["result"] = "cap"
        return

    coder["result"] = "deny"
    coder["denies"] += 1


def _narrowed_result(gate, still_failing):
    not_run = [command for command in gate["commands"] if command not in still_failing.failed_tests]
    sorted_failures = SortedFailures(still_failing.failures, [], [])
    commands = command_outcomes(sorted_failures, [], [], [], not_run=not_run)
    counts = GateCounts(len(still_failing.failures), 0, 0, 0)
    return GateResult(commands, RESULT_FAILED, counts, still_failing.failures, still_failing.failed_tests)


def _full_result(gate, budget_seconds, restored, phase_steps):
    clock = time.monotonic()
    format_failures = phase_steps.format_fallback_failures(gate) if phase_steps else []
    budget_seconds -= time.monotonic() - clock

    failures, skipped, timed_out, not_started = run_commands(gate, budget_seconds, restored)

    sorted_failures = classify_failures([*format_failures, *failures], gate["repoRoot"])
    if phase_steps:
        sorted_failures = phase_steps.with_broken_format_step_as_setup_fault(gate, sorted_failures)
    real_failures, setup_faults, command_errors = sorted_failures
    commands = command_outcomes(sorted_failures, timed_out, skipped, not_started)
    outcome = gate_outcome(real_failures, command_errors, setup_faults, timed_out, not_started)
    counts = GateCounts(len(real_failures), len(timed_out), len(setup_faults), len(not_started))
    failed_tests = _named_failed_tests(real_failures, gate["repoRoot"])
    return GateResult(commands, outcome, counts, real_failures, failed_tests)


def run_stored_gate(gate, budget_seconds, earlier, phase_steps):
    # Runs the earlier failed tests, then unless they still fail the gate's commands. The run's record carries over only
    # the run and deny counts of `earlier`; a record stored in an older format loses its old command lists.
    # `phase_steps` is the coder_gate_phase module for a derived gate, else None.
    started = time.time()
    clock = time.monotonic()
    restored = []
    still_failing = _run_failed_tests_first(gate, budget_seconds, earlier.get("failed_tests", {}), restored)
    if still_failing.failures:
        result = _narrowed_result(gate, still_failing)
    else:
        seconds_left = budget_seconds - (time.monotonic() - clock)
        result = _full_result(gate, seconds_left, restored, phase_steps)
    seconds = round(time.time() - started)

    record = {
        "runs": earlier.get("runs", 0) + 1,
        "denies": earlier.get("denies", 0),
        "result": "none",
        "commands": result.commands,
    }
    if restored:
        record["restored"] = sorted(set(restored))
    if still_failing.failures:
        record["narrowed"] = True
    _apply_outcome(record, result.outcome)
    if record["result"] == "deny" and result.failed_tests:
        record["failed_tests"] = result.failed_tests
    return GateRunReport(record, seconds, result.counts, result.failures)
