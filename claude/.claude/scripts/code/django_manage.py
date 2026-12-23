"""Django manage.py detection: distinguish real Python manage.py scripts from shell wrappers."""

import ast
import functools
import os
import pathlib
import re
from collections import namedtuple

import bash_ast
from check_runners import django_invocation
from coder_gate_commands import wrapper_directory
from command_words import has_substitution_or_tilde, unquoted_expanding_word
from launched_command import program_words, script_operand_index, wrapper_cwd_operands
from script_utils import is_executable_file_inside
from source_paths import is_runnable_test_file

ENV_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
SKIP_MANAGE_DIRS = frozenset({".git", "node_modules", ".venv", "venv", "__pycache__", ".tox", ".mypy_cache"})
MAX_MANAGE_DEPTH = 3


ListedDjango = namedtuple("ListedDjango", ["runner", "test", "python_node", "script_node"])


def listed_django(command, *, launcher_args=None):
    """Only a leading invocation can supply a runner or be rewritten at the repo root, never one after `cd`."""
    parsed = bash_ast.read_command(command)
    if not parsed.readable or not parsed.statements:
        return None
    statement = parsed.statements[0]
    if not bash_ast.is_outer(statement) or len(statement.word_nodes) != len(statement.words):
        return None
    called = program_words(list(statement.words))
    test = django_invocation(called)
    if not test:
        if not called or launcher_args is None or statement.background or statement.compound or statement.negated:
            return None
        _, step, _ = bash_ast.sequence_steps(parsed.root, bash_ast.encode_source(parsed.text))[0]
        if bash_ast.statement_at(parsed, step) is statement:
            called = program_words(launcher_args(statement, called))
            test = django_invocation(called)
        if not test:
            return None
    index = len(statement.words) - len(called)

    # Node positions omit assignments; the runner used for Ruff and changed tests must keep them.
    runner = [*statement.all_words[: len(statement.assignments) + index + 1], "-m"]
    return ListedDjango(runner, test, statement.word_nodes[index], statement.word_nodes[index + 1])


def wrapper_shell(script):
    """The shell a `#!` line names, for a script whose `#!` line names no Python (`#!/usr/bin/env bash` gives bash),
    else None."""
    try:
        with pathlib.Path(script).open(errors="replace") as script_file:
            first_line = script_file.readline().strip()
    except OSError:
        return None
    if not first_line.startswith("#!"):
        return None

    shebang_words = first_line[2:].split()
    if not shebang_words:
        return None
    program = pathlib.PurePosixPath(shebang_words[0]).name
    if program == "env":
        program = next(
            (
                pathlib.PurePosixPath(word).name
                for word in shebang_words[1:]
                if not word.startswith("-") and not ENV_ASSIGNMENT.match(word)
            ),
            None,
        )
    if not program or "python" in program.lower():
        return None
    return program


def is_python_manage_script(script):
    """True when `script` is an existing file Python can parse whose `#!` line names no non-Python shell."""
    script_path = pathlib.Path(script)
    if not script_path.is_file() or wrapper_shell(script_path) is not None:
        return False
    try:
        source = script_path.read_text(errors="replace")
    except OSError:
        return False
    try:
        ast.parse(source)
    except (SyntaxError, ValueError):
        return False
    return True


def subfolder_python_manage_scripts(repo_dir):
    """Repo-relative POSIX paths of real Python `manage.py` files in subfolders of `repo_dir`, shallowest first."""
    found = []
    repo_path = pathlib.Path(repo_dir)
    for root, dirs, files in os.walk(repo_path):
        rel_parts = pathlib.Path(root).relative_to(repo_path).parts
        dirs[:] = sorted(name for name in dirs if name not in SKIP_MANAGE_DIRS and not name.startswith("."))
        if len(rel_parts) >= MAX_MANAGE_DEPTH:
            dirs[:] = []
        if rel_parts and "manage.py" in files:
            candidate = pathlib.Path(root) / "manage.py"
            if is_python_manage_script(candidate):
                found.append((len(rel_parts), candidate.relative_to(repo_path).as_posix()))
    found.sort()
    return [path for _, path in found]


def _runner_environment_words(runner):
    """The runner prefix without a trailing Python `-m` interpreter, for invoking a shell wrapper."""
    if runner[-1:] != ["-m"]:
        return list(runner)
    prefix = list(runner[:-1])
    if prefix and pathlib.PurePosixPath(prefix[-1]).name.startswith("python"):
        prefix = prefix[:-1]
    return prefix


def _path_from_directory(repo_dir, directory, repo_rel_path):
    target = (pathlib.Path(repo_dir).resolve() / repo_rel_path).resolve()
    return pathlib.PurePosixPath(os.path.relpath(target, pathlib.Path(directory).resolve())).as_posix()


