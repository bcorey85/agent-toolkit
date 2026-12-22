"""The files one step of the targeted check leaves different, the copies that keep a put-back from losing an edit, and
the put-back. A wrong restore loses uncommitted work, so every doubt puts nothing back. The caller decides
whether the changes may be undone at all."""

import contextlib
import os
import pathlib
import sys
from typing import NamedTuple

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / "lib")]

import file_backup
import script_utils
import worktree_snapshot

EDIT_BACKUP_GIT_PATH = "full-check/edit-backup"


class StepChanges(NamedTuple):
    """`changed` maps each tracked or already dirty file the step left different to its hash as the step left it, None
    for a deleted one; `created` maps each new untracked file the same way."""

    changed: dict
    created: dict

    @property
    def paths(self):
        return sorted({*self.changed, *self.created})


class DirtyFiles(NamedTuple):
    """Every path that was dirty or untracked before a step, and the copies of those that could be saved."""

    paths: set
    backup: file_backup.Backup


def left_by_step(repo, details):
    """The StepChanges of a step that just ended. Take it before anything else runs, so a later edit shows up."""
    changed = [*details.get("changed", ()), *details.get("rewrote_edited", ())]
    changed_hashes = worktree_snapshot.file_hashes(repo, changed)
    created_hashes = worktree_snapshot.file_hashes(repo, details.get("created", ()))
    return StepChanges(changed_hashes, created_hashes)


def backup_folder(repo):
    return script_utils.required_git_path(repo, EDIT_BACKUP_GIT_PATH)


def save_dirty_files(repo, log, backup_dir):
    dirty = {path for path in worktree_snapshot.status_codes(repo) if (repo / path).resolve() != log}
    backup = file_backup.save_files(repo, dirty, backup_dir)
    return DirtyFiles(dirty, backup)


def copy_before_put_back(repo, paths, backup_dir):
    """Copy what each of `paths` holds now, and return those that exist and could not be copied."""
    backup = file_backup.save_files(repo, paths, backup_dir)
    present = {path for path in paths if os.path.lexists(repo / path)}
    return sorted(present - set(backup.saved))


def put_back(repo, changes, dirty_files):
    """Undo what the step did: a file that was dirty before it comes back from its saved copy, one that was deleted
    before it is removed again, a clean one comes from the index, and a created one is removed. Returns why not, or
    None. Nothing is put back when a file no longer holds what the step left, or a dirty one has no saved copy."""
    left = {**changes.changed, **changes.created}
    now = worktree_snapshot.file_hashes(repo, left)
    edited = sorted(path for path, digest in left.items() if now[path] != digest)
    if edited:
        return "edited after the command ran, nothing put back: " + "; ".join(edited)

    dirty_changed = sorted(set(changes.changed) & dirty_files.paths)
    made_again = sorted(set(dirty_changed) & set(dirty_files.backup.absent))
    held_before = sorted(set(dirty_changed) - set(made_again))
    unsaved = sorted(set(held_before) - set(dirty_files.backup.saved))
    if unsaved:
        return "no saved copy, nothing put back: " + "; ".join(unsaved)

    file_backup.restore_paths(dirty_files.backup, held_before)
    for path in made_again:
        (repo / path).unlink()
    clean_changed = sorted(set(changes.changed) - dirty_files.paths)
    worktree_snapshot.restore_from_index(repo, clean_changed)
    removed = worktree_snapshot.remove_created(repo, sorted(changes.created))
    not_removed = sorted(set(changes.created) - set(removed))
    if not_removed:
        return "could not remove: " + "; ".join(not_removed)
    return None


def settle_backup(dirty_files):
    """Delete the saved copies once every saved file holds what it held, else keep them and say where."""
    backup = dirty_files.backup
    try:
        differing = file_backup.saved_paths_that_differ(backup)
    except OSError as error:
        print(f"targeted check: cannot compare your edits with their copies: {error}")
        differing = backup.saved
    if differing:
        print(f"targeted check: kept your edits in {backup.backup_dir}")
        return

    file_backup.discard(backup)
    # The run's folder stays while another step's copies are in it.
    with contextlib.suppress(OSError):
        backup.backup_dir.parent.rmdir()


def name_left_backups(repo):
    folder = backup_folder(repo)
    if not folder.is_dir():
        return
    for left in sorted(folder.iterdir()):
        print(f"targeted check: an earlier run kept your edits in {left}")
