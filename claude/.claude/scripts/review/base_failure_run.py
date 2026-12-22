"""One run of a test command on a clean temporary worktree of the base commit, and the store of its results.

The targeted check (review/full_check_targeted.py) asks `base_blocks` whether the failures of a step also fail on the
base commit, which tracked files the command changes or deletes there (`changed`) and which untracked files it creates
(`created`). The run happens at most once per (base, command, environment digest): its result row is stored in
`full-check/base-failures.jsonl` of the repo's git dir, and every later ask with the same key reuses it. A run that
timed out or was killed by a stop signal stores no row, so the next ask runs the base again. A row from another
environment, an old timed-out row, an old row with no digest, or an old row with no `changed`, `created` or `masked`
is never reused (without `masked`, its block hashes include random values). A command that uses a variable the digest
leaves out reuses only a row this process wrote.

The worktree lives in a temp folder of this checkout's git dir, outside `.git` because jest finds no test under it, and
is gone once `git worktree list` no longer lists it. It is removed after every run, also on error or timeout, and a
leftover one from a killed run is swept before the next. One lock per checkout covers the store lookup through the row
write.
Fail policy: the base never excuses a failure unless its blocks matched; a store that cannot be read or written raises
ValueError or OSError, which the caller turns into a setup fault. A worktree that cannot be made or removed is reported
and never raised past the run's own result."""

import hashlib
import json
import os
import pathlib
import sys
import tempfile
import time
import uuid
from typing import NamedTuple

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent / folder) for folder in (".", "../lib")]

import check_output
import check_scope
import file_lock
import script_utils
import worktree_snapshot
from full_check_base import NO_RESULT_RESULTS, NOT_RUN_TIMEOUT
from gate_env import env_digest, uses_excluded_variable

STORE_GIT_PATH = "full-check/base-failures.jsonl"
LOCK_GIT_PATH = "full-check/base-run.lock"
WORKTREE_LINE_PREFIX = "worktree "
# The run ids of the rows this process wrote.
_OWN_RUN_IDS = set()


class BaseResult(NamedTuple):
    """`unfinished` is the NO_RESULT_RESULTS value of a base run that ended with no result, else empty."""

    row: dict | None
    reason: str
    unfinished: str = ""


def store_path(repo):
    return script_utils.required_git_path(repo, STORE_GIT_PATH)


def parse_row(path, number, line):
    try:
        row = json.loads(line)
    except json.JSONDecodeError as error:
        raise ValueError(f"{path}:{number}: torn row: {error}") from error
    if not isinstance(row, dict):
        raise ValueError(f"{path}:{number}: row is not an object")

    expected_types = {"run_id": str, "base": str, "command": str, "timed_out": bool, "at": (int, float)}
    for key, expected in expected_types.items():
        if key not in row or not isinstance(row[key], expected):
            raise ValueError(f"{path}:{number}: row has no valid {key!r}")

    if "env_digest" in row and not isinstance(row["env_digest"], str):
        raise ValueError(f"{path}:{number}: row has no valid 'env_digest'")

    blocks = row.get("blocks", "missing")
    blocks_valid = blocks is None or (
        isinstance(blocks, dict)
        and all(isinstance(key, str) and isinstance(value, str) for key, value in blocks.items())
    )
    if not blocks_valid:
        raise ValueError(f"{path}:{number}: row has no valid 'blocks'")

    created = row.get("created")
    created_valid = created is None or (isinstance(created, list) and all(isinstance(item, str) for item in created))
    if not created_valid:
        raise ValueError(f"{path}:{number}: row has no valid 'created'")

    changed = row.get("changed")
    changed_valid = changed is None or (
        isinstance(changed, dict)
        and all(isinstance(key, str) and isinstance(value, (str, type(None))) for key, value in changed.items())
    )
    if not changed_valid:
        raise ValueError(f"{path}:{number}: row has no valid 'changed'")
    return row


