"""Django manage.py detection: distinguish real Python manage.py scripts from shell wrappers."""

import ast
import os
import pathlib
import re
import shlex

import bash_ast
from source_paths import is_runnable_test_file

ENV_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
SKIP_MANAGE_DIRS = frozenset({".git", "node_modules", ".venv", "venv", "__pycache__", ".tox", ".mypy_cache"})
MAX_MANAGE_DEPTH = 3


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


def manage_py_words(repo_dir, runner, manage_script="manage.py"):
    """The words that run `manage_script` through the project runner: its shell for a shell wrapper (the runner puts
    its environment's python on PATH), else python; None when the script is non-Python with no shell `#!` line."""
    script_path = pathlib.Path(repo_dir) / manage_script
    shell = wrapper_shell(script_path)
    if shell:
        return [*_runner_environment_words(runner), shell, manage_script]
    if script_path.is_file() and not is_python_manage_script(script_path):
        return None
    python_words = runner[:-1] if runner[-1:] == ["-m"] else [*runner, "python"]
    return [*python_words, manage_script]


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


def resolve_listed_manage(repo_dir, listed_manage, fallback):
    """Prefer `fallback` when `listed_manage` exists on disk and is not a real Python script."""
    listed_path = pathlib.Path(repo_dir) / listed_manage
    if listed_path.is_file() and not is_python_manage_script(listed_path):
        return fallback or listed_manage
    return listed_manage


def _splice_word(command, node, replacement):
    source = command.encode("utf-8", errors="replace")
    spliced = source[: node.start] + shlex.quote(replacement).encode("utf-8") + source[node.end :]
    return spliced.decode("utf-8", errors="replace")


def _listed_manage_index(statement):
    if not bash_ast.is_outer(statement) or len(statement.word_nodes) != len(statement.words):
        return None
    words = statement.words
    for index, word in enumerate(words):
        if pathlib.PurePosixPath(word).name != "manage.py":
            continue
        if index > 0 and words[index + 1 : index + 2] == ("test",):
            return index if pathlib.PurePosixPath(words[index - 1]).name.startswith("python") else None
        return None
    return None


def _fallback_python_manage(repo_dir, python_paths):
    real_manage = nearest_manage_script(repo_dir, python_paths)
    if real_manage and is_python_manage_script(repo_dir / real_manage):
        return real_manage
    subfolders = subfolder_python_manage_scripts(repo_dir)
    return subfolders[0] if len(subfolders) == 1 else None


def resolved_listed_manage_command(repo_dir, command, python_paths):
    """Rewrite a listed `<python> <non-python manage.py> test ...` to use the real subfolder manage.py or its shell."""
    parsed = bash_ast.read_command(command)
    if not parsed.readable or not parsed.statements:
        return command
    statement = parsed.statements[0]
    manage_index = _listed_manage_index(statement)
    if manage_index is None:
        return command
    listed_path = repo_dir / statement.words[manage_index]
    if not listed_path.is_file() or is_python_manage_script(listed_path):
        return command
    real_manage = _fallback_python_manage(repo_dir, python_paths)
    if real_manage:
        return _splice_word(command, statement.word_nodes[manage_index], real_manage)
    shell = wrapper_shell(listed_path)
    if shell:
        return _splice_word(command, statement.word_nodes[manage_index - 1], shell)
    return command
