"""Choosing the lint command for a repo or plan phase (repo lint scripts, ruff check, Makefile lint,
plan-listed lint commands), and telling whether a check command only lints."""

import os
import pathlib
import re
import shlex
import sys
from typing import NamedTuple

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(SCRIPTS_DIR / "lib"), str(SCRIPTS_DIR / "code")]

import bash_ast
import check_parts
import check_scan
import check_scope
import command_targets
import command_words
import makefile_text
import whole_suite_steps
from coder_gate_commands import FILES_PLACEHOLDER
from launched_command import (
    SHELL_INTERPRETERS,
    command_after_wrappers,
    interpreter_family,
    resolved_command_words,
    script_operand_index,
    wrapper_chain,
)
from source_paths import SCRIPT_SUFFIXES

REPO_LINT_SCRIPTS = ("tests/lint.sh", "scripts/lint.sh")
RUFF_CONFIG_FILES = ("ruff.toml", ".ruff.toml")
PYTHON_LINT_PROGRAMS = {"flake8", "pylint"}
LINT_TARGET = "lint"
PYTHON_LINT_IN_SCRIPT = re.compile(r"\b(?:ruff|flake8|pylint)\b")
SCRIPT_ACCEPTS_ARGS = re.compile(r"\$(?:@|\*|#|1\b|\{@|\{\*|\{1\b)")
LINT_SCRIPT_SUFFIXES = (".sh", ".py")
TYPE_CHECKERS = {"tsc", "mypy", "pyright"}
LINT_LAUNCHERS = (
    ("npx",),
    ("bunx",),
    ("pnpm", "exec"),
    ("uv", "run"),
    ("poetry", "run"),
    ("pipenv", "run"),
    ("pdm", "run"),
    ("python", "-m"),
    ("python3", "-m"),
)
# The options under which each command's exit code still says whether the code passed.
LINT_OPTIONS = {
    ("ruff", "check"): frozenset(
        {"--select", "--ignore", "--extend-select", "--no-fix", "--no-cache", "--output-format"}
    ),
    ("ruff", "format"): frozenset({"--check", "--diff"}),
    ("black",): frozenset({"--check", "--diff", "--config"}),
    ("prettier",): frozenset({"--check", "--config", "--ignore-path"}),
    ("flake8",): frozenset({"--config", "--max-line-length"}),
    ("pylint",): frozenset({"--rcfile"}),
    ("eslint",): frozenset({"-c", "--config", "--ext", "--max-warnings"}),
    ("mypy",): frozenset({"--strict", "--config-file", "--ignore-missing-imports"}),
    ("pyright",): frozenset({"-p", "--project"}),
    ("tsc",): frozenset({"--noEmit", "-p", "--project"}),
    ("shellcheck",): frozenset({"-x"}),
    ("go", "vet"): frozenset(),
    ("cargo", "clippy"): frozenset({"--all-targets", "--all-features", "--workspace", "--", "-D"}),
}
# These rewrite files unless given `--check`.
FORMATTERS = frozenset({("ruff", "format"), ("black",), ("prettier",)})


class Linter(NamedTuple):
    """What a linter's command line needs for its targets to be replaced. An option in neither set may take a value."""

    suffixes: tuple
    value_options: frozenset
    flags: frozenset
    # Suffixes it reads only with a plugin, which the command line does not show.
    plugin_suffixes: tuple = ()


_PYTHON_SELECTION = frozenset(
    {"--select", "--ignore", "--extend-select", "--extend-ignore", "--config", "--exclude", "--extend-exclude"}
)
LINTERS = {
    "ruff": Linter(
        (".py", ".pyi", ".ipynb"),
        _PYTHON_SELECTION | {"--line-length", "--per-file-ignores", "--target-version", "--output-format"},
        frozenset({"--force-exclude", "--no-cache", "--no-fix", "--fix", "--preview", "--statistics", "--quiet", "-q"}),
    ),
    "flake8": Linter(
        (".py", ".pyi"),
        _PYTHON_SELECTION | {"--max-line-length", "--max-complexity", "--per-file-ignores", "--format"},
        frozenset({"--count", "--statistics", "--show-source", "--quiet", "-q"}),
    ),
    "pylint": Linter(
        (".py", ".pyi"),
        frozenset({"--rcfile", "--disable", "--enable", "--max-line-length", "--ignore", "--output-format", "-j"}),
        frozenset({"--exit-zero"}),
    ),
    "eslint": Linter(
        (*SCRIPT_SUFFIXES, ".cjs", ".cts"),
        frozenset(
            {"-c", "--config", "--max-warnings", "-f", "--format", "--rule", "--ignore-path", "--ignore-pattern"}
        ),
        frozenset({"--quiet", "--cache", "--fix", "--report-unused-disable-directives", "--color", "--no-color"}),
        plugin_suffixes=(".vue", ".svelte", ".astro", ".md", ".mdx", ".html", ".json"),
    ),
}


