"""Outcome classification, failure sorting, and hand-back/block formatting for coder_gate.py."""

import pathlib
import sys
from collections import namedtuple

import check_output
import script_utils
from check_output import (
    is_django_settings_fault,
    is_setup_fault,
    missing_path,
    tail_with_failing_tests,
)
from coder_gate_commands import command_directory
from script_utils import changed_files

TAIL_CHARS = 6000
TIMEOUT_TAIL_CHARS = 600

# What a command did at the gate. A coder's stored "commands" map holds {command: {"outcome": ..., "detail": ...}} for
# each command that did not pass: the detail is the output tail of a timeout or setup-fault, the missing-path line of a
# command error, else "".
FAILED = "failed"
TIMED_OUT = "timed-out"
SETUP_FAULT = "setup-fault"
COMMAND_ERROR = "command-error"
SKIPPED = "skipped"
# The gate's time budget ran out before the command could start: it gave no test result, as a timeout gives none.
NOT_STARTED = "not-started"
NOT_STARTED_DETAIL = "the gate's time budget was used up before this command could start"
# Only the earlier failed tests ran, and they still fail: this command was left out of the run.
NOT_RUN = "not-run"
NOT_RUN_DETAIL = "only the tests that failed before ran, and they still fail"
NARROWED_BLOCK_OPENING = (
    "The hand-back gate ran only the tests that failed before, and they still fail. The other checks were not run."
)
# The outcome of a whole gate run, in the result vocabulary the coder stores.
RESULT_FAILED = "failed"
RESULT_COMMAND_ERROR = "command-error"
RESULT_SETUP_FAULT = "setup-fault"
RESULT_TIMEOUT = "timeout"
RESULT_PASS = "pass"
# The command outcomes that clear prints after a coder's result, each with its label, in print order.
CLEAR_COMMAND_OUTCOMES = (
    (FAILED, "failed"),
    (TIMED_OUT, "timed out (no test result)"),
    (SETUP_FAULT, "setup fault (no test result)"),
    (COMMAND_ERROR, "command error (missing path)"),
    (NOT_STARTED, "not started (time budget used up)"),
    (NOT_RUN, "not run (earlier failed tests still fail)"),
    (SKIPPED, "skipped"),
)
# The stamp section of each kind of command that gave no test result: (outcome, heading, closing advice, line format
# of one command). The heading fills {budget_seconds}; a line fills {command}, {detail} and, for a timeout,
# {timeout_seconds}, the timeout that command got, and, for a setup-fault, {tool_note}, the missing program, the
# test-database collision and its fix, or "".
NO_RESULT_STAMP_SECTIONS = (
    (
        TIMED_OUT,
        "\nHAND-BACK GATE TIMEOUT: these commands timed out with no test result:",
        "\nThe gate got no result from these commands; they are not among the failures. "
        "The command is too broad for the "
        "gate, or a test hangs. Read the output tail for a failure printed before the hang.",
        "\n  `{command}`, timed out after {timeout_seconds} s, output tail:\n{detail}",
    ),
    (
        SETUP_FAULT,
        "\nHAND-BACK GATE SETUP FAULT: these commands could not run the checks in this environment:",
        "\nThe gate got no test result from these commands; they are not among the failures. The command misses the "
        "repo's test runner or virtualenv, or a dependency is not installed, or no package manifest is where it ran, "
        "or "
        "it ran no test, or the package-manager or engine version does not match. Run the repo's own test command for "
        "these files.",
        "\n  `{command}`{tool_note}, output tail:\n{detail}",
    ),
    (
        COMMAND_ERROR,
        "\nHAND-BACK GATE COMMAND ERROR: these commands name a path that does not exist where they ran:",
        "\nThe gate got no test result from these commands; they are not among the failures and spent no denial. "
        "The gate command is wrong, not the code. Run the repo's own test command for these files.",
        "\n  `{command}`: {detail}",
    ),
    (
        NOT_STARTED,
        "\nHAND-BACK GATE TIME BUDGET: the gate ran out of its {budget_seconds} s budget, so these commands were not "
        "started:",
        "\nThe gate got no test result from these commands; they are not among the failures. The commands before them "
        "were too slow. Run the repo's own test command for these files.",
        "\n  `{command}`",
    ),
    (
        NOT_RUN,
        "\nHAND-BACK GATE NOT RUN: only the tests that failed before were run, and they still fail, so these commands "
        "were not run:",
        "\nThe gate got no test result from these commands; they are not among the failures.",
        "\n  `{command}`",
    ),
)
RESTORED_NOTE = (
    "\nHAND-BACK GATE TREE: the gate's test run deleted these tracked files, and the gate put them back "
    "from the index: {paths}"
)

