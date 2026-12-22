"""Hand-back gate for coder subagents. Run set and clear from inside the repo.

  coder_gate.py set [--env NAME=value]... <command>...
                                  store the check commands the gate runs, each one shell command from the repo root,
                                  and the variables each one runs with. The gate covers any coder.
  coder_gate.py set [--env NAME=value]... --phase
                                  store no command: each hand-back derives them (gate_commands.changed_gate_commands)
                                  from the diff against the base in the run folder's phase.json, after the targeted
                                  check's pre-commit step (or its fallback) on the changed files.
  coder_gate.py summary           print each coder's last gate result
  coder_gate.py clear             print each coder's last gate result, then delete the gate
  coder_gate.py finish            run from the repo root right after the coder returns. No gate: prints "none set".
                                  A coder handed back through the hook: acts as `clear`. No coder did (it ended its
                                  turn without calling SubagentHandback, so the hook never ran): runs the stored
                                  commands now, stores the run under "finish", and on a pass, timeout, setup-fault or
                                  command error prints the summary and deletes the gate. On a real failure it keeps
                                  the gate, prints the failing tests and output tails, and exits 1 with a last line
                                  that tells the caller to send that output to the coder and run `finish` again.
                                  After MAX_DENIES failing runs of the same gate it prints the failures, deletes the
                                  gate, exits 0, and says the failure is no pass until a later check covers it.
  coder_gate.py hook              PreToolUse hook on SubagentHandback. With CLAUDE_CODE_SESSION_ID set, `set` also
                                  writes a pointer to its gate file; when the event's session_id has a pointer, the
                                  hook reads that gate and runs it in the repo root it was set in (the file is gone:
                                  allow, run nothing); with no pointer it reads the gate of the event's cwd. `clear`
                                  removes the pointer. One pointer per session, the last `set` wins: a stale pointer (a
                                  run that died before `clear`, or a second concurrent run in the same session) gates
                                  every later coder hand-back of that session with that gate until `clear` or
                                  MAX_GATE_AGE_SECONDS.
                                  A code-fork (agent type code-fork) is not a coder: the hook blocks its hand-back
                                  while its transcript shows a coder dispatch with neither a finished review nor an
                                  incomplete stop after it (fork_review.py), or a close pass its coders ticked with no
                                  /close-branch call in the run or with a counted criteria box open
                                  (fork_close_pass.py), and reads no gate file.
  coder_gate.py bash-hook         PreToolUse hook on Bash: blocks detected Bash writes into the work tree by a
                                  coder or code-fork. Only a coder is subject to the whole-package check.

A command may hold {files}, or {files:.ts,.tsx} to keep only those suffixes, and {tests} or {tests:.ts,.tsx} to keep
only test-named files; {jest-tests} also keeps the script files under __tests__/, which jest runs. At every hand-back
the gate fills it with the files the coder changed: tracked changes against HEAD plus untracked files, relative to the
directory of a leading `cd <dir> &&` or of a package manager's folder flag (`pnpm -C`, `npm --prefix`,
`yarn --cwd`), else the repo root. A command whose list is empty is skipped, never passed or
failed.

set and a coder's bash-hook block whole test suites, whole-package lint or builds, including through a make target
or a docker exec or run call (make is read from the Makefile text; a NAME=value argument, a
missing Makefile or a missing target lets the call through, and make -n, -q, -t or -h runs no recipe line except one
marked `+` or one that names `$(MAKE)`, which is not judged). `set` stores the declared quality check as written.
The gate runs at every hand-back and a coder runs its checks after every edit, and the review loop runs the full check
command once, at its end.

The hook runs the stored commands when a coder calls SubagentHandback. If any command fails, it blocks the call
and returns the output tail of each failed command to the coder, at most 3 times per coder. A command that hits the
timeout (1200 s) gave no test result: it is stored as timed_out, apart from failed, and never blocks the call. A run
with no failures and a timed-out command has the result "timeout". On a pass, a timeout or the cap, it appends the
gate result to the hand-back message, so the caller reads the report as final. The whole run has a time budget
(GATE_BUDGET_SECONDS) under the hook's own timeout: a command gets at most the budget left, and one that cannot start
in what is left is stored as not-started, apart from failed, and never blocks the call (a run with no failure, command
error or setup-fault then has the result "timeout"). A failure that shows the environment cannot run the check
(check_output.is_setup_fault and is_django_settings_fault; a test-database collision gets one retry 30 s later) is a
setup-fault: it never blocks the call or counts toward the cap, a run with only setup-faults has the result
"setup-fault", and the stamp names each one with its output tail. Two exit-0 runs still block: one whose runner summary
counts failures, and a filtered run that matched no test. A denial lists the failing tests above the output tail. With
no gate, a gate older than 6 hours, or another agent type, the hand-back goes through untouched. The commands run in
the environment gate_env.repo_check_env gives (the personal gate-env file and the variables of the plan bound to the
phase, the stored --env over them) and in the shared memory-capped slice. A tracked file that was clean before a command
and is gone after it is put back from the index, and the stamp, the denial or the finish output names it. Each finished
command that left the tree as it found it is recorded (lib/command_runs.py) for the targeted check to reuse; the gate
never reads that record. A failure whose output names a path
that does not exist where the command ran (pytest's `file or directory not found`, python's `can't open file`, a shell
or `cd` error) is a command error: the command is wrong, not the code. It never blocks the call or counts toward the
cap, a run whose only failures are command errors has the result "command-error", and the stamp names each one with its
missing-path line.

A denial stores the failed tests of each failure that lib/failed_test_rerun.py can name, and that coder's next run first
runs only them, inside the same budget. A sent test that fails again by name denies (it counts toward the cap) and
every other command is stored as not-run. Any other outcome goes on to all stored commands. The narrowed run is never
recorded."""

