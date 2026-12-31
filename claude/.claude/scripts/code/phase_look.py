#!/usr/bin/env python3
"""phase_look.py: the folder for the reader that holds one built phase to the breakdown page.

Usage: phase_look.py lay PLAN_FOLDER
       phase_look.py done

Run it from the repo that is being built, before the phase is committed: the phase is what the work tree changes
against HEAD, untracked files included.

lay writes `phase-look/` in the git folder and prints its path. It holds a copy of PLAN_FOLDER's breakdown.md,
of its breakdown-notes.md when there is one, and `repo`, a repo of its own with two commits: `main` is HEAD with the
phase's tests, docs, migrations and generated files already in it, `phase` is the whole work tree. So
`git diff main...phase` shows app code alone. With no app code changed it prints `nothing to look at`, which the phase's
stop has to say, and writes nothing.

done removes the folder. Exit 1 with a message on stderr when a step cannot go on, exit 2 on wrong arguments."""

import pathlib
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "lib"))
import script_utils
import source_paths
import worktree_snapshot
from plan_file_names import BREAKDOWN_FILE_NAME, BREAKDOWN_NOTES_FILE_NAME

LOOK_FOLDER = "phase-look"


class LookError(RuntimeError):
    """A step that cannot go on; the message says why."""


def git_answer(repo, *words):
    return script_utils.run_or_raise(["git", "-C", str(repo), *words], LookError, check=True).stdout.strip()


def look_folder(repo):
    folder = script_utils.git_path(repo, LOOK_FOLDER)
    if folder is None:
        raise LookError(f"{repo} is not in a git repo")
    return folder


def is_app_code(path):
    is_other = source_paths.is_doc_path(path) or source_paths.is_migration_path(path)
    return source_paths.is_counted_source(path) and not is_other


def changed_paths(repo, base, work):
    listed = git_answer(repo, "diff-tree", "-r", "-z", "--no-renames", "--name-only", base, work)
    return [path for path in listed.split("\0") if path]


def new_look_repo(repo, folder):
    """An empty repo in `folder` that reads the objects of `repo`."""
    look_repo = folder / "repo"
    git_answer(repo, "init", "-q", "-b", "main", str(look_repo))
    objects = pathlib.Path(git_answer(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")) / "objects"
    script_utils.write_text_atomically(look_repo / ".git/objects/info/alternates", f"{objects}\n")
    return look_repo


def take_from_work(look_repo, work, path):
    """Put the index entry of `path` as the tree `work` has it, or remove it when that tree has none."""
    entry = git_answer(look_repo, "ls-tree", work, "--", f":(literal){path}")
    if not entry:
        git_answer(look_repo, "update-index", "--force-remove", "--", path)
        return
    mode, _, blob = entry.split("\t")[0].split()
    git_answer(look_repo, "update-index", "--add", "--cacheinfo", f"{mode},{blob},{path}")


def commit_tree(look_repo, tree, *parents):
    author = ["-c", "user.name=phase-look", "-c", "user.email=phase-look@localhost"]
    parent_options = [word for parent in parents for word in ("-p", parent)]
    return git_answer(look_repo, *author, "commit-tree", tree, *parent_options, "-m", "phase look")


def lay(repo, plan_folder):
    page = plan_folder / BREAKDOWN_FILE_NAME
    if not page.is_file():
        raise LookError(f"{page} is missing: a phase without a breakdown page gets no look")

    base = git_answer(repo, "rev-parse", "HEAD^{tree}")
    work = worktree_snapshot.work_tree_tree(repo)
    changed = changed_paths(repo, base, work)
    if not any(is_app_code(path) for path in changed):
        print("nothing to look at: no app code differs from HEAD. Say in the stop: no look at this phase")
        return

    folder = look_folder(repo)
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    shutil.copy(page, folder / page.name)
    notes = plan_folder / BREAKDOWN_NOTES_FILE_NAME
    if notes.is_file():
        shutil.copy(notes, folder / notes.name)
    look_repo = new_look_repo(repo, folder)

    git_answer(look_repo, "read-tree", base)
    for path in changed:
        if not is_app_code(path):
            take_from_work(look_repo, work, path)
    before_tree = git_answer(look_repo, "write-tree")
    before = commit_tree(look_repo, before_tree)
    after = commit_tree(look_repo, work, before)
    git_answer(look_repo, "update-ref", "refs/heads/main", before)
    git_answer(look_repo, "update-ref", "refs/heads/phase", after)
    git_answer(look_repo, "symbolic-ref", "HEAD", "refs/heads/phase")
    git_answer(look_repo, "reset", "-q", "--hard")
    print(folder)


def main(argv):
    repo = pathlib.Path.cwd()
    if len(argv) == 3 and argv[1] == "lay":
        lay(repo, pathlib.Path(argv[2]))
        return 0
    if argv[1:] == ["done"]:
        shutil.rmtree(look_folder(repo), ignore_errors=True)
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except (LookError, worktree_snapshot.WorkTreeTreeError, OSError) as error:
        sys.exit(f"phase_look: {error}")