class NarrowedLint(NamedTuple):
    """The command to run, or None for no run, and the line that says what happened to it, or ""."""

    command: str | None
    note: str


def _takes_only_known_options(arguments, linter):
    skips_value = False
    for word in arguments:
        if skips_value:
            skips_value = False
        elif word == "--":
            return False
        elif word in linter.value_options:
            skips_value = True
        elif word.startswith("-") and "=" not in word and word not in linter.flags:
            return False
    return True


def narrowed_lint(command, repo_dir, changed):
    """`command` with its targets replaced by the files of `changed` (repo-relative, deleted ones included) that lie in
    them and that its linter reads. A command that cannot be narrowed safely stays as written."""
    as_written = NarrowedLint(command, f"lint left as written: {command}")
    if FILES_PLACEHOLDER.search(command):
        return NarrowedLint(command, "")

    value_options = frozenset().union(*(linter.value_options for linter in LINTERS.values()))
    parts = command_targets.read_targets(command, repo_dir, value_options)
    if parts is None:
        return as_written
    if parts.program in TYPE_CHECKERS:
        return NarrowedLint(command, "")
    linter = LINTERS.get(parts.program)
    if linter is None or not parts.targets or not _takes_only_known_options(parts.arguments, linter):
        return as_written

    gone = {(repo_dir / path).resolve() for path in changed if not (repo_dir / path).is_file()}
    targets = [(parts.folder / target).resolve() for target in parts.targets]
    if not all(target.exists() or target in gone for target in targets):
        return as_written

    changed_paths = [(repo_dir / path).resolve() for path in changed]
    in_targets = [
        path for path in changed_paths if path.is_file() and any(path.is_relative_to(target) for target in targets)
    ]
    if any(path.suffix in linter.plugin_suffixes for path in in_targets):
        return as_written

    folder = parts.folder.resolve()
    files = [os.path.relpath(path, folder) for path in in_targets if path.suffix in linter.suffixes]
    if not files:
        return NarrowedLint(None, f"lint not run, no changed file it reads is in its targets: {command}")

    if parts.program == "ruff" and "--force-exclude" not in parts.arguments:
        files = ["--force-exclude", *files]
    narrowed = command_targets.replace_targets(command, repo_dir, files, linter.value_options)
    return NarrowedLint(narrowed, "")


def repo_lint_script(repo_dir, *, file_scoped=False):
    """The repo's own Python lint script relative to `repo_dir`, else None. Requires the script to invoke a Python
    linter (ruff, flake8, pylint), and with `file_scoped=True` to read positional file arguments."""
    for rel in REPO_LINT_SCRIPTS:
        script = repo_dir / rel
        if not script.is_file():
            continue
        text = script.read_text(errors="replace")
        if not PYTHON_LINT_IN_SCRIPT.search(text):
            continue
        if file_scoped and not SCRIPT_ACCEPTS_ARGS.search(text):
            continue
        return rel
    return None


def makefile_lint_command(repo_dir):
    """`make lint` when the repo's Makefile defines a `lint` target, else None."""
    makefile = makefile_text.load_makefile(repo_dir)
    return f"make {LINT_TARGET}" if makefile is not None and makefile.has_rule(LINT_TARGET) else None


def ruff_check_command(repo_dir, runner):
    """`ruff check` through the runner (a bare system python gets none: ruff is usually its own program) when the
    repo configures ruff (ruff.toml, .ruff.toml, or pyproject.toml naming ruff), else None."""
    has_ruff_toml = any((repo_dir / name).is_file() for name in RUFF_CONFIG_FILES)
    pyproject = repo_dir / "pyproject.toml"
    if not has_ruff_toml and not (pyproject.is_file() and "ruff" in pyproject.read_text()):
        return None

    wrappers = wrapper_chain(runner)[:-1]
    program_words = command_after_wrappers(runner)
    runs_system_python = wrappers in ([], ["env"]) and program_words[:1] in (["python"], ["python3"])
    ruff_runner = [] if runs_system_python else runner
    return shlex.join([*ruff_runner, "ruff", "check"])


