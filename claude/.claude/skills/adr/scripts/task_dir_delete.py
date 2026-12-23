"""The guard in front of deleting a task folder, and the delete itself."""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

CLAUDE_DIR = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(CLAUDE_DIR / "scripts" / "lib"))
import plan_folder_files
import plan_format
import script_utils

TASK_SLUG_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


class RefusedError(Exception):
    pass


def run(command, cwd=None, timeout=30):
    try:
        return subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as error:
        return subprocess.CompletedProcess(command, 127, "", str(error))


def is_committed(root, relative):
    listing = run(["git", "--literal-pathspecs", "ls-tree", "HEAD", "--", relative], cwd=root)
    return listing.returncode == 0 and bool(listing.stdout.strip())


def task_dir_problem(root, task_dir):
    plans_dir = root / "docs" / "plans"
    given = Path(os.path.abspath(task_dir))
    if given.parent != plans_dir:
        return f"{task_dir} is not exactly one slug under {plans_dir}"
    if not TASK_SLUG_PATTERN.match(given.name):
        return f"{given}: slug `{given.name}` does not match the task-dir grammar {TASK_SLUG_PATTERN.pattern}"
    return None


def git_status_entries(root, relative):
    listing = run(
        ["git", "status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignored=matching", "--", relative],
        cwd=root,
    )
    if listing.returncode != 0:
        raise RefusedError(f"git status failed: {listing.stderr.strip()}")
    entries, skip_next = [], False
    for field in listing.stdout.split("\0"):
        if skip_next or not field:
            skip_next = False
            continue
        if len(field) < 4 or field[2] != " ":
            raise RefusedError(f"git status gave an entry this script cannot read: {field!r}")
        status, path = field[:2], field[3:]
        skip_next = "R" in status or "C" in status
        entries.append((status, path))
    return entries


def refuse_hidden_edits(root, relative):
    listing = run(["git", "ls-files", "-v", "-z", "--", relative], cwd=root)
    if listing.returncode != 0:
        raise RefusedError(f"git ls-files failed: {listing.stderr.strip()}")
    hidden = [
        entry[2:] for entry in listing.stdout.split("\0") if len(entry) >= 3 and (entry[0] == "S" or entry[0].islower())
    ]
    if hidden:
        raise RefusedError(
            f"tracked files hidden from git status (skip-worktree or assume-unchanged): {', '.join(hidden[:5])}"
        )


def removable_extra_files(root, task_dir, status_entries):
    """{repo-relative path: name} of the extra files that git can give back: regular, committed and unchanged."""
    changed = {path for _status, path in status_entries}
    removable = {}
    for name in plan_folder_files.extra_files(task_dir):
        extra = task_dir / name
        relative = extra.relative_to(root).as_posix()
        if extra.is_symlink() or not extra.is_file() or relative in changed:
            continue
        if is_committed(root, relative):
            removable[relative] = name
    return removable


def non_plan_entries(root, task_dir, status_entries, *, closing=False):
    relative = task_dir.relative_to(root).as_posix()
    offenders = []
    for path in sorted(task_dir.rglob("*")):
        is_prior = path.name == plan_folder_files.PRIOR_WORK_FILE
        unsafe_prior = closing and is_prior and (path.is_symlink() or not path.is_file())
        is_named = plan_folder_files.is_plan_file(path.name, closing=closing)
        if path.parent != task_dir or path.is_dir() or not is_named or unsafe_prior:
            offenders.append(path.relative_to(root).as_posix())
    for status, path in status_entries:
        if status == "!!" and (relative + "/").startswith(path):
            continue
        inside = path[len(relative) + 1 :] if path.startswith(relative + "/") else path
        if "/" in inside or not plan_folder_files.is_plan_file(inside, closing=closing):
            offenders.append(path)
    return list(dict.fromkeys(offenders))


def last_commit_of(root, path):
    listing = run(["git", "log", "-1", "--format=%H %at", "--", str(path)], cwd=root)
    fields = listing.stdout.split()
    return (fields[0], int(fields[1]) * 10**9) if listing.returncode == 0 and len(fields) == 2 else None


def refuse_task_files_newer_than(task_files, cutoff_ns):
    newer = sorted(path.name for path in task_files if path.is_file() and script_utils.last_change_ns(path) > cutoff_ns)
    if newer:
        raise RefusedError(
            f"task dir files are newer than the draft: {', '.join(newer[:10])}. "
            "Fold them into the draft, or rerun finish with --draft-is-current if the user says the draft holds them"
        )