import json
import os
import pathlib
import re
import sys
import time

# collections.namedtuple, not typing.NamedTuple: this hook runs on every Bash call, and typing adds to its start-up.
from collections import namedtuple

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / folder) for folder in ("lib", "telemetry")]
import import_guard

# Fail-closed on a broken import (exit 2, the call does not run). After the imports the hook verbs run inside
# hook_input.run_gate, which blocks on a judging crash; the `set`, `summary` and `clear` CLI verbs keep their traceback.
guarded_tool = "SubagentHandback" if sys.argv[1:2] == ["hook"] else "Bash"
release_import_guard = import_guard.guard("coder-gate", __name__, tool=guarded_tool)
import check_output
import code_run_names
import coder_gate_outcomes
import collision_retry
import file_lock
import fork_close_pass
import fork_review
import gate_env
import hook_input
import memory_cap_scope
import script_utils
import worktree_snapshot
from agent_names import FORK_AGENT_TYPE
from ansi_text import strip_ansi
from check_runners import names_django_test_run
from check_scan import scanned_command
from coder_gate_commands import command_directory as command_directory
from coder_gate_commands import (
    fill_files,
    refusal_kind,
    retry_stale_vitest,
    vitest_run_without_module_cache,
    whole_package_reason,
    whole_recipe_lines,
)
from coder_gate_outcomes import (
    NARROWED_DENIAL_OPENING,
    RESULT_FAILED,
    SetupFault,
    SortedFailures,
    command_lists_text,
    command_outcomes,
    denial,
    failure_text,
    gate_outcome,
    restored_note,
    scope_note,
)
from coder_gate_outcomes import (
    setup_fault_note as setup_fault_note,
)
from repo_file_writes import repo_file_writes
from script_utils import changed_files

