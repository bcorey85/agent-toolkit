"""Choosing the lint command for a repo or plan phase (repo lint scripts, ruff check, Makefile lint,
plan-listed lint commands), and telling which commands only lint."""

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
import makefile_text
import script_utils
import suites_on_github
import whole_suite_steps
from coder_gate_commands import FILES_PLACEHOLDER
from launched_command import (
    SHELL_INTERPRETERS,
    command_after_wrappers,
    interpreter_family,
    resolved_command_words,
    script_operand_index,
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
SCRIPT_RUNNERS = frozenset({"npm", "pnpm", "yarn", "bun", "make"})
LINT_SCRIPT_WORDS = frozenset({"lint", "typecheck", "type-check"})
# Each of these only reports when given `--check`; without it, it rewrites files.
FORMAT_PROGRAMS = (["ruff", "format"], ["black"], ["prettier"])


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

    program_words = [word for word in runner if not script_utils.ENV_ASSIGNMENT_NAME.match(word)]
    runs_system_python = program_words[:1] in (["python"], ["python3"])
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


def _step_names_lint_script(words):
    index = script_operand_index(words)
    if index is None:
        return False
    operand = words[index]
    if "lint" not in pathlib.PurePosixPath(operand).name.lower():
        return False
    if index > 0:
        launcher = pathlib.PurePosixPath(words[0]).name.lower()
        return launcher in SHELL_INTERPRETERS or interpreter_family(words[0]) == "python"
    return "/" in operand and operand.endswith(LINT_SCRIPT_SUFFIXES)


def _names_lint_script(command):
    return any(_step_names_lint_script(words) for words in resolved_command_words(command))


def _program_step(words):
    """The words from the program a step runs, past a launcher such as npx or `python -m`, the program named without
    its folder; [] when none is left."""
    words = check_scope.launched_runner(words)
    if "-m" in words:
        words = words[words.index("-m") + 1 :]
    if not words:
        return []
    return [pathlib.PurePath(words[0]).name, *words[1:]]


def is_lint_step(words):
    """True when a step's words, wrappers peeled, run a linter or type checker, or a lint or typecheck script of a
    script runner."""
    words = _program_step(words)
    if not words:
        return False
    if suites_on_github.words_after_start(words, suites_on_github.LINT_PROGRAMS) is not None:
        return True
    script = words[2:3] if words[1:2] == ["run"] else words[1:2]
    return words[0] in SCRIPT_RUNNERS and bool(script) and script[0] in LINT_SCRIPT_WORDS


def _is_format_check_step(words):
    arguments = suites_on_github.words_after_start(_program_step(words), FORMAT_PROGRAMS)
    return arguments is not None and "--check" in arguments


def _joined_by_and_alone(parsed):
    """True when the command is a flat list of steps joined by `&&`, none negated or in the background."""
    if parsed.compounds:
        return False
    if any(statement.negated or statement.background for statement in parsed.statements):
        return False
    return all(bash_ast.list_operator(statement) == "&&" for statement in parsed.statements[1:])


def runs_only_lint(command):
    """True when every step of `command` other than a `cd` is a lint step, a format check or a lint script, there is
    at least one, and none runs a test. A step that does not say what it ran (`make check`, `echo`) makes it False.
    A joined check of several parts is judged part by part."""
    parts = check_parts.part_commands(command)
    if parts is not None:
        return all(runs_only_lint(part_command) for _name, part_command in parts)

    parsed = bash_ast.read_command(command)
    if not parsed.readable or not _joined_by_and_alone(parsed) or check_scope.runs_tests(command):
        return False

    steps = [command_after_wrappers(list(statement.all_words)) for statement in parsed.statements]
    checks = [words for words in steps if words[:1] != ["cd"]]
    return bool(checks) and all(
        words and (is_lint_step(words) or _is_format_check_step(words) or _step_names_lint_script(words))
        for words in checks
    )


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