def python_lint_command(repo_dir, runner):
    """File-scoped Python lint: the repo's lint script (`bash <script> {files:.py}`), else
    `ruff check --force-exclude {files:.py}` when configured, else None."""
    lint_script = repo_lint_script(repo_dir, file_scoped=True)
    if lint_script:
        return f"bash {lint_script} {{files:.py}}"
    ruff_command = ruff_check_command(repo_dir, runner)
    return f"{ruff_command} --force-exclude {{files:.py}}" if ruff_command else None


def discovered_python_lint_command(repo_dir, runner):
    """Whole-repo Python lint for check discovery: None when Makefile defines `lint` (run as its own part), else
    `bash <lint_script>`, else `ruff_check_command`."""
    if makefile_lint_command(repo_dir):
        return None
    lint_script = repo_lint_script(repo_dir)
    if lint_script:
        return f"bash {lint_script}"
    return ruff_check_command(repo_dir, runner)


def _names_lint_script(command):
    for words in resolved_command_words(command):
        index = script_operand_index(words)
        if index is None:
            continue
        operand = words[index]
        if "lint" not in pathlib.PurePosixPath(operand).name.lower():
            continue
        if index > 0:
            launcher = pathlib.PurePosixPath(words[0]).name.lower()
            if launcher in SHELL_INTERPRETERS or interpreter_family(words[0]) == "python":
                return True
        elif "/" in operand and operand.endswith(LINT_SCRIPT_SUFFIXES):
            return True
    return False


def _is_python_lint_step(words):
    if interpreter_family(words[0]) == "python" and "-m" in words[1:]:
        module_index = words.index("-m", 1) + 1
        words = words[module_index:] if module_index < len(words) else []
    if not words:
        return False
    program = pathlib.PurePosixPath(words[0]).name.lower()
    if program == "ruff":
        return "check" in words[1:]
    if program in PYTHON_LINT_PROGRAMS:
        return True
    return program == "make" and LINT_TARGET in words[1:]


def takes_listed_lint_command(command, repo_dir):
    """True when a plan-listed command is a scoped lint command the coder gate should keep."""
    if check_scope.runs_tests(command) or check_scope.runs_cargo(command):
        return False
    if not check_scope.is_readable(command) or check_scan.runs_whole_check(command, str(repo_dir)):
        return False
    return check_scope.is_check(command) or _names_lint_script(command)


def covers_python_lint(command):
    """True when `command` replaces derived Python lint."""
    return _names_lint_script(command) or any(_is_python_lint_step(words) for words in resolved_command_words(command))


def listed_lint_commands(repo_dir, listed):
    """(kept listed lint commands, whether derived Python lint should still run)."""
    kept = [
        command
        for command in listed
        if takes_listed_lint_command(command, repo_dir)
        and not whole_suite_steps.whole_verification_command(command, str(repo_dir))
    ]
    derives_python_lint = not any(covers_python_lint(command) for command in kept)
    return kept, derives_python_lint


def _past_launchers(words):
    for launcher in LINT_LAUNCHERS:
        if words[: len(launcher)] == launcher:
            return _past_launchers(words[len(launcher) :])
    return words


def _exit_code_reports_lint(statement):
    if any(command_words.has_substitution_or_tilde(node) for node in statement.word_nodes):
        return False
    words = _past_launchers(statement.words)
    program = next((known for known in LINT_OPTIONS if words[: len(known)] == known), None)
    if program is None or (program in FORMATTERS and "--check" not in words):
        return False
    options = {word.split("=", 1)[0] for word in words if word.startswith("-")}
    return options <= LINT_OPTIONS[program]


def runs_only_lint(command):
    """True when `command` is lint steps and `cd`s joined by `&&`, so its exit code is the linters' own result. A
    joined check of several parts is judged part by part."""
    parts = check_parts.part_commands(command)
    if parts is not None:
        return all(runs_only_lint(part) for _, part in parts)

    parsed = bash_ast.read_command(command)
    if not parsed.readable or parsed.compounds:
        return False
    if any(statement.negated or statement.background for statement in parsed.statements):
        return False
    if any(bash_ast.list_operator(statement) != "&&" for statement in parsed.statements[1:]):
        return False
    steps = [statement for statement in parsed.statements if statement.words[:1] != ("cd",)]
    return bool(steps) and all(_exit_code_reports_lint(step) for step in steps)
