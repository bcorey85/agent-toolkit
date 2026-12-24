"""The pre-commit step of a phase's changed files, for code/coder_gate_phase.py."""

import shlex
from typing import NamedTuple

import pre_commit_format
import script_utils


class TargetedStep(NamedTuple):
    """Only the final hook step has files to restore. A missing hook runner selects the fallback."""

    command: str | None
    hook_paths: list[str] | None = None

    @property
    def check_only(self):
        return self.hook_paths is not None


def pre_commit_plan(repo, base, env):
    changed = script_utils.changed_files(repo, base, with_deleted=True)
    changed_paths = [path for path in changed if (repo / path).is_file()]
    if not changed_paths or not (repo / pre_commit_format.PRE_COMMIT_CONFIG).is_file():
        return None
    runner = pre_commit_format.pre_commit_runner(repo, env)
    command = shlex.join([*runner, "run", "--files", *changed_paths]) if runner else None
    return TargetedStep(command, changed_paths)
