"""rule_text_check.py: which rule-meter scenarios of agent-evals a lane strands by changing prompt prose.
agent-evals' `rule_meter.py check-rule-texts --json` judges one checkout; this runs it on the lane and, when it
reports anything, on the base's prompt tree, so only what the lane itself strands counts."""

import json
import pathlib
import tempfile
from typing import NamedTuple

import merge_gate_paths
import script_utils

CHECK_SCRIPT = "rule_meter.py"
CHECK_COMMAND = "check-rule-texts"
STRANDED_EXIT = 1


class CheckMissingError(Exception):
    """agent-evals is not on this host."""


class CheckFailedError(Exception):
    """The check could not run, or gave no report that can be read."""


class RuleTextReport(NamedTuple):
    """`refusals` holds what stops a gate: the scenarios the lane strands, or why that is not known. `notes` holds what
    a caller only prints."""

    refusals: list
    notes: list


def output_tail(finished):
    lines = script_utils.output_lines(finished)
    return "\n".join(lines[-script_utils.OUTPUT_TAIL_LINES :])


def _parse_entry(item, unreadable):
    if not isinstance(item, dict):
        raise CheckFailedError(unreadable)
    scenario = item.get("id")
    reason = item.get("reason")
    valid = isinstance(scenario, str) and scenario.strip() and isinstance(reason, str) and reason.strip()
    if not valid:
        raise CheckFailedError(unreadable)
    return scenario, f"{scenario}: {reason}"


def parse_stranded(finished):
    """{scenario ID: report line} from the JSON array `check-rule-texts --json` prints on stdout."""
    unreadable = f"{CHECK_SCRIPT} exited {finished.returncode} with no readable JSON report:\n{output_tail(finished)}"
    try:
        items = json.loads(finished.stdout)
    except ValueError as error:
        raise CheckFailedError(unreadable) from error
    if not isinstance(items, list):
        raise CheckFailedError(unreadable)
    if finished.returncode == 0:
        if items:
            raise CheckFailedError(unreadable)
        return {}
    if not items:
        raise CheckFailedError(unreadable)
    return dict(_parse_entry(item, unreadable) for item in items)


def stranded_scenarios(toolkit, cwd):
    """{scenario ID: report line} of the scenarios stranded in the checkout `toolkit`; empty when it is clean."""
    arguments = [CHECK_COMMAND, "--json", "--toolkit", str(toolkit)]
    try:
        finished = script_utils.run_agent_evals(CHECK_SCRIPT, arguments, CheckFailedError, cwd)
    except FileNotFoundError as error:
        raise CheckMissingError(str(error)) from error
    if finished.returncode not in (0, STRANDED_EXIT):
        raise CheckFailedError(f"{CHECK_SCRIPT} exited {finished.returncode}:\n{output_tail(finished)}")
    return parse_stranded(finished)


def stranded_at_base(lane, base_ref):
    """stranded_scenarios of the prompt tree committed at `base_ref`."""
    with tempfile.TemporaryDirectory(prefix="rule-text-base-") as folder:
        archive = str(pathlib.Path(folder) / "base.tar")
        export = ["git", "archive", f"--output={archive}", base_ref, merge_gate_paths.CLAUDE_RUNTIME]
        script_utils.run_or_raise(export, CheckFailedError, cwd=lane, check=True)
        unpack = ["tar", "-xf", archive, "-C", folder]
        script_utils.run_or_raise(unpack, CheckFailedError, check=True)
        return stranded_scenarios(folder, lane)


def check_lane(lane, base_ref, paths):
    """The RuleTextReport of a lane whose diff against `base_ref` names `paths`. The lane's work tree must be its HEAD
    and hold `base_ref`."""
    if not merge_gate_paths.rule_prose_paths(paths):
        return RuleTextReport([], [])
    try:
        in_lane = stranded_scenarios(lane, lane)
    except CheckMissingError as error:
        return RuleTextReport([], [f"rule texts not checked: {error}"])
    except CheckFailedError as error:
        return RuleTextReport([f"not checked: {error}"], [])
    if not in_lane:
        return RuleTextReport([], [])
    try:
        at_base = stranded_at_base(lane, base_ref)
    except (CheckMissingError, CheckFailedError) as error:
        failure = f"not checked: the run on {base_ref} failed, so these may be the lane's own: {error}"
        return RuleTextReport([failure, *in_lane.values()], [])
    refusals = [line for scenario, line in in_lane.items() if scenario not in at_base]
    notes = [f"already stranded at {base_ref}: {line}" for scenario, line in in_lane.items() if scenario in at_base]
    return RuleTextReport(refusals, notes)