SortedFailures = namedtuple("SortedFailures", ["real_failures", "setup_faults", "command_errors"])
SetupFault = namedtuple("SetupFault", ["command", "code", "output"])
GateFailure = namedtuple("GateFailure", ["command", "outcome", "output"])


def joined_commands(coder, outcome):
    # The coder's commands with this outcome as one comma-separated text, "none" when it has none. A coder stored
    # before the commands map existed has no commands.
    details = script_utils.details_with_outcome(coder.get("commands", {}), outcome)
    return ", ".join(details) or "none"


def command_lists_text(coder):
    # Each outcome's label with the coder's commands of that outcome, in CLEAR_COMMAND_OUTCOMES order.
    return ", ".join(f"{label}: {joined_commands(coder, outcome)}" for outcome, label in CLEAR_COMMAND_OUTCOMES)


def restored_note(coder):
    restored = coder.get("restored", [])
    if not restored:
        return ""
    return RESTORED_NOTE.format(paths=", ".join(restored))


def scope_note(coder):
    return "".join(f"\nHAND-BACK GATE SCOPE: {line}" for line in coder.get("notes", []))


def missing_path_line(command, output, repo_root):
    # The output line that names a path missing from the work tree where the command ran, else None.
    missing = missing_path(output.splitlines())
    if missing is None:
        return None

    line, path = missing
    directory = pathlib.Path(command_directory(command, repo_root))
    if (directory / path).exists():
        return None
    return line


def setup_fault_note(fault):
    # " (<tool> not found on PATH)" when the setup-fault is an exit 127 that names a missing program, else "".
    # A test-database collision and a run whose every test was deselected name the fault and the fix instead.
    if check_output.is_test_db_collision(fault.output):
        return f" ({check_output.TEST_DB_COLLISION_FAULT})"

    if check_output.deselected_every_test(fault.code, fault.output):
        return f" ({check_output.ALL_TESTS_DESELECTED_FAULT})"

    text = check_output.missing_tool_text(fault.code, fault.output)
    if text is None:
        return ""
    return f" ({text})"


def classify_failures(failures, repo_root):
    # A command error names a path that does not exist: the command is wrong, not the code.
    real_failures = []
    setup_faults = []
    command_errors = []
    try:
        changed_file_list = changed_files(repo_root) if failures else []
    except script_utils.GitCallError as error:
        # On purpose, nothing is sorted out of the failures here without git's changed-file list. A derived gate's
        # broken pre-commit rule still applies afterwards.
        print(
            f"coder-gate: {error}; no failed check is sorted here as a command error or setup fault "
            "(a broken pre-commit format step can still count as a setup fault)",
            file=sys.stderr,
        )
        return SortedFailures(list(failures), [], [])
    for command, outcome, output in failures:
        code = int(outcome.removeprefix("exit "))
        error_line = missing_path_line(command, output, repo_root)
        if error_line:
            command_errors.append((command, error_line))
        elif (
            check_output.is_test_db_collision(output)
            or is_setup_fault(code, output, repo_root)
            or is_django_settings_fault(command, output, changed_file_list)
        ):
            setup_faults.append(SetupFault(command, code, output))
        else:
            real_failures.append((command, outcome, output))
    return SortedFailures(real_failures, setup_faults, command_errors)