USAGE = (
    "usage: coder_gate.py set [--env NAME=value]... (--phase | <command>...) | summary | clear | finish | hook | "
    "bash-hook"
)
# `set --phase`, and the gate key that says the commands are derived at each run.
PHASE_FLAG = "--phase"
DERIVED_KEY = "derivedFromPhase"
# The key of a derived run that lists the files of the fallback format check.
FALLBACK_PATHS_KEY = "formatFallbackPaths"
# The key of a derived run that names the pre-commit command, unset when the phase changed its config.
FORMAT_COMMAND_KEY = "formatCommand"
# What pre-commit prints when it breaks itself, as apart from a hook that fails.
PRE_COMMIT_BROKE = re.compile(r"^(?:An unexpected error|An error) has occurred:", re.MULTILINE)
MAX_DENIES = 3
MAX_GATE_AGE_SECONDS = gate_env.MAX_GATE_AGE_SECONDS
COMMAND_TIMEOUT_SECONDS = 1200
# The timeout of the SubagentHandback hook that runs the gate (settings.json). Claude Code kills the hook at it and the
# hand-back then passes with no verdict.
HOOK_TIMEOUT_SECONDS = 3600
# The whole gate run's budget, counted from the hook's entry: the hook timeout less 10 minutes for the git calls, the
# output sort and the state write, so the hook finishes on its own. The age check runs before the lock and the
# lock wait comes off the budget.
GATE_BUDGET_SECONDS = HOOK_TIMEOUT_SECONDS - 600
MIN_COMMAND_SECONDS = collision_retry.MIN_COMMAND_SECONDS
GATE_LOG = pathlib.Path.home() / ".claude/coder-gate.jsonl"
# The gate's state file, kept in the repo's git dir.
CODER_GATE_FILE = "coder-gate.json"
# The folder under the home's .claude that holds one pointer file per session: the gate file its `set` wrote.
SESSION_POINTER_DIR = ".claude/coder-gate-sessions"
SHELL_WRITE_REASON = (
    "This command writes {paths} through the shell, which skips the Write and Edit gates. Write "
    "or change a repo file with Write or Edit, and move a repo file with plain mv; put a scratch "
    "file in your scratchpad."
)


def gate_path(cwd):
    return script_utils.git_path(cwd, CODER_GATE_FILE)


def session_pointer_dir():
    # Read at call time: the tests patch HOME.
    return pathlib.Path.home() / SESSION_POINTER_DIR


def session_pointer_path(session_id):
    return script_utils.session_state_path(session_pointer_dir(), session_id)


def write_session_pointer(session_id, gate_file):
    # Names the gate file a `set` wrote, so the hand-back hook finds it from any cwd. No session id, no
    # pointer: the hook then uses the cwd's gate.
    pointer = {"gateFile": str(pathlib.Path(gate_file).resolve())}
    script_utils.write_session_state(session_pointer_dir(), session_id, pointer)


def read_session_pointer(session_id):
    # Return the path even after clear: a missing target must not fall back to a different checkout's gate.
    # Fail-open: a pointer that cannot be read is reported on stderr and the cwd's gate is used, as with no pointer.
    pointer = script_utils.read_session_state(
        session_pointer_dir(), session_id, "coder-gate: unreadable session pointer"
    )
    if pointer is None:
        return None
    if not isinstance(pointer.get("gateFile"), str):
        print(f"coder-gate: session pointer {session_pointer_path(session_id)} has no gateFile", file=sys.stderr)
        return None
    return pathlib.Path(pointer["gateFile"])


def read_gate(gate_file):
    # Only a missing gate is a pass, including when clear raced the reader. Corrupt state must still block.
    if gate_file is None:
        return None
    try:
        gate = json.loads(gate_file.read_text())
    except FileNotFoundError:
        return None
    if not isinstance(gate, dict):
        raise ValueError(f"{gate_file}: expected a gate object")
    return gate


def _gate_target():
    # (the gate file, the repo root) that `set` writes for.
    gate_file = gate_path(".")
    if gate_file is None:
        sys.exit("coder-gate: not inside a git repo")

    repo_root = script_utils.git_output(".", "rev-parse", "--show-toplevel")
    if repo_root is None:
        sys.exit("coder-gate: set must run inside a git work tree")
    return gate_file, repo_root


def _store_gate(gate_file, repo_root, fields, gate_assignments):
    try:
        environment = script_utils.environment_from_assignments(gate_assignments)
    except ValueError as error:
        sys.exit(f"coder-gate: --env {error}")
    gate = {"repoRoot": repo_root, **fields, "env": environment, "setAt": time.time(), "coders": {}}
    script_utils.write_text_atomically(gate_file, json.dumps(gate, indent=1))
    write_session_pointer(os.environ.get("CLAUDE_CODE_SESSION_ID"), gate_file)


