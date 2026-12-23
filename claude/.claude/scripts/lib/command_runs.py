"""The record of gate commands that finished, so one that passed is not run again on the same tree. One row per run in
`full-check/command-runs.jsonl` of the git dir, its output in `full-check/command-runs/<run_id>.log`.

A row is matched on the folder, the command text, HEAD, the tree with the notes paths and the plan left out, and the
environment digest (lib/gate_env.py), and lives for gate_env.MAX_GATE_AGE_SECONDS. A hand-back gate row also matches an
environment that differs only as gate_env.names_differing_from_hand_back allows. A run whose working tree differs after
it from before it leaves no row."""

import json
import pathlib
import re
import sys
import time
import uuid
from typing import NamedTuple

import failure_report
import file_lock
import full_check_receipt
import gate_env
import notes_paths
import process_group
import script_utils
import worktree_snapshot

HAND_BACK_GATE = "hand-back gate"
TARGETED_CHECK = "targeted check"
STORE_GIT_PATH = "full-check/command-runs.jsonl"
LOG_FOLDER_GIT_PATH = "full-check/command-runs"
LOCK_GIT_PATH = "full-check/command-runs.lock"
LOCK_SECONDS = 30
# `docs` as a whole folder name in a command text.
DOCS_FOLDER_NAME = re.compile(r"(?<![\w.-])docs(?![\w.-])")
ROW_TYPES = {
    "run_id": str,
    "source": str,
    "command": str,
    "cwd": str,
    "head": str,
    "tree": str,
    "env_digest": str,
    "env": dict,
    "exit": int,
    "changed": dict,
    "created": list,
    "at": (int, float),
}


class CommandState(NamedTuple):
    """A command and where it is about to run. `tree` is what rows are matched on; `checked_tree` is the whole tree
    before the run, the `log` left out."""

    repo: pathlib.Path
    command: str
    plan: str | None
    env: dict
    log: str | None
    cwd: str
    head: str | None
    tree: str | None
    checked_tree: str | None


class FinishedRun(NamedTuple):
    exit_code: int | None
    output: str
    changed: dict
    created: list


class RecordedRun(NamedTuple):
    row: dict
    output: str


class Lookup(NamedTuple):
    """`run` is the row to reuse, or None. `env_differs` names the variables when only the environment blocks reuse."""

    run: RecordedRun | None
    env_differs: list


def state_before(repo, command, env, plan, log=None):
    repo = pathlib.Path(repo).resolve()
    notes_base = full_check_receipt.notes_base(repo)
    plan_path = full_check_receipt.targeted_plan_path(repo, plan)
    return CommandState(
        repo=repo,
        command=command,
        plan=plan,
        env=env,
        log=log,
        cwd=str(repo),
        head=full_check_receipt.current_head(repo),
        tree=full_check_receipt.notes_free_tree(repo, notes_base, log, plan=plan_path),
        checked_tree=full_check_receipt.current_tree(repo, log),
    )


def finished_run(repo, exit_code, output, changed_paths, created):
    """The result of a run. Call it before any changed file is put back: `changed` holds each file's hash as the run
    left it, None for a deleted one."""
    root = script_utils.repo_root(repo)
    changed = {}
    if root is not None:
        changed = worktree_snapshot.file_hashes(root, changed_paths)
    return FinishedRun(exit_code, output, changed, sorted(created))


def record_finished_run(source, state, finished):
    """Write the row of a finished run. Fails open: a row that cannot be written is reported on stderr and never changes
    a hand-back or a check result."""
    if not _is_recordable(state, finished):
        return

    row = {
        "run_id": uuid.uuid4().hex,
        "source": source,
        "command": state.command,
        "cwd": state.cwd,
        "head": state.head,
        "tree": state.tree,
        "env_digest": gate_env.env_digest(state.env),
        "env": gate_env.env_hashes(state.env),
        "exit": finished.exit_code,
        "changed": finished.changed,
        "created": finished.created,
        "at": time.time(),
    }
    try:
        _store_row(state.repo, row, finished.output)
    except (OSError, ValueError) as error:
        print(f"command runs: the run of {state.command!r} was not recorded: {error}", file=sys.stderr)


