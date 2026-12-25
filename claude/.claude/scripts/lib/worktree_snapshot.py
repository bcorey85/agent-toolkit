"""The working-tree state of a git repo: each dirty or untracked file with its status, a file's hash, and the whole tree
as one tree object or snapshot commit. Any repo."""

import hashlib
import json
import os
import pathlib
import shutil
import tempfile

from script_utils import GitCallError, git_output, git_path, repo_root, run_or_raise

UNTRACKED = "??"
# The hash of a file that exists but cannot be read.
UNREADABLE = "unreadable"
# A rename or copy entry in `git status --porcelain -z`, in the index column or the work tree column, is followed by a
# second entry that holds the old path.
RENAME_CODES = ("R", "C")


def status_entries(root, strict=False):
    """({path: two-letter status}, {new path: old path} of each rename or copy) of every dirty or untracked file,
    paths relative to the work tree root. A failed `git status` reads as no dirty file, or raises GitCallError with
    `strict`."""
    output = git_output(root, "status", "--porcelain", "-z", "--find-renames", "--untracked-files=all")
    if output is None and strict:
        raise GitCallError(f"`git status` failed in {root}")
    output = output or ""
    entries = output.split("\0")
    codes = {}
    origins = {}
    index = 0
    while index < len(entries):
        entry = entries[index]
        index += 1
        if len(entry) < 4:
            continue

        code, path = entry[:2], entry[3:]
        codes[path] = code
        if code[0] in RENAME_CODES or code[1] in RENAME_CODES:
            origins[path] = entries[index]
            index += 1
    return codes, origins


def status_codes(root, strict=False):
    """{path: two-letter status} of every dirty or untracked file, paths relative to the work tree root. `strict`
    raises GitCallError when `git status` fails."""
    return status_entries(root, strict)[0]


def staged_paths(root):
    """The paths the index holds changes for: the index status column is neither blank nor untracked."""
    return [name for name, code in status_codes(root).items() if code[0] not in " ?"]


def file_hash(root, path):
    """The SHA-256 of the file's bytes, None when it does not exist, or UNREADABLE when it cannot be read."""
    target = root / path
    if not target.is_file():
        return None

    try:
        return hashlib.sha256(target.read_bytes()).hexdigest()
    except OSError:
        return UNREADABLE


class WorkTreeTreeError(RuntimeError):
    """A git call that work_tree_tree needs failed."""


def work_tree_tree(repo):
    """The tree object id of the work tree as it stands: tracked edits and untracked files included, gitignored files
    left out. If Git cannot resolve the index path, raise WorkTreeTreeError. Otherwise, copy the index if it exists
    or start with an empty scratch index. The real index is never written."""
    root = repo_root(repo)
    if root is None:
        raise WorkTreeTreeError(f"{repo} is not inside a git work tree")

    real_index = git_path(repo, "index")
    if real_index is None:
        raise WorkTreeTreeError(f"`git rev-parse --git-path index` failed in {repo}")

    with tempfile.TemporaryDirectory(prefix="work-tree-tree-") as scratch_folder:
        scratch_index = pathlib.Path(scratch_folder) / "index"
        if real_index.is_file():
            # Git rereads a file whose timestamp is not older than the index's, so a newer copy would hide a fresh edit.
            shutil.copy2(real_index, scratch_index)
        scratch_env = {**os.environ, "GIT_INDEX_FILE": str(scratch_index)}
        run_or_raise(["git", "add", "-A"], WorkTreeTreeError, cwd=repo, check=True, env=scratch_env)
        written = run_or_raise(["git", "write-tree"], WorkTreeTreeError, cwd=repo, check=True, env=scratch_env)
        return written.stdout.strip()


def save_snapshot(repo, ref):
    """The commit that stands for the work tree: HEAD on a clean tree, else a commit of work_tree_tree on HEAD kept
    under `ref`. Raises WorkTreeTreeError, or GitCallError when `git status` fails."""
    root = repo_root(repo)
    if root is None:
        raise WorkTreeTreeError(f"{repo} is not inside a git work tree")

    head = git_output(root, "rev-parse", "--verify", "HEAD")
    if not head:
        raise WorkTreeTreeError(f"`git rev-parse HEAD` failed in {root}")

    if not status_codes(root, strict=True):
        return head

    tree = work_tree_tree(root)
    commit_argv = ["git", "commit-tree", tree, "-p", head, "-m", f"snapshot {ref}"]
    committed = run_or_raise(commit_argv, WorkTreeTreeError, cwd=root, check=True)
    snapshot = committed.stdout.strip()
    run_or_raise(["git", "update-ref", ref, snapshot], WorkTreeTreeError, cwd=root, check=True)
    return snapshot


if __name__ == "__main__":
    try:
        print(json.dumps(work_tree_tree(pathlib.Path.cwd())))
    except (WorkTreeTreeError, OSError) as error:
        raise SystemExit(str(error)) from error
