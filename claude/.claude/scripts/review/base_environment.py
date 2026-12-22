"""Whether a run of a test command on the base commit would use the branch's own code or packages. A base failure
excuses nothing then. Also the ignored folders and untracked links a second worktree of the checkout needs."""

import os
import pathlib
import shutil
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / "lib")]

import check_scope
import coder_gate_commands
import editable_installs
import script_core
import script_utils
import source_paths

# Linked into a comparison worktree, never copied.
ENVIRONMENT_FOLDERS = frozenset({".venv", "venv", "node_modules"})
CACHE_FOLDER = "__pycache__"


def comparison_problem(repo, base, command, env):
    """Why `command` cannot be compared with the base commit, or "". A git failure raises ValueError."""
    repo = pathlib.Path(repo).resolve()
    leak = checkout_leak(repo, command, env)
    if leak:
        return f"{leak} imports the checkout's code"

    changed = _changed_dependencies(repo, base)
    if changed:
        names = ", ".join(f"`{path}`" for path in changed)
        return (
            f"the branch changed {names}, so a base run would not use the base's packages; "
            "a person has to decide whether this failure is old"
        )

    word = _checkout_word(repo, command)
    if word:
        return f"the command names {word}, inside the checkout, so a base run would test the checkout"
    return ""


def checkout_leak(repo, command, env):
    """What would make the base run import the checkout's code, or "": an absolute PYTHONPATH or NODE_PATH entry, or an
    editable install in the linked environment folders or in the environment of a program the command starts."""
    for name in ("PYTHONPATH", "NODE_PATH"):
        for entry in env.get(name, "").split(os.pathsep):
            # A relative entry resolves in the worktree.
            if os.path.isabs(entry) and pathlib.Path(entry).resolve().is_relative_to(repo):
                return f"the {name} entry {entry}"

    folder = pathlib.Path(coder_gate_commands.command_directory(command, str(repo)))
    environments = [
        repo / entry
        for entry in [*ignored_folders(repo), *named_links(repo, command)]
        if pathlib.PurePosixPath(entry).name in ENVIRONMENT_FOLDERS
    ]
    for words in check_scope.step_words_after_wrappers(command):
        program = words[0] if words else ""
        found = str(folder / program) if "/" in program else shutil.which(program, path=env.get("PATH"))
        if found:
            # Not resolved: a virtual environment's python is a link to the system one.
            environments.append(pathlib.Path(found).parent.parent)
    return editable_installs.checkout_import(repo, environments)


def ignored_folders(repo):
    entries = _listed_paths(repo, "--ignored", "--directory")
    return [entry for entry in entries if (repo / entry).is_dir() and pathlib.PurePosixPath(entry).name != CACHE_FOLDER]


def named_links(repo, command):
    """The untracked symlinks a word of the command names or goes through."""
    words = [word for step in check_scope.step_words_after_wrappers(command) for word in step]
    links = [entry for entry in _listed_paths(repo) if (repo / entry).is_symlink()]
    return [link for link in links if any(word == link or word.startswith(f"{link}/") for word in words)]


def _listed_paths(repo, *arguments):
    finished = script_utils.run_git(repo, "ls-files", "-z", "--others", "--exclude-standard", *arguments)
    if finished.returncode != 0:
        raise ValueError(f"git ls-files failed in {repo}: {finished.stderr.strip()}")
    return [entry.rstrip("/") for entry in finished.stdout.split("\0") if entry]


def _changed_dependencies(repo, base):
    """The changed paths, untracked ones included, that can give the work tree other packages than the base."""
    changed = script_core.diff_paths(repo, "--end-of-options", base, "--")
    untracked = script_core.untracked_paths(repo)
    tracked = script_utils.git_output(repo, "ls-files", "-z")
    if changed is None or untracked is None or tracked is None:
        raise ValueError(f"git cannot list the changes of {repo} against {base}")

    tracked_names = {pathlib.PurePosixPath(path).name for path in tracked.split("\0")}
    tracks_lockfile = not source_paths.LOCKFILE_NAMES.isdisjoint(tracked_names)
    return sorted(path for path in {*changed, *untracked} if _changes_packages(path, tracks_lockfile))


def _changes_packages(path, tracks_lockfile):
    pure = pathlib.PurePosixPath(path)
    if pure.name in source_paths.LOCKFILE_NAMES or source_paths.is_requirements_file(pure.name):
        return True
    if pure.parent.name == "requirements":
        return True
    return not tracks_lockfile and source_paths.is_unlocked_dependency_file(path)


def _checkout_word(repo, command):
    """The first word of the command that names the checkout by an absolute path, outside its environment folders."""
    for words in check_scope.step_words_after_wrappers(command):
        for word in words:
            value = word.partition("=")[2] if word.startswith("-") else word
            if not os.path.isabs(value):
                continue
            target = pathlib.Path(value).resolve()
            if target.is_relative_to(repo) and ENVIRONMENT_FOLDERS.isdisjoint(target.relative_to(repo).parts):
                return word
    return ""
