"""branch_ci.py: the default branch of a repo, by local refs only."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import script_utils

FALLBACK_DEFAULT_BRANCHES = ("master", "main")


class BranchReadError(Exception):
    """Git failed while the checked-out branch or the default branch was read."""


def default_branch(repo):
    """The default branch name: origin/HEAD, else origin/master, else origin/main, by local refs only; None when none
    exists. Raises BranchReadError when the read of origin/HEAD fails; a fallback ref that git cannot read counts as
    missing."""
    head = script_utils.remote_default_branch(repo, BranchReadError)
    if head:
        return head.removeprefix("origin/")

    for name in FALLBACK_DEFAULT_BRANCHES:
        found = script_utils.git_output(repo, "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{name}")
        if found:
            return name
    return None