def set_phase_gate(gate_assignments=()):
    gate_file, repo_root = _gate_target()
    binding = _phase_binding(repo_root)
    if not all(binding.get(key) for key in ("plan", "phase", "base")):
        sys.exit("coder-gate: set --phase needs a bound phase; run `phase_start.py --phase <plan> <N>` first")
    _store_gate(gate_file, repo_root, {DERIVED_KEY: True, "commands": []}, gate_assignments)
    print("coder gate set: commands are derived from the phase's changes at each hand-back")


def set_gate(commands, gate_assignments=()):
    gate_file, repo_root = _gate_target()
    if not commands:
        sys.exit("coder-gate: set needs at least one command")

    # The gate runs each command from the repo root, so the commands are judged from there.
    import local_check  # not at the top: the Bash hook loads this module on every call

    declared = local_check.declared_quality_check(repo_root)
    declared_text = declared.command.strip() if declared else None
    refused_lines = []
    unreadable_lines = []
    for command in commands:
        scan = scanned_command(command, repo_root)
        kind = refusal_kind(command, scan)
        if kind == "unreadable":
            unreadable_lines.append(f"  {command}")
        elif kind == "whole" and command.strip() != declared_text:
            refused_lines.append(f"  {command}")
            refused_lines.extend(f"    {recipe_line}" for recipe_line in whole_recipe_lines(scan))
    if unreadable_lines:
        sys.exit(
            "coder-gate: refused. These command texts cannot be read as bash; rewrite them in plain bash "
            "syntax:\n" + "\n".join(unreadable_lines)
        )
    if refused_lines:
        declared_line = f"\nThe declared quality check is accepted as written: {declared.command}" if declared else ""
        sys.exit(
            "coder-gate: refused. These commands run a whole test suite, lint a whole package or run a build:\n"
            + "\n".join(refused_lines)
            + "\nName the test files, test names or lint paths that the phase "
            "changes, or use {files} or {tests}. The full check runs at /close-branch." + declared_line
        )

    _store_gate(gate_file, repo_root, {"commands": commands}, gate_assignments)
    print(f"coder gate set: {len(commands)} command(s)")


def report_gate(verb):
    # Finish acts as clear unless no coder handed back through the hook.
    gate_file = gate_path(".")
    gate = read_gate(gate_file)
    if gate is None:
        print("coder gate: none set")
        return
    if verb == "finish" and not gate["coders"]:
        return finish_gate(gate_file, gate)

    for coder in gate["coders"].values():
        print(f"coder gate: {coder['result']} after {coder['runs']} run(s), {command_lists_text(coder)}")
        print(scope_note(coder), end="")
    if not gate["coders"]:
        print("coder gate: never ran, no coder handed back through it")
    if verb != "summary":
        delete_gate(gate_file)


def delete_gate(gate_file):
    gate_file.unlink()
    gate_file.with_suffix(".lock").unlink(missing_ok=True)
    session_id = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if read_session_pointer(session_id) == gate_file.resolve():
        session_pointer_path(session_id).unlink(missing_ok=True)


FINISH_KEY = "finish"


def finish_gate(gate_file, checked_gate):
    # Exit 1 only when the coder never handed back through the hook and the stored commands fail now.
    report = _run_gate_under_lock(gate_file, checked_gate, agent_id=None)
    if report is None:
        print("coder gate: none set")
        return

    finish = report.coder
    print(
        f"coder gate: no coder handed back through the hook; ran the stored commands: {finish['result']} after "
        f"{finish['runs']} run(s), {command_lists_text(finish)}{restored_note(finish)}{scope_note(finish)}"
    )
    if finish.get("narrowed"):
        print(NARROWED_DENIAL_OPENING)

    if finish["result"] == "deny":
        print(failure_text(report.failures))
        print(
            "The coder ended without handing back through the gate, and these checks fail. SendMessage this output "
            "to the coder's agent id, wait for it to return, then run `coder_gate.py finish` again."
        )
        sys.exit(1)

    if finish["result"] == "cap":
        print(failure_text(report.failures))
        print(
            f"coder gate: still failing after {MAX_DENIES} sends to the coder. This is no pass: carry each failing "
            "command above and its result as a failing check until a later check covers it."
        )
    delete_gate(gate_file)


CommandRun = namedtuple("CommandRun", ["failures", "skipped", "timed_out", "not_started"])


