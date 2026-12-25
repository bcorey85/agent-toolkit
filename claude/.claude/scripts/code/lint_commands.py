"""The lint command of a repo: its own lint script, its Makefile's `lint` target, or `ruff check`."""

import pathlib
import re
import shlex
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent.parent / "lib")]

import makefile_text
from launched_command import command_after_wrappers, wrapper_chain

REPO_LINT_SCRIPTS = ("tests/lint.sh", "scripts/lint.sh")
RUFF_CONFIG_FILES = ("ruff.toml", ".ruff.toml")
LINT_TARGET = "lint"
PYTHON_LINT_IN_SCRIPT = re.compile(r"\b(?:ruff|flake8|pylint)\b")


def repo_lint_script(repo_dir):
    """The repo's own Python lint script relative to `repo_dir`, else None. Requires the script to invoke a Python
    linter (ruff, flake8, pylint)."""
    for rel in REPO_LINT_SCRIPTS:
        script = repo_dir / rel
        if not script.is_file():
            continue
        if PYTHON_LINT_IN_SCRIPT.search(script.read_text(errors="replace")):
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


def discovered_python_lint_command(repo_dir, runner):
    """Whole-repo Python lint for check discovery: None when Makefile defines `lint` (run as its own part), else
    `bash <lint_script>`, else `ruff_check_command`."""
    if makefile_lint_command(repo_dir):
        return None
    lint_script = repo_lint_script(repo_dir)
    if lint_script:
        return f"bash {lint_script}"
    return ruff_check_command(repo_dir, runner)
