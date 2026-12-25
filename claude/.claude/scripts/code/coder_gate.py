"""PreToolUse hook on Bash for coder subagents and code-forks.

  coder_gate.py bash-hook
                        blocks detected Bash writes into a work tree by a coder or code-fork. Only a coder is subject
                        to the whole-package check.

A coder's bash-hook blocks whole test suites, whole-package lint or builds, including through a make target or a
docker exec or run call (make is read from the Makefile text; a NAME=value argument, a missing Makefile or a missing
target lets the call through, and make -n, -q, -t or -h runs no recipe line except one marked `+` or one that names
`$(MAKE)`, which is not judged). A coder runs its checks after every edit, and the review loop runs the full check
command once."""

import sys

if __name__ == "__main__" and sys.argv[1:] == ["hook"]:
    # Sessions started before the hand-back check went still run this verb. Drop it in the next release.
    sys.exit(0)

import json
import pathlib
import time

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / folder) for folder in ("lib", "telemetry")]
import import_guard

# Fail-closed on a broken import (exit 2, the call does not run). After the imports the hook runs inside
# hook_input.run_gate, which blocks on a judging crash.
import_guard.guard("coder-gate", __name__)
import hook_input
import script_utils
from agent_names import FORK_AGENT_TYPE
from coder_gate_commands import whole_package_reason
from repo_file_writes import repo_file_writes

USAGE = "usage: coder_gate.py bash-hook"
GATE_LOG = pathlib.Path.home() / ".claude/coder-gate.jsonl"
SHELL_WRITE_REASON = (
    "This command writes {paths} through the shell, which skips the Write and Edit gates. Write "
    "or change a repo file with Write or Edit, and move a repo file with plain mv; put a scratch "
    "file in your scratchpad."
)


def append_gate_log(row):
    if not script_utils.telemetry_switch_on():
        return

    script_utils.append_jsonl(GATE_LOG, row)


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
        log_bash_block(cwd, "shell-write-deny")
        paths = ", ".join(written_paths)
        reason = (
            f"The code-fork cannot write {paths}. Dispatch a coder for the change."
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

    log_bash_block(cwd, "whole-package-deny")
    hook_input.emit_decision("deny", reason)


def log_bash_block(cwd, result):
    repo_name = pathlib.Path(cwd).name
    row = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "repo": repo_name, "result": result}
    append_gate_log(row)


def main():
    if sys.argv[1:] != ["bash-hook"]:
        sys.exit(USAGE)
    hook_input.run_gate(run_bash_hook)


if __name__ == "__main__":
    main()