def _timeout_within_budget(budget_seconds, started):
    # The timeout for the next command, or None when too little budget is left for it to start.
    if budget_seconds is None:
        return COMMAND_TIMEOUT_SECONDS

    seconds_left = budget_seconds - (time.monotonic() - started)
    if seconds_left < MIN_COMMAND_SECONDS:
        return None
    return min(COMMAND_TIMEOUT_SECONDS, seconds_left)


GateFailure = namedtuple("GateFailure", ["command", "outcome", "output"])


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
    # too, the collided output stands and sort_failures reads it as a setup-fault.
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


GateContext = namedtuple("GateContext", ["repo_root", "environment", "plan", "budget_seconds", "started"])


def _phase_binding(repo_root):
    # The run folder's phase.json (plan, phase, base), empty when there is none.
    import code_run_folder  # not at the top: the Bash hook loads this module on every call

    folder = code_run_folder.phase_dir_or_none(repo_root)
    if folder is None:
        return {}
    return script_utils.read_json_object(folder / code_run_names.PHASE_BINDING_FILE, report_torn=True) or {}


def _bound_plan(repo_root):
    # The plan bound to this phase, so the gate builds the environment and the tree the targeted check builds.
    return _phase_binding(repo_root).get("plan")


class PhaseBindingError(Exception):
    """phase.json names no phase the commands can be derived from, so the gate denies."""


def _derived_gate(gate):
    # (the gate with this run's commands, the lines that say what they leave out).
    import gate_commands  # not at the top: the Bash hook loads this module on every call

    repo_root = gate["repoRoot"]
    binding = _phase_binding(repo_root)
    plan, phase, base = (binding.get(key) for key in ("plan", "phase", "base"))
    commit = None
    if base:
        commit = script_utils.git_output(repo_root, "rev-parse", "--verify", "--end-of-options", f"{base}^{{commit}}")
    if not (plan and phase and commit):
        raise PhaseBindingError(
            f"The hand-back gate cannot derive its checks: phase.json in the run folder must name a plan, a phase and "
            f"a base commit, and holds plan={plan!r}, phase={phase!r}, base={base!r}. Run `phase_start.py --phase "
            f"<plan> <N>`, then hand back again."
        )
    environment = gate_env.repo_check_env(repo_root, plan, overrides=gate.get("env", {}))
    derived = gate_commands.changed_gate_commands(pathlib.Path(repo_root), base, plan, phase, environment)
    run_gate = _with_format_step(gate, derived.commands, base, environment)
    return run_gate, derived.notes(derived.commands)


def _with_format_step(gate, commands, base, environment):
    # The phase check's pre-commit step, so a format fault reaches the coder that is still running. It goes first:
    # the tests then run on the files as the hooks leave them.
    sys.path.append(str(pathlib.Path(__file__).resolve().parent.parent / "review"))
    import full_check_targeted  # not at the top: the Bash hook loads this module on every call

    step = full_check_targeted.pre_commit_plan(pathlib.Path(gate["repoRoot"]), base, environment)
    if step is None:
        return {**gate, "commands": commands}
    if step.command is None:
        return {**gate, "commands": commands, FALLBACK_PATHS_KEY: step.hook_paths}

    run_gate = {**gate, "commands": [step.command, *commands]}
    changed = script_utils.changed_files(pathlib.Path(gate["repoRoot"]), base, with_deleted=True)
    # A change to the config can be what breaks pre-commit, and that one the coder can fix.
    if full_check_targeted.pre_commit_format.PRE_COMMIT_CONFIG not in changed:
        run_gate[FORMAT_COMMAND_KEY] = step.command
    return run_gate


def _with_broken_format_step_as_setup_fault(gate, sorted_failures):
    # pre-commit breaking on its own (a hook install with no network) is nothing the coder can fix.
    format_command = gate.get(FORMAT_COMMAND_KEY)
    real_failures = []
    setup_faults = list(sorted_failures.setup_faults)
    for command, outcome, output in sorted_failures.real_failures:
        if command == format_command and PRE_COMMIT_BROKE.search(output):
            setup_faults.append(SetupFault(command, int(outcome.removeprefix("exit ")), output))
        else:
            real_failures.append(GateFailure(command, outcome, output))
    return SortedFailures(real_failures, setup_faults, sorted_failures.command_errors)


