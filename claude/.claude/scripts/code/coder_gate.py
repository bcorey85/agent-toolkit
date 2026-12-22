"""Hand-back gate for coder subagents. Run set and clear from inside the repo.

  coder_gate.py set [--env NAME=value]... <command>...
                        store the check commands, each one shell command from the repo root, and the variables each
                        one runs with. The gate covers any coder.
  coder_gate.py set [--env NAME=value]... --phase
                        store no command: each hand-back derives them (code/coder_gate_phase.py).
  coder_gate.py summary print each coder's last gate result
  coder_gate.py clear   print each coder's last gate result, then delete the gate
  coder_gate.py finish  run from the repo root right after the coder returns. A coder handed back through the hook:
                        acts as `clear`. None did: runs the stored commands now. A real failure keeps the gate and
                        exits 1, up to MAX_DENIES failing runs.
  coder_gate.py hook    PreToolUse hook on SubagentHandback: runs the gate that the session's pointer names, else the
                        cwd's (lib/coder_gate_state.py), and denies on a failure, at most MAX_DENIES times per coder.
                        A code-fork is judged by fork_review.py and fork_close_pass.py, and reads no gate file.
  coder_gate.py bash-hook
                        PreToolUse hook on Bash: blocks detected Bash writes into a work tree by a coder or
                        code-fork. Only a coder is subject to the whole-package check.

A command may hold {files}, or {files:.ts,.tsx} to keep only those suffixes, and {tests} or {tests:.ts,.tsx} to keep
only test-named files; {jest-tests} also keeps the script files under __tests__/, which jest runs. At every hand-back
the gate fills it with the files the coder changed: tracked changes against HEAD plus untracked files, relative to the
directory of a leading `cd <dir> &&` or of a package manager's folder flag (`pnpm -C`, `npm --prefix`,
`yarn --cwd`), else the repo root. A command whose list is empty is skipped, never passed or failed.

set and a coder's bash-hook block whole test suites, whole-package lint or builds, including through a make target
or a docker exec or run call (make is read from the Makefile text; a NAME=value argument, a missing Makefile or a
missing target lets the call through, and make -n, -q, -t or -h runs no recipe line except one marked `+` or one
that names `$(MAKE)`, which is not judged). `set` stores the declared quality check as written. The gate runs at
every hand-back and a coder runs its checks after every edit, and the review loop runs the full check command once.

With no gate, a gate older than 6 hours, or another agent type, the hand-back goes through untouched."""

import json
import pathlib
import sys
import time

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / folder) for folder in ("code", "lib", "telemetry")]
import import_guard

# Fail-closed on a broken import (exit 2, the call does not run). After the imports the hook verbs run inside
# hook_input.run_gate, which blocks on a judging crash; the `set`, `summary` and `clear` CLI verbs keep their traceback.
guarded_tool = "SubagentHandback" if sys.argv[1:2] == ["hook"] else "Bash"
release_import_guard = import_guard.guard("coder-gate", __name__, tool=guarded_tool)
import coder_gate_outcomes
import coder_gate_state
import file_lock
import fork_close_pass
import fork_review
import gate_env
import hook_input
import script_utils
from agent_names import FORK_AGENT_TYPE
from check_scope import scanned_command
from coder_gate_commands import refusal_kind, whole_package_reason, whole_recipe_lines
from coder_gate_outcomes import (
    NARROWED_DENIAL_OPENING,
    command_lists_text,
    denial,
    failure_text,
    restored_note,
    scope_note,
)
from repo_file_writes import repo_file_writes

USAGE = (
    "usage: coder_gate.py set [--env NAME=value]... (--phase | <command>...) | summary | clear | finish | hook | "
    "bash-hook"
)
PHASE_FLAG = "--phase"
# The timeout of the SubagentHandback hook that runs the gate (settings.json). Claude Code kills the hook at it and the
# hand-back then passes with no verdict.
HOOK_TIMEOUT_SECONDS = 3600
# The whole gate run's budget, counted from the hook's entry: the hook timeout less 10 minutes for the git calls, the
# output sort and the state write, so the hook finishes on its own. The age check runs before the lock and the
# lock wait comes off the budget.
GATE_BUDGET_SECONDS = HOOK_TIMEOUT_SECONDS - 600
GATE_LOG = pathlib.Path.home() / ".claude/coder-gate.jsonl"
FINISH_KEY = "finish"
SHELL_WRITE_REASON = (
    "This command writes {paths} through the shell, which skips the Write and Edit gates. Write "
    "or change a repo file with Write or Edit, and move a repo file with plain mv; put a scratch "
    "file in your scratchpad."
)


