"""The whole-package refusal of coder_gate.py, and the folder a command runs in."""

import pathlib

import check_scope
import launched_command
from bash_ast import read_command
from check_scan import scanned_command
from check_scope import is_readable
from command_words import without_assignments, words_with_operators

WHOLE_PACKAGE_REASON = (
    "This command runs a whole test suite, lints a whole package or runs a build. Run the "
    "typecheck, and lint and tests for only the files you changed. The review loop runs the full "
    "check once, at its end."
)
UNREADABLE_REASON = (
    "This command text cannot be read as bash, so the gate cannot tell what it runs. Rewrite it in plain bash syntax."
)


def wrapper_directory(repo_dir, words):
    """Resolved working directory inside `repo_dir` after peeling wrapper cwd flags, or None when invalid/escaping."""
    root = pathlib.Path(repo_dir).resolve()
    directory = root
    for _index, folder in launched_command.wrapper_cwd_operands(list(words)):
        if not folder:
            return None
        candidate = directory / folder
        if not candidate.is_dir():
            return None
        directory = candidate.resolve()
        if not directory.is_relative_to(root):
            return None
    return directory


def command_directory(command, repo_root):
    # A leading `cd <dir> &&` or `cd <dir> ;`, a package manager's folder flag (`pnpm -C <dir>`,
    # `npm --prefix <dir>`, `yarn --cwd <dir>`), or a wrapper cwd flag (`env -C <dir>`, `uv run --directory=<dir>`,
    # `poetry -C <dir>`) sets the directory the command runs in.
    words = words_with_operators(command)
    if words is None:
        return repo_root
    if len(words) >= 3 and words[0] == "cd" and words[2] in ("&&", ";"):
        return str((pathlib.Path(repo_root) / words[1]).resolve())

    bare = without_assignments(words)
    flag_folder, _ = check_scope.package_command_folder(bare)
    if flag_folder:
        return str((pathlib.Path(repo_root) / flag_folder).resolve())
    wrapped = wrapper_directory(repo_root, bare)
    resolved_root = pathlib.Path(repo_root).resolve()
    if wrapped is not None and wrapped != resolved_root:
        return str(pathlib.Path(repo_root) / wrapped.relative_to(resolved_root))
    return repo_root


def whole_recipe_lines(scan):
    # One line for each make recipe command that runs a whole suite: the make call, the recipe command and its target.
    return [
        f"`{make_call}` runs `{recipe_command}` in target `{target}`."
        for make_call, target, recipe_command in dict.fromkeys(scan.whole_recipes)
    ]


def refusal_kind(command, scan):
    # "unreadable" for text that does not parse as bash, "whole" for a whole suite, lint or build, else None.
    if not is_readable(command):
        return "unreadable"
    if scan.runs_whole():
        return "whole"
    return None


def unreadable_text(command):
    detail = read_command(command).unreadable_reason
    return f"{UNREADABLE_REASON} ({detail})"


def whole_package_reason(command, cwd):
    # The refusal text for a command that runs a whole suite or cannot be read, else None.
    scan = scanned_command(command, cwd)
    kind = refusal_kind(command, scan)
    if kind is None:
        return None
    if kind == "unreadable":
        return unreadable_text(command)

    recipe_lines = whole_recipe_lines(scan)
    if not recipe_lines:
        return WHOLE_PACKAGE_REASON
    return "\n".join(
        [WHOLE_PACKAGE_REASON, *recipe_lines, "Run the targeted command from the recipe directly on the changed files."]
    )