def _format_fallback_failures(gate):
    # The phase check's read-only lint and format check, for a repo whose pre-commit cannot run.
    paths = gate.get(FALLBACK_PATHS_KEY)
    if not paths:
        return []

    import format_files  # not at the top: the Bash hook loads this module on every call

    problems = format_files.pre_commit_fallback_problems(gate["repoRoot"], paths)
    return [GateFailure(command, "exit 1", output) for command, output in problems]


def _run_and_record(context, command, command_timeout, restored):
    # (exit code, output, the timeout the last run used). Deleted tracked files are put back after each command, so
    # the next one runs on the tree this one found.
    import command_runs  # not at the top: the Bash hook loads this module on every call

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
    plan = _bound_plan(repo_root)
    environment = gate_env.repo_check_env(repo_root, plan, overrides=gate.get("env", {}))
    return GateContext(repo_root, environment, plan, budget_seconds, time.monotonic())


# The earlier failed tests that fail again: their failures, and {command: selectors} of those tests.
StillFailing = namedtuple("StillFailing", ["failures", "failed_tests"])


def _run_failed_tests_first(gate, budget_seconds, earlier_failed_tests, restored):
    # Runs each command against only the tests it failed before. Nothing here is recorded for the targeted check.
    still_failing = StillFailing([], {})
    if not earlier_failed_tests:
        return still_failing

    import command_targets  # not at the top: the Bash hook loads this module on every call
    import failed_test_rerun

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
        real_failures = sort_failures([failure], context.repo_root).real_failures
        failing_now = set(failed_test_rerun.failed_tests(narrowed, output, context.repo_root))
        repeated = [selector for selector in selectors if selector in failing_now]
        if real_failures and repeated:
            still_failing.failures.extend(real_failures)
            still_failing.failed_tests[command] = repeated
    return still_failing


def _named_failed_tests(failures, repo_root):
    # {command: selectors} of the failures whose failed tests can be named.
    import failed_test_rerun  # not at the top: the Bash hook loads this module on every call

    named = {}
    for command, _outcome, output in failures:
        filled_command = fill_files(command, repo_root)
        if filled_command is None:
            continue
        selectors = failed_test_rerun.failed_tests(filled_command, output, repo_root)
        if selectors:
            named[command] = selectors
    return named


def run_commands(gate, budget_seconds=None, restored=None):
    # A command that hit the timeout gave no test result, so timed_out holds (command, output so
    # far, the timeout it got), never failures. With a budget, each command gets at most the budget left, and a
    # command that cannot start with MIN_COMMAND_SECONDS left is in not_started: no command runs past the budget.
    # `restored`, when given, gets the tracked files a command deleted and the gate put back.
    run = CommandRun([], [], [], [])
    restored = [] if restored is None else restored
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


def run_commands_restoring(gate, budget_seconds):
    # (run_commands' result, the tracked files the run deleted and the gate put back).
    restored = []
    run = run_commands(gate, budget_seconds, restored)
    return run, sorted(set(restored))


def sort_failures(failures, repo_root):
    changed_file_list = changed_files(repo_root) if failures else []
    return coder_gate_outcomes.classify_failures(failures, repo_root, changed_file_list)


def append_gate_log(row):
    if not script_utils.telemetry_switch_on():
        return

    script_utils.append_jsonl(GATE_LOG, row)


GateCounts = namedtuple("GateCounts", ["failed", "timed_out", "setup_faults", "not_started"])


def log_gate_run(gate, coder, seconds, counts):
    repo_name = pathlib.Path(gate["repoRoot"]).name
    row = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "repo": repo_name,
        "result": coder["result"],
        "run": coder["runs"],
        "seconds": seconds,
        "failed": counts.failed,
        "timed_out": counts.timed_out,
        "setup_faults": counts.setup_faults,
        "not_started": counts.not_started,
    }
    append_gate_log(row)


GateRunReport = namedtuple("GateRunReport", ["coder", "seconds", "counts", "failures"])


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


# What one gate run found, before it is counted against the coder. `failed_tests` is {command: selectors}.
GateResult = namedtuple("GateResult", ["commands", "outcome", "counts", "failures", "failed_tests"])


