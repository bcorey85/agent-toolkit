"""The full check of a repo that names none, found from the repo's own files.

In order: the Makefile `check` target (`make check`), the package.json `check` script (run with the repo's package
manager), then the repo's lint, type check and tests, built from what gate_commands.py already reads:
a package's lint and type-check scripts, the repo's lint command (the Makefile `lint` target as its own part, else a
repo lint script, else ruff), and the repo's own test command (the Makefile `test` target, else the package.json
`test` script). Only a repo that names no test command gets a guessed runner: its vitest or jest
dependency, Django's `manage.py test` or pytest. The steps of one part join with `&&`. With changed paths, one pass
(`classify_changed_paths`) classifies each non-notes path into touched part kinds and nested package step folders:
a path under a nested package folder (not Python or notes) belongs to the package part alone (and selects that folder's
steps unless it is a non-package doc path), a shared HTML/JSON path belongs to both package and Python parts, a package
or Python path belongs to its own part, and any other path (or no changed paths, or notes paths only) runs every part.
A repo whose root has no package.json steps gets that package part from each selected nested package folder in sorted
order. Several parts run each on its own (lib/check_parts.py) and the run fails when any failed.
None when the repo's files give no command."""

import json
import pathlib
import shlex
import sys
from collections import namedtuple
from typing import NamedTuple

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(SCRIPTS_DIR / "lib"), str(SCRIPTS_DIR / "code")]

import django_manage
import gate_commands
import makefile_text
import notes_paths
import pytest_config
import source_paths
from check_parts import join_parts

PACKAGE_PART = "package"
PYTHON_PART = "python"
LINT_PART = "lint"
TESTS_PART = "tests"
# One check part: its name (PACKAGE_PART, PYTHON_PART, LINT_PART, TESTS_PART) and the steps that join with &&.
CheckPart = namedtuple("CheckPart", ["name", "commands"])
CHECK_TARGET = "check"
LINT_TARGET = "lint"
TEST_TARGET = "test"


class ChangeScope(NamedTuple):
    """What one pass over `changed_paths` finds: the part kinds touched (None means every part) and the sorted
    nested package folders (ending in `/`) with non-doc package changes."""

    part_kinds: frozenset | None
    step_package_folders: tuple


def read_package_json(package_dir):
    """The package.json in `package_dir` as a dict, or {} when there is none or it does not parse."""
    package_json = package_dir / "package.json"
    if not package_json.is_file():
        return {}

    try:
        package = json.loads(package_json.read_text(errors="replace"))
    except json.JSONDecodeError:
        return {}
    return package if isinstance(package, dict) else {}


def repo_target_command(repo_dir, target, *, use_run=False):
    """`make <target>`, else the root package.json `<target>` script run with the package manager, else None."""
    makefile = makefile_text.load_makefile(repo_dir)
    if makefile is not None and makefile.has_rule(target):
        return f"make {target}"

    scripts = read_package_json(repo_dir).get("scripts", {})
    if target not in scripts:
        return None

    program = gate_commands.package_manager(repo_dir)
    action = f"run {target}" if use_run else target
    return f"{program} {action}"


def package_steps(package_dir, package_rel, program, guesses_tests):
    """The lint, type check and, when `guesses_tests`, the tests of the package in `package_dir`, in that order.
    `package_rel` is its folder relative to the repo ("" for the root package). The tests are the `test` script, else
    the runner its dependencies name."""
    package = read_package_json(package_dir)
    if not package:
        return []

    scripts = package.get("scripts", {})
    dependencies = {**package.get("dependencies", {}), **package.get("devDependencies", {})}
    steps = []

    if "lint" in scripts:
        steps.append(gate_commands.package_script_command(program, package_rel, "run lint"))
    elif "eslint" in dependencies:
        steps.append(gate_commands.package_folder_binary_command(program, package_rel, "eslint ."))

    typecheck_name = gate_commands.typecheck_script_name(scripts)
    if typecheck_name:
        steps.append(gate_commands.package_script_command(program, package_rel, f"run {typecheck_name}"))
    elif (package_dir / "tsconfig.json").is_file():
        steps.append(gate_commands.package_folder_binary_command(program, package_rel, "tsc --noEmit"))

    if not guesses_tests:
        return steps

    if TEST_TARGET in scripts:
        test_command = gate_commands.package_script_command(program, package_rel, TEST_TARGET)
        return [*steps, test_command]

    runner, _ = gate_commands.js_test_runner(dependencies, scripts)
    if not runner:
        return steps

    runner_step = gate_commands.package_folder_binary_command(program, package_rel, runner)
    return [*steps, runner_step]


def resolved_package_commands(repo_dir, step_folders, guesses_tests):
    """The root package's steps, else the steps of each selected nested package folder in sorted order."""
    root_steps = package_steps(repo_dir, "", gate_commands.package_manager(repo_dir), guesses_tests)
    if root_steps:
        return root_steps
    commands = []
    for folder in step_folders:
        package_dir = repo_dir / folder
        program = gate_commands.nested_package_manager(repo_dir, package_dir)
        commands.extend(package_steps(package_dir, folder.rstrip("/"), program, guesses_tests))
    return commands


def _discovered_manage_script(repo_dir):
    if django_manage.is_python_manage_script(repo_dir / "manage.py"):
        return "manage.py"
    subfolders = django_manage.subfolder_python_manage_scripts(repo_dir)
    return subfolders[0] if len(subfolders) == 1 else "manage.py"


def _makefile_target_command(repo_dir, target):
    makefile = makefile_text.load_makefile(repo_dir)
    return f"make {target}" if makefile is not None and makefile.has_rule(target) else None