def refuse_unproven_draft(root, adr_file, task_dir, status_entries, options):
    adr_path = adr_file.resolve()
    tracked = run(["git", "ls-files", "--error-unmatch", "--", str(adr_path)], cwd=root)
    changes = run(["git", "status", "--porcelain", "--", str(adr_path)], cwd=root)
    draft_mtime_ns = adr_path.stat().st_mtime_ns
    if tracked.returncode != 0 or changes.stdout.strip():
        if not options.draft_is_current:
            refuse_task_files_newer_than(list(task_dir.rglob("*")), draft_mtime_ns)
        return

    relative = task_dir.relative_to(root).as_posix()
    # The close writes this copy from the tracker, so deleting it loses nothing.
    ticket_copy = ("??", f"{relative}/{plan_format.TICKET_FILE_NAME}") if options.closing else None
    uncommitted = [path for status, path in status_entries if status != "!!" and (status, path) != ticket_copy]
    if uncommitted:
        raise RefusedError(
            f"task dir has uncommitted changes: {', '.join(uncommitted[:10])}. "
            "Commit or discard them, then run finish again"
        )
    if options.draft_is_current:
        return

    ignored = []
    for status, path in status_entries:
        if status == "!!":
            ignored.extend(task_dir.rglob("*") if (relative + "/").startswith(path) else [root / path])

    draft_commit = last_commit_of(root, adr_path)
    if draft_commit is not None:
        refuse_task_files_newer_than(ignored, min(draft_mtime_ns, draft_commit[1]))
        task_commit = last_commit_of(root, task_dir)
        if task_commit is not None and script_utils.is_ancestor(root, task_commit[0], draft_commit[0]):
            return
    raise RefusedError(
        f"{adr_file} is already committed and unchanged; write the new draft before deleting the task dir. "
        "If the user says the committed draft already holds the decision, rerun finish with --draft-is-current"
    )


def check_task_dir_path(root, given):
    if problem := task_dir_problem(root, given):
        raise RefusedError(problem)
    for candidate in (given, root / "docs", root / "docs" / "plans"):
        if candidate.is_symlink():
            raise RefusedError(f"{candidate} is a symlink")
    if not given.is_dir():
        raise RefusedError(f"{given} is not a directory")
    if os.path.realpath(given) != str(given) or os.path.realpath(root) != str(root):
        raise RefusedError(f"{given} does not resolve to itself")
    given_root = script_utils.repo_root(given)
    if given_root != root:
        raise RefusedError(
            f"{given} belongs to the git repository at {given_root}, not {root}; git status cannot vouch for it"
        )


def validate_task_dir(root, task_dir_argument, *, closing=False, extra_files=()):
    if not task_dir_argument:
        raise RefusedError("--task-dir is empty; pass the absolute task dir printed by prep, or omit the flag")
    if not os.path.isabs(task_dir_argument):
        raise RefusedError(f"--task-dir `{task_dir_argument}` is relative; pass the absolute task dir printed by prep")
    given = Path(os.path.abspath(task_dir_argument))
    check_task_dir_path(root, given)

    relative = given.relative_to(root).as_posix()
    refuse_hidden_edits(root, relative)
    status_entries = git_status_entries(root, relative)
    staged_paths = [path for status, path in status_entries if status[0] not in " ?!"]
    if staged_paths:
        raise RefusedError(
            f"STOP: staged entries in the task dir: {', '.join(staged_paths[:10])}. "
            "The user must commit or unstage them, then run finish again. Nothing was unstaged."
        )
    removable = removable_extra_files(root, given, status_entries) if closing else {}
    named = {path for path, name in removable.items() if name in extra_files}
    entries = non_plan_entries(root, given, status_entries, closing=closing)
    offenders = [path for path in entries if path not in named]
    if offenders:
        refusal = f"the task dir holds files that are not plan files: {', '.join(offenders[:10])}"
        unnamed = [removable[path] for path in offenders if path in removable]
        if unnamed:
            flags = " ".join(f"--extra-file {name}" for name in unnamed)
            refusal += f". These are committed and unchanged: name each in the recap first, then pass {flags}"
        raise RefusedError(refusal)
    return given, status_entries


def delete_task_dir(root, task_dir):
    """Delete a task dir that validate_task_dir passed, which leaves no extra file in it that was not named."""
    extra_files = plan_folder_files.extra_files(task_dir)
    shutil.rmtree(task_dir)
    print(f"deleted task dir: {task_dir.relative_to(root)}")
    if extra_files:
        print(f"deleted extra files: {', '.join(extra_files)}")