def _narrowed_result(gate, still_failing):
    not_run = [command for command in gate["commands"] if command not in still_failing.failed_tests]
    sorted_failures = SortedFailures(still_failing.failures, [], [])
    commands = command_outcomes(sorted_failures, [], [], not_run=not_run)
    counts = GateCounts(len(still_failing.failures), 0, 0, 0)
    return GateResult(commands, RESULT_FAILED, counts, still_failing.failures, still_failing.failed_tests)


def _full_result(gate, budget_seconds, restored):
    clock = time.monotonic()
    format_failures = _format_fallback_failures(gate)
    if budget_seconds is not None:
        budget_seconds -= time.monotonic() - clock

    (failures, skipped, timed_out, not_started), deleted = run_commands_restoring(gate, budget_seconds)
    restored.extend(deleted)

    sorted_failures = sort_failures([*format_failures, *failures], gate["repoRoot"])
    sorted_failures = _with_broken_format_step_as_setup_fault(gate, sorted_failures)
    real_failures, setup_faults, command_errors = sorted_failures
    commands = command_outcomes(sorted_failures, timed_out, skipped, not_started)
    outcome = gate_outcome(real_failures, command_errors, setup_faults, timed_out, not_started)
    counts = GateCounts(len(real_failures), len(timed_out), len(setup_faults), len(not_started))
    failed_tests = _named_failed_tests(real_failures, gate["repoRoot"])
    return GateResult(commands, outcome, counts, real_failures, failed_tests)


def _run_stored_gate(gate, budget_seconds, earlier):
    # Runs the earlier failed tests, then unless they still fail the gate's commands. The run's record carries over only
    # the run and deny counts of `earlier`; a record stored in an older format loses its old command lists.
    started = time.time()
    clock = time.monotonic()
    restored = []
    still_failing = _run_failed_tests_first(gate, budget_seconds, earlier.get("failed_tests", {}), restored)
    if still_failing.failures:
        result = _narrowed_result(gate, still_failing)
    else:
        seconds_left = budget_seconds
        if seconds_left is not None:
            seconds_left -= time.monotonic() - clock
        result = _full_result(gate, seconds_left, restored)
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


def _run_gate_under_lock(gate_file, checked_gate, agent_id, hook_started=None):
    # The report of the run, or None when the gate was cleared or set again during the lock wait. A coder's run is
    # stored under its agent id; agent_id None is the `finish` run, stored under FINISH_KEY. A hook run's budget
    # counts from hook_started, so the lock wait comes off it; a finish run gets the whole budget.
    lock_path = gate_file.with_suffix(".lock")
    with file_lock.hold_exclusive(lock_path, GATE_BUDGET_SECONDS):
        # Fail-open: a gate cleared, or set again (new setAt) during the lock wait, is not the gate
        # that was checked above, so the hand-back goes through.
        gate = read_gate(gate_file)
        if gate is None or gate["setAt"] != checked_gate["setAt"]:
            return None

        budget_seconds = GATE_BUDGET_SECONDS
        if hook_started is not None:
            budget_seconds -= time.monotonic() - hook_started
        records = gate if agent_id is None else gate["coders"]
        record_key = FINISH_KEY if agent_id is None else agent_id
        run_gate, notes = _derived_gate(gate) if gate.get(DERIVED_KEY) else (gate, [])
        report = _run_stored_gate(run_gate, budget_seconds, records.get(record_key, {}))
        if notes:
            report.coder["notes"] = notes
        records[record_key] = report.coder
        script_utils.write_text_atomically(gate_file, json.dumps(gate, indent=1))
    log_gate_run(gate, report.coder, report.seconds, report.counts)
    return report


def close_pass_reason_or_none(event):
    # Fail-open: a crash of the close-pass check passes with a line on stderr, unlike the review check beside it.
    try:
        return fork_close_pass.close_pass_reason(event)
    except Exception as error:
        print(f"coder-gate: fork_close_pass skipped: {type(error).__name__}: {error}", file=sys.stderr)
        return None