def manage_py_words(repo_dir, runner, manage_script="manage.py"):
    """The words that run `manage_script` through the project runner: its shell for a shell wrapper (the runner puts
    its environment's python on PATH), else python; None when the script is non-Python with no shell `#!` line."""
    script_path = pathlib.Path(repo_dir) / manage_script
    runner_dir = wrapper_directory(repo_dir, runner)
    script_arg = _path_from_directory(repo_dir, runner_dir, manage_script) if runner_dir is not None else manage_script
    shell = wrapper_shell(script_path)
    if shell:
        return [*_runner_environment_words(runner), shell, script_arg]
    if script_path.is_file() and not is_python_manage_script(script_path):
        return None
    python_words = runner[:-1] if runner[-1:] == ["-m"] else [*runner, "python"]
    return [*python_words, script_arg]


def _nearest_manage_above(repo_dir, path, *, require_python):
    directory = (repo_dir / path).parent
    resolved_root = repo_dir.resolve()
    resolved_start = directory.resolve()
    if resolved_root not in (resolved_start, *resolved_start.parents):
        return None
    while True:
        candidate = directory / "manage.py"
        matches = is_python_manage_script(candidate) if require_python else candidate.is_file()
        if matches:
            return candidate.relative_to(repo_dir).as_posix()
        if directory == repo_dir or repo_dir not in directory.parents:
            return None
        directory = directory.parent


def nearest_manage_script(repo_dir, python_paths):
    """Nearest real Python `manage.py` above `python_paths` (checking test paths first so an unrelated root file never
    shadows a subfolder Django app); falls back to a non-Python wrapper `manage.py` when no Python one sits above."""
    ordered = sorted(python_paths, key=lambda path: not is_runnable_test_file(path, discovers_django_tests=True))
    for require_python in (True, False):
        for path in ordered:
            found = _nearest_manage_above(repo_dir, path, require_python=require_python)
            if found is not None:
                return found
    return None


def resolve_listed_manage(repo_dir, listed_manage, fallback, runner=None):
    """Resolve `listed_manage` from the runner's working directory; prefer `fallback` for a non-Python wrapper."""
    root = pathlib.Path(repo_dir).resolve()
    runner_dir = wrapper_directory(repo_dir, runner) if runner else root
    base_dir = runner_dir if runner_dir is not None else root
    listed_path = (base_dir / listed_manage).resolve()
    repo_rel = listed_path.relative_to(root).as_posix() if listed_path.is_relative_to(root) else listed_manage
    if listed_path.is_file() and not is_python_manage_script(listed_path):
        return fallback or repo_rel
    return repo_rel


def _literal_word(node):
    return not (has_substitution_or_tilde(node) or unquoted_expanding_word(node))


def _launcher_directory(repo_dir, statement, launcher_index):
    root = pathlib.Path(repo_dir).resolve()
    directory = root
    for index, folder in wrapper_cwd_operands(list(statement.words[: launcher_index + 1])):
        if not folder or not _literal_word(statement.word_nodes[index]):
            return None
        candidate = directory / folder
        if not candidate.is_dir():
            return None
        directory = candidate.resolve()
        if not directory.is_relative_to(root):
            return None
    return directory


def _is_repo_launcher(repo_dir, statement, launcher_index, *, interpreted):
    launcher = statement.words[launcher_index]
    if launcher.endswith(("/", "/.")) or (not interpreted and "/" not in launcher):
        return False
    if not _literal_word(statement.word_nodes[launcher_index]):
        return False
    directory = _launcher_directory(repo_dir, statement, launcher_index)
    if directory is None:
        return False
    path = directory / launcher
    if ".." in path.parts:
        parent = path.parent
        try:
            if not parent.is_dir():
                return False
            parent = parent.resolve(strict=True)
            root = pathlib.Path(repo_dir).resolve()
        except (OSError, RuntimeError):
            return False
        if not parent.is_relative_to(root):
            return False
        path = parent / path.name
    if is_executable_file_inside(repo_dir, path):
        return True
    if not interpreted:
        return False

    given_root = pathlib.Path(repo_dir).absolute()
    root = given_root.resolve()
    return (
        ".." not in path.parts
        and (path.is_relative_to(given_root) or path.is_relative_to(root))
        and path.is_file()
        and path.resolve().is_relative_to(root)
    )


def _repo_launcher_arguments(repo_dir, statement, called):
    operand = script_operand_index(called)
    if operand is None:
        return []
    index = len(statement.words) - len(called) + operand
    if not _is_repo_launcher(repo_dir, statement, index, interpreted=operand != 0):
        return []
    return called[operand + 1 :]


def repo_django_invocation(repo_dir, command):
    """Read a leading Django candidate, with filesystem lookup for an explicitly named repo launcher."""
    return listed_django(command, launcher_args=functools.partial(_repo_launcher_arguments, repo_dir))