def _gate_target():
    # (the gate file, the repo root) that `set` writes for.
    gate_file = coder_gate_state.gate_path(".")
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
    coder_gate_state.store_gate(gate_file, gate)


def set_phase_gate(gate_assignments):
    import code_run_folder

    gate_file, repo_root = _gate_target()
    binding = code_run_folder.phase_binding(repo_root)
    if not all(binding.get(key) for key in ("plan", "phase", "base")):
        sys.exit("coder-gate: set --phase needs a bound phase; run `phase_start.py --phase <plan> <N>` first")
    _store_gate(gate_file, repo_root, {coder_gate_state.DERIVED_KEY: True, "commands": []}, gate_assignments)
    print("coder gate set: commands are derived from the phase's changes at each hand-back")


def set_gate(commands, gate_assignments):
    gate_file, repo_root = _gate_target()
    if not commands:
        sys.exit("coder-gate: set needs at least one command")

    # The gate runs each command from the repo root, so the commands are judged from there.
    import local_check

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
    gate_file = coder_gate_state.gate_path(".")
    gate = coder_gate_state.read_gate(gate_file)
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
        coder_gate_state.delete_gate(gate_file)


def finish_gate(gate_file, checked_gate):
    # Exit 1 only when the coder never handed back through the hook and the stored commands fail now.
    import coder_gate_run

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
            f"coder gate: still failing after {coder_gate_run.MAX_DENIES} sends to the coder. This is no pass: carry "
            "each failing command above and its result as a failing check until a later check covers it."
        )
    coder_gate_state.delete_gate(gate_file)


def append_gate_log(row):
    if not script_utils.telemetry_switch_on():
        return

    script_utils.append_jsonl(GATE_LOG, row)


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


def _run_gate_under_lock(gate_file, checked_gate, agent_id, hook_started=None):
    # The report of the run, or None when the gate was cleared or set again during the lock wait. A coder's run is
    # stored under its agent id; agent_id None is the `finish` run, stored under FINISH_KEY. A hook run's budget
    # counts from hook_started, so the lock wait comes off it; a finish run gets the whole budget.
    # The run and phase modules are imported where a gate runs, not at the top: the Bash hook loads this module on
    # every call.
    import coder_gate_run

    lock_path = gate_file.with_suffix(".lock")
    with file_lock.hold_exclusive(lock_path, GATE_BUDGET_SECONDS):
        # Fail-open: a gate cleared, or set again (new setAt) during the lock wait, is not the gate
        # that was checked above, so the hand-back goes through.
        gate = coder_gate_state.read_gate(gate_file)
        if gate is None or gate["setAt"] != checked_gate["setAt"]:
            return None

        budget_seconds = GATE_BUDGET_SECONDS
        if hook_started is not None:
            budget_seconds -= time.monotonic() - hook_started
        records = gate if agent_id is None else gate["coders"]
        record_key = FINISH_KEY if agent_id is None else agent_id
        run_gate, notes, phase_steps = gate, [], None
        if gate.get(coder_gate_state.DERIVED_KEY):
            import coder_gate_phase

            phase_steps = coder_gate_phase
            run_gate, notes = coder_gate_phase.derived_gate(gate)
        earlier = records.get(record_key, {})
        report = coder_gate_run.run_stored_gate(run_gate, budget_seconds, earlier, phase_steps)
        if notes:
            report.coder["notes"] = notes
        records[record_key] = report.coder
        coder_gate_state.write_gate(gate_file, gate)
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
    pointed_file = coder_gate_state.read_session_pointer(event.get("session_id"))
    gate_file = pointed_file or coder_gate_state.gate_path(event.get("cwd") or ".")
    checked_gate = coder_gate_state.read_gate(gate_file)
    if checked_gate is None or time.time() - checked_gate["setAt"] > gate_env.MAX_GATE_AGE_SECONDS:
        return

    agent_id = event.get("agent_id") or "unknown"
    try:
        report = _run_gate_under_lock(gate_file, checked_gate, agent_id, hook_started)
    except coder_gate_state.PhaseBindingError as error:
        hook_input.emit_decision("deny", str(error))
        return
    if report is None:
        return

    if report.coder["result"] == "deny":
        narrowed = report.coder.get("narrowed", False)
        derived = bool(checked_gate.get(coder_gate_state.DERIVED_KEY))
        reason = denial(report.failures, narrowed=narrowed, derived=derived)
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
        except coder_gate_state.PhaseBindingError as error:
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