def run_hook():
    hook_started = time.monotonic()
    event = json.load(sys.stdin)
    # A code-fork is judged on its own transcript, its coders' transcripts and the plan, never on the coder gate file.
    # The review check fails closed: its crash exits 2 through run_gate. The close-pass check fails open
    # (close_pass_reason_or_none).
    if event.get("agent_type") == FORK_AGENT_TYPE:
        reasons = [fork_review.missing_review_reason(event), close_pass_reason_or_none(event)]
        found_reasons = [reason for reason in reasons if reason]
        if found_reasons:
            hook_input.emit_decision("deny", " ".join(found_reasons))
        return

    if event.get("agent_type") != "coder":
        return

    # The age check runs before the lock, so a coder that the gate does not cover never waits on the lock. The
    # gate is read again under the lock: a coder that held it may have written its result.
    gate_file = read_session_pointer(event.get("session_id")) or gate_path(event.get("cwd") or ".")
    checked_gate = read_gate(gate_file)
    if checked_gate is None or time.time() - checked_gate["setAt"] > MAX_GATE_AGE_SECONDS:
        return

    agent_id = event.get("agent_id") or "unknown"
    try:
        report = _run_gate_under_lock(gate_file, checked_gate, agent_id, hook_started)
    except PhaseBindingError as error:
        hook_input.emit_decision("deny", str(error))
        return
    if report is None:
        return

    if report.coder["result"] == "deny":
        reason = denial(report.failures, narrowed=report.coder.get("narrowed", False))
        hook_input.emit_decision("deny", reason + restored_note(report.coder))
        return

    tool_input = event.get("tool_input") or {}
    stamped = coder_gate_outcomes.stamped_handback(tool_input, report.coder, GATE_BUDGET_SECONDS)
    print(json.dumps(stamped))


def run_bash_hook():
    event = json.load(sys.stdin)
    agent_type = event.get("agent_type")
    if agent_type not in ("coder", FORK_AGENT_TYPE):
        return

    command = str((event.get("tool_input") or {}).get("command", ""))
    cwd = event.get("cwd") or "."
    # A crash here fails closed (run_gate exits 2). Only the write check fails open on a missing parser.
    written_paths = repo_file_writes(command, cwd, allow_intra_repo_mv=(agent_type == "coder"))
    if written_paths:
        log_bash_deny(cwd, "shell-write-deny")
        paths = ", ".join(written_paths)
        reason = (
            f"The code-fork cannot write {paths}. Dispatch a coder and run review before ticking the phase."
            if agent_type == FORK_AGENT_TYPE
            else SHELL_WRITE_REASON.format(paths=paths)
        )
        hook_input.emit_decision("deny", reason)
        return
    if agent_type == FORK_AGENT_TYPE:
        return

    reason = whole_package_reason(command, cwd)
    if reason is None:
        return

    log_bash_deny(cwd, "whole-package-deny")
    hook_input.emit_decision("deny", reason)


def log_bash_deny(cwd, result):
    repo_name = pathlib.Path(cwd).name
    row = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "repo": repo_name, "result": result}
    append_gate_log(row)


def _parse_set_arguments(set_arguments):
    # (the --env assignments, the commands) of the arguments after `set`.
    env_assignments = []
    while len(set_arguments) >= 2 and set_arguments[0] == "--env":
        env_assignments.append(set_arguments[1])
        set_arguments = set_arguments[2:]
    if "--env" in set_arguments:
        sys.exit("coder-gate: --env needs NAME=value, got nothing after it")
    return env_assignments, set_arguments


def main():
    if script_utils.help_requested(sys.argv[1:]):
        print(USAGE)
        return

    verb = sys.argv[1] if len(sys.argv) > 1 else ""
    if verb == "set":
        env_assignments, commands = _parse_set_arguments(sys.argv[2:])
        if commands == [PHASE_FLAG]:
            set_phase_gate(env_assignments)
        else:
            set_gate(commands, env_assignments)
        return
    if verb in ("summary", "clear", "finish"):
        try:
            report_gate(verb)
        except PhaseBindingError as error:
            sys.exit(f"coder-gate: {error}")
        return
    if verb == "hook":
        hook_input.run_gate(run_hook)
    if verb == "bash-hook":
        hook_input.run_gate(run_bash_hook)
    sys.exit(USAGE)


if __name__ == "__main__":
    release_import_guard()
    main()
