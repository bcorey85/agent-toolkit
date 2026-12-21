"""rule_text_check.py: which rule-meter scenarios of agent-evals a lane strands by changing prompt prose.
agent-evals' `rule_meter.py check-rule-texts` judges one checkout; this runs it on the lane and, when it reports
anything, on the base's prompt tree, so only what the lane itself strands counts."""

import pathlib
import re
import tempfile
from typing import NamedTuple

import merge_gate_paths
import script_utils

CHECK_SCRIPT = "rule_meter.py"
CHECK_COMMAND = "check-rule-texts"
TOOLKIT_TREE = "claude/.claude"
STRANDED_EXIT = 1
USAGE_EXIT = 2
STRANDED_LINE = re.compile(r"([A-Za-z0-9_-]+): .+")
SUMMARY_LINE = re.compile(r"(\d+) scenario\(s\) lost their root or rule text; .+")
OUTPUT_TAIL_LINES = 20


class CheckMissingError(Exception):
    """agent-evals, or its check-rule-texts subcommand, is not on this host."""


class CheckFailedError(Exception):
    """The check could not run, or gave no report that can be read."""


class RuleTextReport(NamedTuple):
    """`refusals` holds what stops a gate: the scenarios the lane strands, or why that is not known. `notes` holds what
    a caller only prints."""

    refusals: list
    notes: list


def output_tail(finished):
    lines = (finished.stdout + finished.stderr).strip().splitlines()
    return "\n".join(lines[-OUTPUT_TAIL_LINES:])


def parse_stranded(finished):
    """{scenario ID: report line} of a stranded report. A traceback exits with the same code, so the report counts only
    when its last line gives the number of scenario lines above it."""
    unreadable = f"{CHECK_SCRIPT} exited {finished.returncode} with no readable report:\n{output_tail(finished)}"
    lines = finished.stdout.splitlines()
    if not lines:
        raise CheckFailedError(unreadable)
    summary = SUMMARY_LINE.fullmatch(lines[-1])
    matches = [STRANDED_LINE.fullmatch(line) for line in lines[:-1]]
    if summary is None or not all(matches) or int(summary.group(1)) != len(matches):
        raise CheckFailedError(unreadable)
    return {match.group(1): match.group(0) for match in matches}


def stranded_scenarios(toolkit, cwd):
    """{scenario ID: report line} of the scenarios stranded in the checkout `toolkit`; empty when it is clean."""
    arguments = [CHECK_COMMAND, "--toolkit", str(toolkit)]
    try:
        finished = script_utils.run_agent_evals(CHECK_SCRIPT, arguments, CheckFailedError, cwd)
    except FileNotFoundError as error:
        raise CheckMissingError(str(error)) from error
    if finished.returncode == 0 and not finished.stdout.strip():
        return {}
    if finished.returncode == USAGE_EXIT:
        raise CheckMissingError(f"{CHECK_SCRIPT} does not take {CHECK_COMMAND}:\n{output_tail(finished)}")
    if finished.returncode != STRANDED_EXIT:
        raise CheckFailedError(f"{CHECK_SCRIPT} exited {finished.returncode}:\n{output_tail(finished)}")
    return parse_stranded(finished)


def stranded_at_base(lane, base_ref):
    """stranded_scenarios of the prompt tree committed at `base_ref`."""
    with tempfile.TemporaryDirectory(prefix="rule-text-base-") as folder:
        archive = str(pathlib.Path(folder) / "base.tar")
        export = ["git", "archive", f"--output={archive}", base_ref, TOOLKIT_TREE]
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


def direct_check_pass(base_ref_of, prefix):
    """The land_lane check_pass of a direct run: the user approved the landing, so it prints and goes on.
    `base_ref_of` gives the full ref of <remote>/<base>."""

    def report_only(lane, remote_base, _vouched, _repo):
        base_ref = base_ref_of(remote_base)
        paths = script_utils.diff_paths(lane, f"{base_ref}..HEAD")
        if paths is None:
            print(f"{prefix}rule texts not checked: git diff {base_ref}..HEAD failed in {lane}")
            return
        report = check_lane(lane, base_ref, paths)
        for text in [*report.notes, *report.refusals]:
            for line in text.splitlines():
                print(f"{prefix}{line}")

    return report_only
