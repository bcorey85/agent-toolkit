"""The commands a `coder_gate.py set --phase` gate derives at each run: gate_commands.changed_gate_commands over the
diff against the base in the run folder's phase.json, after the targeted check's pre-commit step (or its fallback) on
the changed files.

coder_gate.py imports this module only where such a gate runs, with code/ and lib/ on sys.path."""

import pathlib
import re
import sys

import code_run_folder
import coder_gate_state
import format_files
import gate_commands
import gate_env
import script_utils
from coder_gate_outcomes import SetupFault, SortedFailures
from coder_gate_run import GateFailure

sys.path.append(str(pathlib.Path(__file__).resolve().parent.parent / "review"))
import full_check_targeted

# The key of a derived run that lists the files of the fallback format check.
FALLBACK_PATHS_KEY = "formatFallbackPaths"
# The key of a derived run that names the pre-commit command, unset when the phase changed its config.
FORMAT_COMMAND_KEY = "formatCommand"
# What pre-commit prints when it breaks itself, as apart from a hook that fails.
PRE_COMMIT_BROKE = re.compile(r"^(?:An unexpected error|An error) has occurred:", re.MULTILINE)


def derived_gate(gate):
    # (the gate with this run's commands, the lines that say what they leave out).
    repo_root = gate["repoRoot"]
    binding = code_run_folder.phase_binding(repo_root)
    plan, phase, base = (binding.get(key) for key in ("plan", "phase", "base"))
    commit = None
    if base:
        commit = script_utils.git_output(repo_root, "rev-parse", "--verify", "--end-of-options", f"{base}^{{commit}}")
    if not (plan and phase and commit):
        raise coder_gate_state.PhaseBindingError(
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


def with_broken_format_step_as_setup_fault(gate, sorted_failures):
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


def format_fallback_failures(gate):
    # The phase check's read-only lint and format check, for a repo whose pre-commit cannot run.
    paths = gate.get(FALLBACK_PATHS_KEY)
    if not paths:
        return []

    problems = format_files.pre_commit_fallback_problems(gate["repoRoot"], paths)
    return [GateFailure(command, "exit 1", output) for command, output in problems]