def gate_outcome(real_failures, command_errors, setup_faults, timed_out, not_started=()):
    # The one outcome of a gate run, worst first. A command error ranks above a setup-fault: the command names a path
    # that does not exist, so the command is wrong whatever the environment is, and the fix is to correct the command.
    # A command that fails and also shows a setup-fault was already sorted as a command error by classify_failures.
    if real_failures:
        return RESULT_FAILED
    if command_errors:
        return RESULT_COMMAND_ERROR
    if setup_faults:
        return RESULT_SETUP_FAULT
    if timed_out or not_started:
        return RESULT_TIMEOUT
    return RESULT_PASS


def command_outcomes(sorted_failures, timed_out, skipped, not_started, not_run=()):
    # The coder's {command: {"outcome": ..., "detail": ...}} map for every command that did not pass.
    outcomes = {}
    for command, _outcome, _output in sorted_failures.real_failures:
        outcomes[command] = {"outcome": FAILED, "detail": ""}
    for command, output, command_timeout in timed_out:
        outcomes[command] = {
            "outcome": TIMED_OUT,
            "detail": output[-TIMEOUT_TAIL_CHARS:],
            "timeout_seconds": round(command_timeout),
        }
    for fault in sorted_failures.setup_faults:
        outcomes[fault.command] = {
            "outcome": SETUP_FAULT,
            "detail": fault.output[-TIMEOUT_TAIL_CHARS:],
            "tool_note": setup_fault_note(fault),
        }
    for command, missing_line in sorted_failures.command_errors:
        outcomes[command] = {"outcome": COMMAND_ERROR, "detail": missing_line}
    for command in not_started:
        outcomes[command] = {"outcome": NOT_STARTED, "detail": NOT_STARTED_DETAIL}
    for command in not_run:
        outcomes[command] = {"outcome": NOT_RUN, "detail": NOT_RUN_DETAIL}
    for command in skipped:
        outcomes[command] = {"outcome": SKIPPED, "detail": ""}
    return outcomes


def failure_text(failures):
    chunks = []
    for command, outcome, output in failures:
        tail = tail_with_failing_tests(output, output[-TAIL_CHARS:])
        chunks.append(f"=== `{command}` failed ({outcome}), output tail ===\n{tail}")
    return "\n\n".join(chunks)


def block_message(failures, narrowed=False, derived=False):
    # `derived` is a gate set with --phase, which picks its checks again at each run.
    opening = "The hand-back gate ran the phase's checks and they failed."
    if narrowed:
        opening = NARROWED_BLOCK_OPENING
    failed = failure_text(failures)
    next_run = "lint and the changed test files" if derived else "the stored commands again"
    advice = (
        "Fix these, running the tests you need while you work, then call SubagentHandback again: the gate runs "
        f"{next_run}."
    )
    return f"{opening}\n\n{failed}\n\n{advice}"


def stamped_handback(tool_input, coder, budget_seconds):
    # The coder writes its report before the gate runs, so the report can still say that a re-run is pending.
    stamp = (
        f"{script_utils.HAND_BACK_GATE_MARKER} {coder['result']} after {coder['runs']} run(s), "
        f"failed: {joined_commands(coder, FAILED)}, "
        f"skipped (no changed files): {joined_commands(coder, SKIPPED)}. "
        "The gate ran after this report was written. The report is final."
    )
    stored_commands = coder.get("commands", {})
    for outcome, heading, advice, line_format in NO_RESULT_STAMP_SECTIONS:
        no_result = script_utils.details_with_outcome(stored_commands, outcome)
        if not no_result:
            continue

        lines = ""
        for command, detail in no_result.items():
            command_timeout = stored_commands[command].get("timeout_seconds")
            tool_note = stored_commands[command].get("tool_note", "")
            lines += line_format.format(
                command=command, detail=detail, timeout_seconds=command_timeout, tool_note=tool_note
            )
        stamp += heading.format(budget_seconds=budget_seconds) + lines + advice
    stamp += restored_note(coder) + scope_note(coder)
    stamped_input = dict(tool_input)
    stamped_input["message"] = str(tool_input.get("message", "")) + stamp
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "allow",
            "updatedInput": stamped_input,
        }
    }
