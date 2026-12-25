"""Django manage.py detection: distinguish real Python manage.py scripts from shell wrappers."""

import ast
import os
import pathlib
import re

import bash_ast
from check_runners import django_invocation
from coder_gate_commands import wrapper_directory
from launched_command import program_words

ENV_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
SKIP_MANAGE_DIRS = frozenset({".git", "node_modules", ".venv", "venv", "__pycache__", ".tox", ".mypy_cache"})
MAX_MANAGE_DEPTH = 3


def listed_django(command):
    """The `manage.py test` run that a command starts with, or None. A run after `cd` is not read."""
    parsed = bash_ast.read_command(command)
    if not parsed.readable or not parsed.statements:
        return None
    statement = parsed.statements[0]
    if not bash_ast.is_outer(statement):
        return None
    called = program_words(list(statement.words))
    return django_invocation(called)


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
