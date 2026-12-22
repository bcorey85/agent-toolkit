"""The record of the targeted check that `code_wait.py check` runs in the background: what it was started for, whether
it still runs, and what moved in the work tree since its start. The record, the check's output and its exit status sit
in the run folder."""

import json
import os
import pathlib
from typing import NamedTuple

import notes_paths
import process_group
import script_utils
import worktree_snapshot
from code_run_names import WAIT_SCRIPT

RECORD_FILE = "check-run.json"
OUTPUT_FILE = "check-run.out"
EXIT_FILE = "check-run-exit.json"


class CheckRun(NamedTuple):
    watcher_pid: int
    check_pid: int | None
    base: str
    plan: str | None
    phase: str | None
    head: str | None
    snapshot: dict
    log: str
    started_at: str

    @property
    def identity(self):
        return self.base, self.plan, self.phase


class TreeMoves(NamedTuple):
    """Paths by what happened to them since the start: `edited` existed then and holds other content, `missing`
    existed then and is gone, `new` did not exist then."""

    edited: list
    missing: list
    new: list


def start_state(repo):
    """(HEAD's commit, the JSON form of the work tree snapshot), to be taken before the check starts."""
    head = script_utils.head_commit(repo)
    snapshot = worktree_snapshot.take(repo)
    return head, {**snapshot, "root": str(snapshot["root"])}


def record_run(folder, run):
    script_utils.write_text_atomically(folder / RECORD_FILE, json.dumps(run._asdict()) + "\n")


def recorded_run(folder):
    """The CheckRun last recorded in `folder`, None when no check was recorded there."""
    record_file = folder / RECORD_FILE
    if not record_file.is_file():
        return None
    return CheckRun(**json.loads(record_file.read_text(encoding="utf-8")))


def is_live(folder, run):
    """Whether the check still runs. A reused pid runs no code_wait.py. Raises ProcessQueryError when `ps` fails."""
    if (folder / EXIT_FILE).exists() or not process_group.pid_is_alive(run.watcher_pid):
        return False
    return WAIT_SCRIPT in process_group.command_line(run.watcher_pid)


def tree_moves(run):
    """The TreeMoves since the check started. The plan, the log and the notes paths are left out, as the phase tick
    leaves them out."""
    root = pathlib.Path(run.snapshot["root"])
    hashes = run.snapshot["hashes"]
    changed, rewrote_edited, created = worktree_snapshot.changes_since({**run.snapshot, "root": root})
    notes_entries, _errors = notes_paths.committed_notes_list(root)

    def counts(path):
        if str(root / path) in (run.plan, run.log):
            return False
        return not notes_paths.is_notes_path(path, notes_entries)

    touched = [path for path in changed + rewrote_edited if counts(path)]
    missing = [path for path in touched if not os.path.lexists(root / path)]
    present = [path for path in touched if path not in missing]
    # A None hash marks a file that was already gone at the start.
    recreated = [path for path in present if path in hashes and hashes[path] is None]
    edited = [path for path in present if path not in recreated]
    new = recreated + [path for path in created if counts(path)]
    return TreeMoves(edited, missing, new)


def code_moved(run, moves):
    """Whether HEAD moved, or a file that existed at the start holds other content. Missing and new files never count:
    the running suite makes them itself."""
    head = script_utils.head_commit(run.snapshot["root"])
    return head != run.head or bool(moves.edited)