def _python_lint_command(repo_dir, runner):
    if _makefile_target_command(repo_dir, LINT_TARGET):
        return None
    lint_script = gate_commands.repo_lint_script(repo_dir)
    if lint_script:
        return f"bash {lint_script}"
    return gate_commands.ruff_check_command(repo_dir, runner)


def python_part_commands(repo_dir, guesses_tests, env=None):
    """The repo's Python lint and, when `guesses_tests`, the tests of a Python repo: `manage.py test` for a Django
    repo with no pytest-django settings, else pytest."""
    lint_script = gate_commands.repo_lint_script(repo_dir)
    runs_django = (repo_dir / "manage.py").is_file() and not pytest_config.has_django_settings(repo_dir)
    runs_pytest = (
        bool(pytest_config.pytest_options(repo_dir))
        or (repo_dir / "conftest.py").is_file()
        or (repo_dir / "tests").is_dir()
    )
    if not (lint_script or runs_django or runs_pytest):
        return []

    runner = gate_commands.project_python_runner(repo_dir, env) or ["python3", "-m"]
    commands = []
    lint_command = _python_lint_command(repo_dir, runner)
    if lint_command:
        commands.append(lint_command)

    if not guesses_tests or not (runs_django or runs_pytest):
        return commands

    if runs_django:
        manage_script = _discovered_manage_script(repo_dir)
        manage_words = django_manage.manage_py_words(repo_dir, runner, manage_script)
        if manage_words is not None:
            commands.append(shlex.join([*manage_words, "test", "--noinput"]))
    else:
        commands.append(shlex.join([*runner, "pytest"]))
    return commands


def _classify_path(repo_dir, path):
    """(part kinds touched by `path`, nested package folder for step discovery or None).
    Returns None for part kinds when `path` widens the check to every part."""
    if source_paths.is_python_path(path):
        return (PYTHON_PART,), None
    package_dir = gate_commands.nearest_directory_with(repo_dir, path, "package.json")
    if package_dir not in (None, repo_dir):
        selects_steps = not source_paths.is_doc_path(path) or source_paths.is_package_path(path)
        folder = f"{package_dir.relative_to(repo_dir)}/" if selects_steps else None
        return (PACKAGE_PART,), folder
    if source_paths.is_shared_path(path):
        return (PACKAGE_PART, PYTHON_PART), None
    if source_paths.is_package_path(path):
        return (PACKAGE_PART,), None
    return None, None


def classify_changed_paths(repo_dir, changed_paths):
    """Classify each non-notes changed path once into touched part kinds and nested package step folders."""
    if not changed_paths:
        return ChangeScope(None, ())

    declared_notes = notes_paths.reported_notes_list(repo_dir, "check-discovery")
    kinds = set()
    step_folders = set()
    widens_to_all = False
    for path in changed_paths:
        if notes_paths.is_notes_path(path, declared_notes):
            continue
        path_kinds, folder = _classify_path(repo_dir, path)
        if folder is not None:
            step_folders.add(folder)
        if path_kinds is None:
            widens_to_all = True
        else:
            kinds.update(path_kinds)

    part_kinds = None if (widens_to_all or not kinds) else frozenset(kinds)
    return ChangeScope(part_kinds, tuple(sorted(step_folders)))


def discovered_parts(repo_dir, changed_paths=None):
    """The CheckParts for the parts `changed_paths` touch (every part when None or empty). The repo's own Makefile
    `lint` and test commands are parts of their own, even when no guessed part is touched."""
    own_lint = _makefile_target_command(repo_dir, LINT_TARGET)
    own_tests = repo_target_command(repo_dir, TEST_TARGET)
    guesses_tests = own_tests is None
    scope = classify_changed_paths(repo_dir, changed_paths)
    candidates = [
        CheckPart(PACKAGE_PART, resolved_package_commands(repo_dir, scope.step_package_folders, guesses_tests)),
        CheckPart(PYTHON_PART, python_part_commands(repo_dir, guesses_tests)),
    ]
    parts = [
        part for part in candidates if part.commands and (scope.part_kinds is None or part.name in scope.part_kinds)
    ]
    if own_lint:
        parts.append(CheckPart(LINT_PART, [own_lint]))
    if own_tests:
        parts.append(CheckPart(TESTS_PART, [own_tests]))
    return parts


def part_commands_check(repo_dir, changed_paths=None, left_out_steps=()):
    """The discovered parts' commands, joined by join_parts, with each part's steps in `left_out_steps` taken out of
    that part first. A part left with no step is dropped; None when no part is left."""
    kept = []
    for part in discovered_parts(repo_dir, changed_paths):
        commands = [command for command in part.commands if command not in left_out_steps]
        if commands:
            kept.append(CheckPart(part.name, commands))
    if not kept:
        return None
    return join_parts(kept)


def discovered_check_steps(repo, changed_paths=None):
    """The steps of the discovered parts, in run order; empty when a Makefile or package `check` target runs as one
    command."""
    repo_dir = pathlib.Path(repo)
    if repo_target_command(repo_dir, CHECK_TARGET, use_run=True):
        return []
    return [command for part in discovered_parts(repo_dir, changed_paths) for command in part.commands]


def discovered_check_command(repo, changed_paths=None, left_out_steps=()):
    """The full check the repo's own files give, or None. `changed_paths` (relative to the repo) narrows the
    guessed parts to the ones the change touches; the Makefile and package `check` targets run as they are.
    `left_out_steps` are taken out of each guessed part."""
    repo_dir = pathlib.Path(repo)
    explicit = repo_target_command(repo_dir, CHECK_TARGET, use_run=True)
    return explicit or part_commands_check(repo_dir, changed_paths, left_out_steps)
