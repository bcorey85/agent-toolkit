"""The record of gate commands that finished, so one that passed is not run again on the same tree. One row per run in
`full-check/command-runs.jsonl` of the git dir, its output in `full-check/command-runs/<run_id>.log`.

A row is matched on the folder, the command text, HEAD, the tree with the notes paths and the plan left out, and the
environment digest (lib/gate_env.py), and lives for gate_env.MAX_GATE_AGE_SECONDS. A run whose working tree differs
after it from before it leaves no row."""

import json
import pathlib
import sys
import time
import uuid
from typing import NamedTuple

import failure_report
import file_lock
import full_check_receipt
import gate_env
import process_group
import script_utils
import worktree_snapshot

HAND_BACK_GATE = "hand-back gate"
STORE_GIT_PATH = "full-check/command-runs.jsonl"
LOG_FOLDER_GIT_PATH = "full-check/command-runs"
LOCK_GIT_PATH = "full-check/command-runs.lock"
LOCK_SECONDS = 30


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
        tree=full_check_receipt.log_and_notes_free_fingerprint(repo, notes_base, log, plan=plan_path),
        checked_tree=full_check_receipt.current_fingerprint(repo, log),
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


def _is_recordable(state, finished):
    code = finished.exit_code
    if code is None or process_group.is_stop_exit(code):
        return False
    if not state.head or not state.tree or not state.checked_tree:
        return False
    if full_check_receipt.current_fingerprint(state.repo, state.log) != state.checked_tree:
        return False
    return code == 0 or failure_report.read_unittest(state.repo, finished.output).blocks is not None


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