def read_rows(path):
    """Every row of the store, oldest first. A torn line, a non-object or a row with a missing or mistyped key raises
    ValueError naming the file and line."""
    if not path.exists():
        return []

    rows = []
    with path.open(encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            rows.append(parse_row(path, number, line))
    return rows


def recorded_row(rows, base, command, digest):
    """The newest row for this base, command and environment digest, or None. A timed-out row and a row with no digest,
    no `changed` key, no `created` key or no `masked` key never match."""
    for row in reversed(rows):
        if "created" not in row or "changed" not in row or "masked" not in row or row["timed_out"]:
            continue
        if row["base"] == base and row["command"] == command and row.get("env_digest") == digest:
            return row
    return None


def env_dirs(repo, command):
    """The first folder of each relative path word of the command's steps when `repo/<folder>` is a git-ignored
    directory, sorted and without repeats: the environment folders a fresh worktree lacks (`.venv`)."""
    found = set()
    for words in check_scope.step_words_after_wrappers(command):
        for word in words:
            if word.startswith(("-", "/", "..")):
                continue
            # "." has no parts.
            parts = pathlib.PurePosixPath(word).parts
            first_part = parts[0] if parts else ""
            if first_part in found or first_part in ("", "."):
                continue
            folder = pathlib.Path(repo) / first_part
            if folder.is_dir() and script_utils.is_git_ignored(folder):
                found.add(first_part)
    return sorted(found)


def owned_folder(repo):
    """The temp folder of this checkout's base runs; each linked worktree has its own, so no sweep reaches another's."""
    git_dir = script_utils.git_output(repo, "rev-parse", "--absolute-git-dir")
    if not git_dir:
        raise OSError(f"git cannot name the git dir of {repo}")
    digest = hashlib.sha256(git_dir.encode()).hexdigest()[:12]
    temp_dir = pathlib.Path(tempfile.gettempdir()).resolve()
    return temp_dir / f"base-run-{digest}"


def claim_folder(folder):
    """Make `folder` for this user alone, or return why it cannot be used: the temp folder is shared."""
    if not folder.is_symlink():
        folder.mkdir(mode=0o700, exist_ok=True)
    if folder.is_symlink():
        return f"{folder} is a symlink"
    if folder.lstat().st_uid != os.getuid():
        return f"{folder} belongs to another user"
    folder.chmod(0o700)
    return ""


def listed_worktrees(repo):
    listing = script_utils.git_output(repo, "worktree", "list", "--porcelain")
    if not listing:
        return []
    return [
        pathlib.Path(line[len(WORKTREE_LINE_PREFIX) :])
        for line in listing.splitlines()
        if line.startswith(WORKTREE_LINE_PREFIX)
    ]


def remove_worktree(repo, worktree):
    """`git worktree remove --force` then `prune`. A failure is reported on stderr with the path, never raised."""
    for args in (("worktree", "remove", "--force", str(worktree)), ("worktree", "prune")):
        try:
            finished = script_utils.run_git(repo, *args)
        except OSError as error:
            print(f"base failure run: {' '.join(args)} failed for {worktree}: {error}", file=sys.stderr)
            continue
        if finished.returncode != 0:
            print(
                f"base failure run: {' '.join(args)} failed for {worktree}: {finished.stderr.strip()}", file=sys.stderr
            )


def sweep_leftovers(repo, folder):
    """Remove the worktrees a killed run left under the owned folder, and their scratch logs."""
    owned = folder.resolve()
    for worktree in listed_worktrees(repo):
        if worktree.resolve().parent == owned:
            remove_worktree(repo, worktree)
    for log_file in folder.glob("*.log"):
        log_file.unlink(missing_ok=True)


def link_env_dirs(repo, worktree, dirs):
    for name in dirs:
        link = worktree / name
        if link.exists() or link.is_symlink():
            continue
        link.symlink_to(pathlib.Path(repo) / name)


def run_on_worktree(repo, worktree, base, command, env, timeout, run_fn):
    """The BaseResult of one run of `command` in `worktree`, its row not yet stored."""
    digest = env_digest(env)
    dirs = env_dirs(repo, command)
    link_env_dirs(repo, worktree, dirs)
    log_file = worktree.parent / f"{worktree.name}.log"
    try:
        result, _tail, details = run_fn(worktree, command, str(log_file), timeout, env=env, base=base, targeted=True)
        if result in NO_RESULT_RESULTS:
            ending = "timed out" if result == NOT_RUN_TIMEOUT else "was killed by a stop signal"
            return BaseResult(None, f"the base run of this command {ending}", result)
        output = log_file.read_text(errors="replace")
        blocks = check_output.failure_blocks(worktree, output, dirs)
        touched = [*details["changed"], *details["rewrote_edited"]]
        changed = worktree_snapshot.file_hashes(worktree, touched)
        created = sorted(details["created"])
    finally:
        log_file.unlink(missing_ok=True)
    row = {
        "run_id": uuid.uuid4().hex,
        "base": base,
        "command": command,
        "env_digest": digest,
        "blocks": blocks,
        "masked": True,
        "changed": changed,
        "created": created,
        "timed_out": False,
        "at": time.time(),
    }
    return BaseResult(row, "")


def base_blocks(repo, base, command, env, timeout, run_fn, *, why=""):
    """BaseResult(row, reason): the stored row of `command` on the base commit under the environment `env` (digest in
    `env_digest`), run once per base, command and environment digest when none exists. The row's `blocks` are
    check_output.failure_blocks of the run (None when its report cannot be compared), its `changed` the hash of each
    tracked file the run changed, None for a deleted one, and its `created` the sorted untracked files the run left in
    the worktree. With no row, `reason` says why: the git error, or how the run ended with no result, which
    `unfinished` then names. `run_fn` is review/full_check.run. `why` goes into the line printed before a new run."""
    lock_path = script_utils.required_git_path(repo, LOCK_GIT_PATH)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with file_lock.hold_exclusive(lock_path, timeout):
            return _recorded_or_run(repo, base, command, env, timeout, run_fn, why)
    except file_lock.LockTimeoutError as error:
        print(f"base failure run: {error}", file=sys.stderr)
        return BaseResult(None, "another base run of this checkout is still running", NOT_RUN_TIMEOUT)


def _recorded_or_run(repo, base, command, env, timeout, run_fn, why):
    path = store_path(repo)
    recorded = recorded_row(read_rows(path), base, command, env_digest(env))
    if recorded and (not uses_excluded_variable(command) or recorded["run_id"] in _OWN_RUN_IDS):
        return BaseResult(recorded, "")

    folder = owned_folder(repo)
    refusal = claim_folder(folder)
    if refusal:
        return BaseResult(None, f"no base run was made: {refusal}")
    sweep_leftovers(repo, folder)
    worktree = folder / uuid.uuid4().hex
    added = script_utils.run_git(repo, "worktree", "add", "--detach", str(worktree), base)
    if added.returncode != 0:
        problem = added.stderr.strip() or f"git worktree add exited {added.returncode}"
        return BaseResult(None, f"no base run was made: {problem}")

    print(f"base run: started `{command}` on {base[:8]}: {why}", flush=True)
    try:
        ran = run_on_worktree(repo, worktree, base, command, env, timeout, run_fn)
    finally:
        remove_worktree(repo, worktree)
    if ran.row:
        script_utils.append_jsonl(path, ran.row)
        _OWN_RUN_IDS.add(ran.row["run_id"])
    return ran
