"""What a second worktree of the checkout is given so that a test command runs in it: links to the installed packages,
the environment folders and the folders the command names, and copies of the other ignored files. Those are never
linked, so that a run cannot write them in the checkout."""

import errno
import hashlib
import json
import os
import pathlib
import shutil
import stat
import sys
from typing import NamedTuple

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / "lib")]

import check_scope
import script_utils
import source_paths

# Linked into a comparison worktree, never copied.
PACKAGES_FOLDER = "node_modules"
# Folders of `node_modules`: `.bin` is linked entry by entry, as the `@scope` folders are; `.pnpm` is linked whole.
PROGRAMS_FOLDER = ".bin"
PNPM_STORE = ".pnpm"
CACHE_FOLDERS = frozenset({"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"})
# Above this, no ignored file is copied and nothing is compared.
IGNORED_COPY_LIMIT_BYTES = 1024**3


class IgnoredPaths(NamedTuple):
    folders: list
    files: list


class IgnoredFile(NamedTuple):
    path: str
    size: int
    mtime_ns: int


class IgnoredCopy(NamedTuple):
    """The folders to make and the files to copy, relative to the checkout. Both lists are partial when `size` is over
    the limit, since counting stops there."""

    folders: list
    files: list
    size: int

    @property
    def refusal(self):
        """Why nothing may be copied, or ""."""
        if self.size <= IGNORED_COPY_LIMIT_BYTES:
            return ""
        counted = self.size / 1024**3
        return f"the ignored files are over the 1 GB copy limit ({counted:.1f} GB counted), so none is copied"

    @property
    def digest(self):
        """Another path, size or modification time gives another digest."""
        files = json.dumps(sorted(self.files))
        return hashlib.sha256(files.encode()).hexdigest()


def is_environment_folder(entry):
    return pathlib.PurePosixPath(entry).name in source_paths.ENVIRONMENT_FOLDERS


def ignored_paths(repo):
    """The ignored folders, cache folders left out, and the ignored files and links to files; a dangling link is
    neither."""
    folders, files = [], []
    for entry in _listed_paths(repo, "--ignored", "--directory"):
        source = repo / entry
        if source.is_file():
            files.append(entry)
        elif source.is_dir() and source.name not in CACHE_FOLDERS:
            folders.append(entry)
    return IgnoredPaths(folders, files)


def ignored_folders(repo):
    return ignored_paths(repo).folders


def survey_ignored(repo, linked=()):
    """The IgnoredCopy of the checkout: its ignored files with links followed. Left out: environment folders, caches and
    the `linked` entries. An unreadable file or folder raises OSError."""
    repo = pathlib.Path(repo).resolve()
    paths = ignored_paths(repo)
    folders, files, size = [], [], 0
    for entry in [*paths.folders, *paths.files]:
        if entry in linked or is_environment_folder(entry):
            continue
        for found, status in _walk_followed(repo, entry):
            if stat.S_ISDIR(status.st_mode):
                folders.append(found)
                continue
            files.append(IgnoredFile(found, status.st_size, status.st_mtime_ns))
            size += status.st_size
            if size > IGNORED_COPY_LIMIT_BYTES:
                return IgnoredCopy(folders, files, size)
    return IgnoredCopy(folders, files, size)


def _walk_followed(repo, entry):
    """(relative path, stat) of each folder and file at and under `entry`, links followed. Left out: caches, dangling
    links, sockets and pipes, and a link that leads back to a folder the walk is in."""
    pending = [(entry, (repo,))]
    while pending:
        relative, above = pending.pop()
        source = repo / relative
        try:
            status = source.stat()
        except OSError as error:
            # A dangling link, or one that leads to itself, has nothing to copy.
            if error.errno in (errno.ENOENT, errno.ELOOP):
                continue
            raise
        if stat.S_ISREG(status.st_mode):
            yield relative, status
        if not stat.S_ISDIR(status.st_mode):
            continue

        real = pathlib.Path(os.path.realpath(source))
        if any(folder.is_relative_to(real) for folder in above):
            continue
        yield relative, status
        for name in os.listdir(source):
            if name not in CACHE_FOLDERS:
                pending.append((f"{relative}/{name}", (*above, real)))


def copy_ignored(repo, worktree, ignored):
    """Copy the files of the IgnoredCopy `ignored` that `worktree` lacks."""
    repo = pathlib.Path(repo).resolve()
    for folder in ignored.folders:
        (worktree / folder).mkdir(parents=True, exist_ok=True)
    for file in ignored.files:
        target = worktree / file.path
        if target.exists() or target.is_symlink():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(repo / file.path, target)


def fill_worktree(repo, worktree, ignored, links):
    """Give `worktree` the checkout's environment folders and untracked `links` as links, and a copy of `ignored`."""
    repo = pathlib.Path(repo).resolve()
    folders = ignored_folders(repo)
    environments = [entry for entry in folders if is_environment_folder(entry)]
    for entry in [*environments, *links]:
        target = worktree / entry
        if target.exists() or target.is_symlink():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        source = repo / entry
        target.symlink_to(source.resolve())
    copy_ignored(repo, worktree, ignored)


def named_links(repo, command):
    """The untracked symlinks a word of the command names or goes through."""
    words = [word for step in check_scope.step_words_after_wrappers(command) for word in step]
    links = [entry for entry in _listed_paths(repo) if (repo / entry).is_symlink()]
    return [link for link in links if any(word == link or word.startswith(f"{link}/") for word in words)]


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


def link_env_dirs(repo, worktree, dirs):
    # A relative target would resolve inside the worktree, to the link itself.
    checkout = pathlib.Path(repo).resolve()
    for name in dirs:
        link = worktree / name
        if link.exists() or link.is_symlink():
            continue
        link.symlink_to(checkout / name)


def link_packages(repo, worktree):
    """Give `worktree` each `node_modules` of the checkout as a real folder of links, so that a workspace package
    resolves to the worktree's own copy of it. No build output is copied."""
    repo = pathlib.Path(repo).resolve()
    untracked_links = [entry for entry in _listed_paths(repo) if (repo / entry).is_symlink()]
    for entry in sorted({*ignored_folders(repo), *untracked_links}):
        source = repo / entry
        target = worktree / entry
        if source.name != PACKAGES_FOLDER or not source.is_dir() or not target.parent.is_dir():
            continue

        target.mkdir(exist_ok=True)
        for package in source.iterdir():
            if package.name == PROGRAMS_FOLDER or package.name.startswith("@"):
                folder = target / package.name
                folder.mkdir(exist_ok=True)
                for child in package.iterdir():
                    _link_package(repo, worktree, child, folder / child.name)
            elif package.name == PNPM_STORE or not package.name.startswith("."):
                _link_package(repo, worktree, package, target / package.name)


def _link_package(repo, worktree, package, link):
    if link.exists() or link.is_symlink():
        return

    resolved = package.resolve()
    if resolved.is_relative_to(repo):
        relative = resolved.relative_to(repo)
        # The repo's own code, such as a workspace package: the worktree's copy, even when it lacks one.
        if PACKAGES_FOLDER not in relative.parts:
            package = worktree / relative
    link.symlink_to(package)


def _listed_paths(repo, *arguments):
    finished = script_utils.run_git(repo, "ls-files", "-z", "--others", "--exclude-standard", *arguments)
    if finished.returncode != 0:
        raise ValueError(f"git ls-files failed in {repo}: {finished.stderr.strip()}")
    return [entry.rstrip("/") for entry in finished.stdout.split("\0") if entry]
