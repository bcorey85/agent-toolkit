"""Choosing the lint command for a repo or plan phase: repo lint scripts, ruff check, Makefile lint, and
plan-listed lint commands. Shared by code/gate_commands.py and code/check_discovery.py."""

import pathlib
import re
import shlex
import sys

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(SCRIPTS_DIR / "lib"), str(SCRIPTS_DIR / "code")]

import check_scope
import makefile_text
import memory_cap_scope
import script_utils
from launched_command import SHELL_INTERPRETERS, interpreter_family, resolved_command_words, script_operand_index

REPO_LINT_SCRIPTS = ("tests/lint.sh", "scripts/lint.sh")
RUFF_CONFIG_FILES = ("ruff.toml", ".ruff.toml")
PYTHON_LINT_PROGRAMS = {"flake8", "pylint"}
LINT_TARGET = "lint"
PYTHON_LINT_IN_SCRIPT = re.compile(r"\b(?:ruff|flake8|pylint)\b")
SCRIPT_ACCEPTS_ARGS = re.compile(r"\$(?:@|\*|#|1\b|\{@|\{\*|\{1\b)")
LINT_SCRIPT_SUFFIXES = (".sh", ".py")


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


def runs_cargo(command):
    """True when a step of the command runs cargo once its wrappers are peeled."""
    return any(pathlib.PurePosixPath(words[0]).name == "cargo" for words in resolved_command_words(command))


def takes_listed_lint_command(command, repo_dir):
    """True when a plan-listed command is a scoped lint command the coder gate should keep."""
    if check_scope.runs_tests(command) or runs_cargo(command):
        return False
    if not check_scope.is_readable(command) or check_scope.runs_whole_check(command, str(repo_dir)):
        return False
    return check_scope.is_check(command) or _names_lint_script(command)


def covers_python_lint(command):
    """True when `command` replaces derived Python lint."""
    return _names_lint_script(command) or any(_is_python_lint_step(words) for words in resolved_command_words(command))


def listed_lint_commands(repo_dir, listed, *, include_changed_tests=False):
    """(kept listed lint commands, whether derived Python lint should still run)."""
    kept = [
        command
        for command in listed
        if takes_listed_lint_command(command, repo_dir)
        and (not include_changed_tests or not memory_cap_scope.whole_verification_command(command, str(repo_dir)))
    ]
    derives_python_lint = not any(covers_python_lint(command) for command in kept)
    return kept, derives_python_lint
