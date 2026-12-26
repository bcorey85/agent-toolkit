"""Locate /code run folders in a checkout or across a repository's worktrees."""

import pathlib
import sys

import code_run_names
import script_utils


def phase_dir_or_none(repo):
    """<git dir>/code-phase, which stays right in a linked worktree, where .git is a file; None when git cannot say."""
    return script_utils.git_path(repo, code_run_names.RUN_FOLDER_NAME)


def phase_dir(repo, caller="code_run_folder"):
    folder = phase_dir_or_none(repo)
    if folder is None:
        sys.exit(f"{caller}: {repo} is not inside a git checkout")
    return folder


def phase_dirs(repo):
    """Include linked worktrees even outside the search root; Git keeps all their run folders together."""
    directory = script_utils.git_output(repo, "rev-parse", "--path-format=absolute", "--git-common-dir", timeout=5)
    if not directory:
        raise script_utils.GitCallError(f"cannot locate the Git directory for {repo}")
    common = pathlib.Path(directory).resolve(strict=True)
    yield common / code_run_names.RUN_FOLDER_NAME
    try:
        linked = list((common / "worktrees").iterdir())
    except FileNotFoundError:
        return
    for worktree in linked:
        yield worktree / code_run_names.RUN_FOLDER_NAME