def find_reusable_run(state):
    """The newest row of this command on this tree and environment. Its exit code and file changes are the caller's to
    judge."""
    nothing = Lookup(None, [])
    if not state.head or not state.tree or _reads_beyond_the_key(state):
        return nothing

    path = script_utils.git_path(state.repo, STORE_GIT_PATH)
    if path is None:
        return nothing

    try:
        rows, torn = _read_rows(path)
    except OSError as error:
        print(f"command runs: cannot read {path}: {error}", file=sys.stderr)
        return nothing

    if torn:
        return nothing

    key = {"cwd": state.cwd, "command": state.command, "head": state.head, "tree": state.tree}
    same_place = [row for row in rows if all(row.get(name) == value for name, value in key.items())]
    digest = gate_env.env_digest(state.env)
    same_environment = [row for row in same_place if _had_same_environment(row, state, digest)]
    if same_environment:
        return Lookup(_recorded_run(state.repo, same_environment[-1]), [])
    if not same_place:
        return nothing

    other = _recorded_run(state.repo, same_place[-1])
    if other is None:
        return nothing
    differs = _differing_names(other.row, state.env)
    return Lookup(None, differs)


def _had_same_environment(row, state, digest):
    if row.get("env_digest") == digest:
        return True
    if row.get("source") != HAND_BACK_GATE or not isinstance(row.get("env"), dict):
        return False
    if gate_env.uses_harness_difference(state.command):
        return False
    return not gate_env.names_differing_from_hand_back(row["env"], state.env)


def _differing_names(row, env):
    if row["source"] == HAND_BACK_GATE:
        return gate_env.names_differing_from_hand_back(row["env"], env)

    current_hashes = gate_env.env_hashes(env)
    return gate_env.differing_env_names(row["env"], current_hashes)


def _reads_beyond_the_key(state):
    """Whether the command's text uses something a row's key leaves out: an ignored variable, the plan, a notes path or
    a docs folder."""
    command = state.command
    if gate_env.uses_excluded_variable(command) or DOCS_FOLDER_NAME.search(command):
        return True

    entries, _errors = notes_paths.committed_notes_list(state.repo)
    left_out = [entry.rstrip("/") for entry in entries]
    if state.plan:
        left_out.append(pathlib.Path(state.plan).name)
    return any(name in command for name in left_out)


def _is_recordable(state, finished):
    code = finished.exit_code
    if code is None or process_group.is_stop_exit(code):
        return False
    if not state.head or not state.tree or not state.checked_tree:
        return False
    if full_check_receipt.current_tree(state.repo, state.log) != state.checked_tree:
        return False
    return code == 0 or failure_report.read_unittest(state.repo, finished.output).blocks is not None


def _recorded_run(repo, row):
    """The row with its output, or None when it is incomplete, too old or has lost its log."""
    if not all(isinstance(row.get(name), expected) for name, expected in ROW_TYPES.items()):
        return None
    if time.time() - row["at"] > gate_env.MAX_GATE_AGE_SECONDS:
        return None

    folder = script_utils.git_path(repo, LOG_FOLDER_GIT_PATH)
    if folder is None:
        return None
    log_file = folder / f"{row['run_id']}.log"
    try:
        output = log_file.read_text(encoding="utf-8", errors="replace")
    except OSError as error:
        print(f"command runs: cannot read {log_file}: {error}", file=sys.stderr)
        return None
    return RecordedRun(row, output)


def _read_rows(path):
    """(rows, oldest first; whether a torn line was skipped)."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return [], False

    rows = []
    torn = False
    for number, line in enumerate(text.splitlines(), 1):
        try:
            row = json.loads(line)
        except json.JSONDecodeError as error:
            print(f"command runs: {path}:{number}: torn row skipped: {error}", file=sys.stderr)
            torn = True
            continue
        if not isinstance(row, dict):
            print(f"command runs: {path}:{number}: row is not an object, skipped", file=sys.stderr)
            torn = True
            continue
        rows.append(row)
    return rows, torn


def _store_row(repo, row, output):
    path = script_utils.required_git_path(repo, STORE_GIT_PATH)
    folder = script_utils.required_git_path(repo, LOG_FOLDER_GIT_PATH)
    lock_path = script_utils.required_git_path(repo, LOCK_GIT_PATH)

    folder.mkdir(parents=True, exist_ok=True)
    with file_lock.hold_exclusive(lock_path, LOCK_SECONDS):
        cutoff = time.time() - gate_env.MAX_GATE_AGE_SECONDS
        rows, _torn = _read_rows(path)
        kept = [old for old in rows if isinstance(old.get("at"), (int, float)) and old["at"] >= cutoff]
        for log_file in folder.glob("*.log"):
            if log_file.stat().st_mtime < cutoff:
                log_file.unlink()
        script_utils.write_text_atomically(folder / f"{row['run_id']}.log", output)
        lines = [json.dumps(kept_row) + "\n" for kept_row in [*kept, row]]
        script_utils.write_text_atomically(path, "".join(lines))
