"""Whether a run of a test command on the base commit would use the branch's own code or packages. A base failure
excuses nothing then. Also the ignored folders, untracked links and installed packages a second worktree of the
checkout needs."""

import json
import os
import pathlib
import shutil
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / "lib")]

import check_scope
import coder_gate_commands
import docker_command
import editable_installs
import launched_command
import package_scripts
import script_core
import script_utils
import source_paths

# Linked into a comparison worktree, never copied.
PACKAGES_FOLDER = "node_modules"
ENVIRONMENT_FOLDERS = source_paths.ENVIRONMENT_FOLDERS
# Folders of `node_modules`: `.bin` is linked entry by entry, as the `@scope` folders are; `.pnpm` is linked whole.
PROGRAMS_FOLDER = ".bin"
PNPM_STORE = ".pnpm"
CACHE_FOLDER = "__pycache__"
TEST_CONFIG_NAMES = frozenset({"pytest.ini", "tox.ini", "setup.cfg", "pyproject.toml", "conftest.py"})
RUNNER_CONFIG_PREFIXES = ("vitest.config.", "vite.config.", "jest.config.")


def comparison_problem(repo, base, command, env):
    """Why `command` cannot be compared with the base commit, or "". A git failure raises ValueError."""
    repo = pathlib.Path(repo).resolve()
    if _runs_in_container(command):
        return "the command runs in a container, so a base run could test the checkout"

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


def _runs_in_container(command):
    for words in check_scope.simple_command_words(command) or []:
        # check_scope.step_words_after_wrappers would peel the container call off.
        unwrapped = launched_command.command_after_wrappers(words, peel_containers=False)
        if docker_command.is_container_call(unwrapped):
            return True
    return False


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


def changed_test_setup(repo, base):
    """The test scripts and runner config files that the work tree changed against `base`. It informs: it refuses
    nothing."""
    repo = pathlib.Path(repo).resolve()
    changed = _changed_paths(repo, base)
    manifests = [path for path in changed if pathlib.PurePosixPath(path).name == package_scripts.MANIFEST_NAME]
    names = []
    if any(_scripts_differ(repo, base, path) for path in manifests):
        names.append(f"{package_scripts.MANIFEST_NAME} scripts")
    names.extend(path for path in changed if _is_test_config(path))
    return names


def _scripts_differ(repo, base, path):
    before = script_utils.git_output(repo, "show", f"{base}:{path}")
    manifest = repo / path
    after = manifest.read_text(encoding="utf-8", errors="replace") if manifest.is_file() else None
    return _scripts_of(path, before) != _scripts_of(path, after)


def _scripts_of(path, text):
    """The `scripts` of a package.json text; the whole text when it is no JSON object, so any change to it shows."""
    if text is None:
        return {}
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as error:
        print(f"base environment: {path} is not JSON, compared as text: {error}", file=sys.stderr)
        return text
    return payload.get("scripts", {}) if isinstance(payload, dict) else text


def _is_test_config(path):
    name = pathlib.PurePosixPath(path).name
    return name in TEST_CONFIG_NAMES or name.startswith(RUNNER_CONFIG_PREFIXES)


def _changed_paths(repo, base):
    """The paths that differ between `base` and the work tree, untracked ones included, sorted."""
    changed = script_core.work_tree_changed_paths(repo, base)
    if changed is None:
        raise ValueError(f"git cannot list the changes of {repo} against {base}")
    return changed


def _changed_dependencies(repo, base):
    """The changed paths, untracked ones included, that can give the work tree other packages than the base."""
    changed = _changed_paths(repo, base)
    tracked = script_utils.git_output(repo, "ls-files", "-z")
    if tracked is None:
        raise ValueError(f"git cannot list the files of {repo}")

    tracked_names = {pathlib.PurePosixPath(path).name for path in tracked.split("\0")}
    tracks_lockfile = not source_paths.LOCKFILE_NAMES.isdisjoint(tracked_names)
    return [path for path in changed if _changes_packages(path, tracks_lockfile)]


def _changes_packages(path, tracks_lockfile):
    pure = pathlib.PurePosixPath(path)
    if pure.name in source_paths.LOCKFILE_NAMES or source_paths.is_requirements_file(pure.name):
        return True
    if source_paths.is_in_requirements_folder(path):
        return True
    return not tracks_lockfile and source_paths.is_unlocked_dependency_file(path)


def _checkout_word(repo, command):
    """The first word of the command that names the checkout by an absolute path, outside its environment folders."""
    # Not peeled: peeling drops `NAME=value` words and wrapper options, which can point the run at the checkout.
    for words in check_scope.simple_command_words(command) or []:
        for word in words:
            value = word if os.path.isabs(word) else word.partition("=")[2]
            for entry in value.split(os.pathsep):
                if not os.path.isabs(entry):
                    continue
                target = pathlib.Path(entry).resolve()
                if target.is_relative_to(repo) and ENVIRONMENT_FOLDERS.isdisjoint(target.relative_to(repo).parts):
                    return word
    return ""
