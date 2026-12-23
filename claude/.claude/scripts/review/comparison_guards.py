"""Whether a run of a test command on the base commit can stand for the base: not when it would use the branch's code or
packages. A failure is also not compared when the command stops at its first failure or the repo has a submodule. Also
the test setup the branch changed."""

import json
import os
import pathlib
import shutil
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent / folder) for folder in (".", "../lib")]

import base_environment
import check_runners
import check_scope
import coder_gate_commands
import docker_command
import editable_installs
import git_raw_diff
import launched_command
import package_scripts
import script_core
import script_utils
import source_paths

TEST_CONFIG_NAMES = frozenset({"pytest.ini", "tox.ini", "setup.cfg", "pyproject.toml", "conftest.py"})
RUNNER_CONFIG_PREFIXES = ("vitest.config.", "vite.config.", "jest.config.")


def failure_comparison_problem(repo, base, command, env):
    """Why a failure of `command` cannot be compared with the base commit, or "": what `comparison_problem` refuses, and
    what keeps the failures of the two runs from being read alike. A git failure raises ValueError."""
    steps = check_scope.step_words_after_wrappers(command)
    if any(check_runners.stops_at_first_failure(words) for words in steps):
        return "the command stops at the first failure, so later tests may not have run"

    problem = comparison_problem(repo, base, command, env)
    if problem:
        return problem

    submodules = _submodules(repo, base)
    if submodules:
        names = ", ".join(f"`{path}`" for path in submodules)
        return f"the repo has the submodule {names}, which a comparison worktree does not get"
    return ""


def comparison_problem(repo, base, command, env):
    """Why no run of `command` on the base commit can stand for the base, or "". A git failure raises ValueError."""
    repo = pathlib.Path(repo).resolve()
    if _runs_in_container(command):
        return "the command runs in a container, so a base run could test the checkout"

    leak = checkout_leak(repo, command, env)
    if leak:
        return f"{leak} imports the checkout's code"

    shim = _unknown_python_shim(repo, command, env)
    if shim:
        return f"{shim} is a version manager's shim, so an editable install of the repo behind it cannot be seen"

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
    editable install in the linked environment folders, in the environment of a program the command starts, or in any
    interpreter of the version manager whose Python shim it starts."""
    for name in ("PYTHONPATH", "NODE_PATH"):
        for entry in env.get(name, "").split(os.pathsep):
            # A relative entry resolves in the worktree.
            if os.path.isabs(entry) and pathlib.Path(entry).resolve().is_relative_to(repo):
                return f"the {name} entry {entry}"

    linked = [*base_environment.ignored_folders(repo), *base_environment.named_links(repo, command)]
    environments = [
        repo / entry for entry in linked if pathlib.PurePosixPath(entry).name in source_paths.ENVIRONMENT_FOLDERS
    ]
    for program, words in _started_programs(repo, command, env):
        # Not resolved: a virtual environment's python is a link to the system one.
        environments.append(program.parent.parent)
        if _is_python_shim(program, words):
            environments.extend(_shimmed_interpreters(program))
    return editable_installs.checkout_import(repo, environments)


def _unknown_python_shim(repo, command, env):
    """The first Python shim the command starts whose version manager's interpreters are not found, or ""."""
    for program, words in _started_programs(repo, command, env):
        if _is_python_shim(program, words) and not _shimmed_interpreters(program):
            return str(program)
    return ""


def _is_python_shim(program, words):
    if program.parent.name != "shims":
        return False

    if launched_command.interpreter_family(program.name) == "python":
        return True
    # `coverage run -m pytest` starts Python without naming it.
    return bool(check_scope.pytest_invocation(words)) or check_runners.step_runs_unittest_format(words)


def _shimmed_interpreters(shim):
    """Every interpreter folder of the version manager that owns `shim`: pyenv's layout, and that of asdf and mise. A
    shim does not say which one it starts."""
    manager = shim.parent.parent
    folders = [*manager.glob("versions/*"), *manager.glob("installs/python/*")]
    return [folder for folder in folders if folder.is_dir()]


def _started_programs(repo, command, env):
    """The file of the program each step of the command starts, links not followed, with the step's words."""
    folder = pathlib.Path(coder_gate_commands.command_directory(command, str(repo)))
    for words in check_scope.step_words_after_wrappers(command):
        program = words[0] if words else ""
        found = str(folder / program) if "/" in program else shutil.which(program, path=env.get("PATH"))
        if found:
            yield pathlib.Path(found), words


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
        print(f"comparison guards: {path} is not JSON, compared as text: {error}", file=sys.stderr)
        return text
    return payload.get("scripts", {}) if isinstance(payload, dict) else text


def _is_test_config(path):
    name = pathlib.PurePosixPath(path).name
    return name in TEST_CONFIG_NAMES or name.startswith(RUNNER_CONFIG_PREFIXES)


def _submodules(repo, base):
    """The submodule paths of the work tree's index and of `base`, sorted."""
    mode = f"{git_raw_diff.SUBMODULE_MODE} "
    found = set()
    for listing in (("ls-files", "--stage", "-z"), ("ls-tree", "-r", "-z", base)):
        finished = script_utils.run_git(repo, *listing)
        if finished.returncode != 0:
            raise ValueError(f"git {listing[0]} failed in {repo}: {finished.stderr.strip()}")

        entries = [entry.partition("\t") for entry in finished.stdout.split("\0") if entry]
        found.update(path for meta, _tab, path in entries if meta.startswith(mode))
    return sorted(found)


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
                inside = target.is_relative_to(repo)
                if inside and source_paths.ENVIRONMENT_FOLDERS.isdisjoint(target.relative_to(repo).parts):
                    return word
    return ""
