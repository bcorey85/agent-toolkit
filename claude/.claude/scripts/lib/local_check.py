"""A repo's quality check, whether CI runs its full suite, and the branches that push without review, named in the
machine-local `CLAUDE.local.md`. The one exception is the quality check, which falls back to the repo's own
CLAUDE.md `Quality check:` line when the local file has no entry.

One entry per line: ``Quality check (<repo name>): `<command>` ``, `Full suite (<repo name>): CI` or
`Push without review (<repo name>): <branch>[, <branch>]`, or `ADR default (<repo name>): no`, as a bare
line or a list item. The repo name is the folder
name of the repo's main checkout, found through the git common dir, so a linked worktree with another folder
name matches the same entry. HOME comes from the environment."""

import collections
import os
import pathlib
import re
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent)]

import script_utils

LOCAL_FILE = pathlib.Path(".claude") / "CLAUDE.local.md"
# group 1 is the repo name, group 2 the command.
LOCAL_CHECK_LINE = re.compile(r"^\s*[-*]?\s*Quality check \(([^)]+)\):\s*`([^`]+)`", re.I | re.M)
# group 1 is the repo name.
LOCAL_SUITE_IN_CI_LINE = re.compile(r"^\s*[-*]?\s*Full suite \(([^)]+)\):\s*`?CI`?\s*$", re.I | re.M)
# group 1 is the repo name, group 2 the comma-separated branch names.
LOCAL_UNREVIEWED_PUSH_LINE = re.compile(r"^\s*[-*]?\s*Push without review \(([^)]+)\):[ \t]*(.*)$", re.I | re.M)

# The CLAUDE.md line that names the repo's full check; group 1 is the command.
QUALITY_CHECK_LINE = re.compile(r"^\s*[-*]?\s*Quality check:\s*`([^`]+)`", re.I | re.M)
# Where a declared check was read: the home folder's CLAUDE.local.md or the repo's CLAUDE.md.
SOURCE_LOCAL_FILE = "local"
SOURCE_REPO_FILE = "repo"
DeclaredCheck = collections.namedtuple("DeclaredCheck", "command source")

LOCAL_ADR_DEFAULT_NO_LINE = re.compile(r"^[ \t]*[-*]?[ \t]*ADR default \(([^)]+)\):[ \t]*no[ \t]*$", re.I | re.M)


def local_adr_default(repo):
    """Require an ADR unless the local file opts this repo out."""
    return not _has_local_entry(repo, LOCAL_ADR_DEFAULT_NO_LINE)


def main_checkout_name(repo):
    """The folder name of the main checkout of the repo that holds `repo`: that of a linked worktree's main checkout
    too. Outside git, or with a git that cannot answer, the folder name of `repo` itself."""
    repo_path = pathlib.Path(repo).resolve()
    main_dir = script_utils.main_checkout_dir(repo_path)
    if main_dir is None:
        return repo_path.name
    if main_dir.is_bare:
        return main_dir.folder.name.removesuffix(".git")
    return main_dir.folder.name


def _local_file_text(repo):
    """(the text of the home folder's CLAUDE.local.md, the repo's entry name), or (None, None) with no such file."""
    home = pathlib.Path(os.environ.get("HOME") or pathlib.Path.home())
    local_file = home / LOCAL_FILE
    if not local_file.is_file():
        return None, None

    return local_file.read_text(errors="replace"), main_checkout_name(repo)


def _has_local_entry(repo, pattern):
    text, repo_name = _local_file_text(repo)
    if text is None:
        return False
    return any(match.group(1).strip() == repo_name for match in pattern.finditer(text))


def local_check_command(repo):
    """The command of the repo's entry in the home folder's CLAUDE.local.md, or None when the file or the entry is
    missing."""
    text, repo_name = _local_file_text(repo)
    if text is None:
        return None

    for match in LOCAL_CHECK_LINE.finditer(text):
        if match.group(1).strip() == repo_name:
            return match.group(2)
    return None


def declared_check_command(repo):
    """The command of the repo's CLAUDE.md `Quality check:` line, or None when the file or the line is missing."""
    claude_md = pathlib.Path(repo) / "CLAUDE.md"
    if not claude_md.is_file():
        return None

    match = QUALITY_CHECK_LINE.search(claude_md.read_text(errors="replace"))
    if not match:
        return None

    return match.group(1)


def declared_quality_check(repo):
    """The repo's declared quality check as a DeclaredCheck: the entry in the home folder's CLAUDE.local.md, else the
    repo's CLAUDE.md `Quality check:` line. None when neither declares one."""
    local = local_check_command(repo)
    if local:
        return DeclaredCheck(local, SOURCE_LOCAL_FILE)

    declared = declared_check_command(repo)
    if declared:
        return DeclaredCheck(declared, SOURCE_REPO_FILE)
    return None


def local_full_suite_in_ci(repo):
    """True when the home folder's CLAUDE.local.md holds the repo's `Full suite (<repo name>): CI` entry."""
    return _has_local_entry(repo, LOCAL_SUITE_IN_CI_LINE)


def local_unreviewed_push_branches(repo):
    """The branch names the repo's `Push without review (<repo name>): <branch>[, <branch>]` entries in the home
    folder's CLAUDE.local.md list; empty when the file or the entry is missing."""
    text, repo_name = _local_file_text(repo)
    if text is None:
        return frozenset()

    branches = set()
    for match in LOCAL_UNREVIEWED_PUSH_LINE.finditer(text):
        if match.group(1).strip() != repo_name:
            continue
        names = (name.strip().strip("`") for name in match.group(2).split(","))
        branches.update(name for name in names if name)
    return frozenset(branches)
