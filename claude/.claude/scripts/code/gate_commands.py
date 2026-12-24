"""Gate commands of a phase: lint, type checks and the tests of the files the phase changed or added."""

import functools
import json
import pathlib
import re
import shlex
import shutil
import sys
from typing import NamedTuple

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(SCRIPTS_DIR / "lib"), str(SCRIPTS_DIR / "code")]
import check_scope
import django_manage
import gate_env
import lint_commands
import plan_format
import pytest_config
import script_utils
import whole_suite_steps
from source_paths import SCRIPT_SUFFIXES, is_code_path, is_runnable_test_file

# The plan argument that stands for a task with no plan file.
NO_PLAN = "-"
# The lock file that names a package manager, then the program that runs a package script.
PACKAGE_MANAGERS = (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("package-lock.json", "npm"))
DEFAULT_PACKAGE_MANAGER = "npm"
TYPECHECK_SCRIPTS = ["typecheck", "type-check", "check-types", "tsc"]
PYTHON_RUNNERS = (
    ("uv.lock", ["uv", "run"]),
    ("poetry.lock", ["poetry", "run"]),
    ("pdm.lock", ["pdm", "run"]),
    ("Pipfile.lock", ["pipenv", "run"]),
)
# `manage.py test` asks before it deletes a test database a killed run left behind; the gate has no one to answer.
NO_INPUT_OPTIONS = {"--noinput", "--no-input"}


def is_test_command(command, repo):
    """Whether `command` runs tests or a whole test suite; a phase gate leaves such a command to the close."""
    return check_scope.runs_tests(command) or whole_suite_steps.whole_verification_command(command, str(repo))


def nearest_directory_with(repo_dir, rel_path, manifest_name):
    manifest = script_utils.nearest_file_upward((repo_dir / rel_path).parent, manifest_name, repo_dir)
    return manifest.parent if manifest else None


def lock_file_manager(folder):
    """The program the lock file in `folder` names (pnpm-lock.yaml, yarn.lock, package-lock.json), else None."""
    for lock_file, program in PACKAGE_MANAGERS:
        if (folder / lock_file).is_file():
            return program
    return None


def package_manager(folder):
    """The program that runs a package script, by the lock file in the folder, else npm."""
    return lock_file_manager(folder) or DEFAULT_PACKAGE_MANAGER


def nested_package_manager(repo_dir, package_dir):
    """The package manager of the lock file in `package_dir`, else the repo root's."""
    return lock_file_manager(package_dir) or package_manager(repo_dir)


def package_script_command(manager, package_rel, arguments):
    # `<manager> [<folder flag> <dir>] <arguments>`: one simple command, with no `cd` before it.
    if not package_rel:
        return f"{manager} {arguments}"
    folder_flag = check_scope.PACKAGE_FOLDER_FLAGS[manager][0]
    return f"{manager} {folder_flag} {shlex.quote(package_rel)} {arguments}"


def launched_binary(manager, binary_command):
    # The manager's launcher and the binary: `exec -- tool ...`, `exec tool ...` or `run tool ...`.
    launcher = " ".join(check_scope.PACKAGE_BINARY_LAUNCHERS[manager])
    return f"{launcher} {binary_command}"


def package_binary_command(manager, package_rel, binary_command):
    # A dependency's binary: `npm exec -- tool ...`, `pnpm exec tool ...` or `yarn run tool ...`, with the folder flag
    # in a package folder. None for npm in a subfolder: `npm --prefix <dir> exec` runs the binary in the caller's
    # folder, not <dir>. A caller that needs one simple command with no `cd` (the phase gate) runs that package only
    # through its scripts; package_folder_binary_command changes into the folder instead.
    if manager == "npm" and package_rel:
        return None
    return package_script_command(manager, package_rel, launched_binary(manager, binary_command))


def package_folder_binary_command(manager, package_rel, binary_command):
    """The step that runs a dependency's binary in the package folder `package_rel`. For npm in a subfolder, where
    `npm --prefix <dir> exec` runs the binary in the caller's folder, the step changes into the folder in a subshell."""
    command = package_binary_command(manager, package_rel, binary_command)
    if command:
        return command
    return f"(cd {shlex.quote(package_rel)} && {manager} {launched_binary(manager, binary_command)})"


def typecheck_script_name(scripts):
    """The name of the package script that type-checks, or None."""
    return next((name for name in TYPECHECK_SCRIPTS if name in scripts), None)


def missing_typecheck_notes(repo_dir, paths):
    """A line for each package of the changed script files in `paths` that has a tsconfig.json and no script that
    type-checks. No command is guessed: a plain `tsc` fails on packages such as Nuxt's that it cannot read."""
    script_paths = [path for path in paths if path.endswith(SCRIPT_SUFFIXES)]
    package_dirs = {nearest_directory_with(repo_dir, path, "package.json") for path in script_paths}
    notes = []
    for package_dir in sorted(package_dirs - {None}):
        scripts = json.loads((package_dir / "package.json").read_text()).get("scripts", {})
        if typecheck_script_name(scripts) or not (package_dir / "tsconfig.json").is_file():
            continue
        package_rel = script_utils.directory_relative_to(repo_dir, package_dir) or "the root package"
        notes.append(
            f"no type check ran for {package_rel}: it has a tsconfig.json and no type-check script. Run the strictest "
            f"type check that works there over the changed files and their callers, compare its errors with the same "
            f"run on the whole base, and fix each new one. An old error does not hold the phase; list it in your stop."
        )
    return notes


def js_test_runner(dependencies, scripts):
    """(the runner a package's dependencies name: `vitest run`, `jest` or None, whether its tests run under jest)."""
    runner = "vitest run" if "vitest" in dependencies else "jest" if "jest" in dependencies else None
    # With no runner dependency, a test script that names jest or react-scripts runs jest through a wrapper.
    wraps_jest = runner is None and re.search(r"\b(?:jest|react-scripts)\b", scripts.get("test", "")) is not None
    return runner, runner == "jest" or wraps_jest


def script_package_commands(repo_dir, package_dir, paths):
    package_json = json.loads((package_dir / "package.json").read_text())
    scripts = package_json.get("scripts", {})
    dependencies = {**package_json.get("dependencies", {}), **package_json.get("devDependencies", {})}
    package_rel = script_utils.directory_relative_to(repo_dir, package_dir)
    manager = nested_package_manager(repo_dir, package_dir)
    relative_paths = [str((repo_dir / path).relative_to(package_dir)) for path in paths]
    commands = []

    typecheck_name = typecheck_script_name(scripts)
    if typecheck_name:
        commands.append(package_script_command(manager, package_rel, f"run {typecheck_name}"))

    source_suffixes = sorted({pathlib.Path(p).suffix for p in relative_paths if p.endswith(SCRIPT_SUFFIXES)})
    if ("eslint" in dependencies or "lint" in scripts) and source_suffixes:
        eslint_command = "eslint {files:" + ",".join(source_suffixes) + "}"
        commands.append(package_binary_command(manager, package_rel, eslint_command))
    commands = [command for command in commands if command]

    # A change with no script file in the package (a Python file under a folder that holds a package.json) has no
    # script test to derive.
    if not any(p.endswith(SCRIPT_SUFFIXES) for p in relative_paths):
        return commands

    # Only jest runs a file under __tests__/ that is not test-named.
    runner, runs_jest = js_test_runner(dependencies, scripts)
    test_paths = [p for p in relative_paths if p.endswith(SCRIPT_SUFFIXES) and is_runnable_test_file(p, runs_jest)]
    placeholder = "jest-tests" if runs_jest else "tests"
    scope = " ".join(shlex.quote(p) for p in test_paths) or "{" + placeholder + ":" + ",".join(SCRIPT_SUFFIXES) + "}"
    runner_command = package_binary_command(manager, package_rel, f"{runner} {scope}") if runner else None
    if runner_command:
        commands.append(runner_command)
    elif "test" in scripts:
        # pnpm passes a `--` through to the script, so the script would read the files as non-filters; npm and yarn
        # drop it.
        separator = "" if manager == "pnpm" else "-- "
        commands.append(package_script_command(manager, package_rel, f"test {separator}{scope}"))
    return commands


manage_py_words = django_manage.manage_py_words
nearest_manage_script = django_manage.nearest_manage_script


def project_venv_runner(repo_dir):
    # The `-m` runner of the first project virtualenv that holds a python, else None.
    for venv in gate_env.VENV_FOLDERS:
        if (repo_dir / venv / "bin/python").is_file():
            return [f"{venv}/bin/python", "-m"]
    return None


def project_python_runner(repo_dir, env=None):
    # The runner the repo's lock file or virtualenv names, or None when it names none. A lock file's runner counts only
    # when the program is on the PATH gate_env.toolchain_env gives for `env` (the gate's environment; default
    # os.environ); otherwise the project virtualenv runs them. With
    # neither, the lock file's runner stays, so the run names the missing program.
    venv_runner = project_venv_runner(repo_dir)
    for lock_file, runner in PYTHON_RUNNERS:
        if not (repo_dir / lock_file).is_file():
            continue
        if venv_runner is None:
            return runner
        check_path = gate_env.toolchain_env(repo_dir, env).get("PATH")
        if shutil.which(runner[0], path=check_path):
            return runner
        return venv_runner
    return venv_runner


def django_test_label(test_path, manage_dir):
    # The dotted module of a test file, from the folder that holds manage.py.
    relative_path = pathlib.PurePosixPath(test_path).relative_to(manage_dir)
    return ".".join(relative_path.with_suffix("").parts)


def _join_shell_words(words):
    parts = []
    for word in words:
        if script_utils.ENV_ASSIGNMENT_NAME.match(word):
            name, _, value = word.partition("=")
            parts.append(f"{name}={shlex.quote(value)}")
        else:
            parts.append(shlex.quote(word))
    return " ".join(parts)


def python_test_command(runner, test_paths, django_options, manage_script="manage.py", repo_dir=None):
    # pytest on the changed test files, or, when django_options is a list, `<manage_script> test` on the dotted labels
    # of the ones under the manage script's folder, labels before options. A Django phase that names no test file
    # there gives no test command: `manage.py test` with no label runs the whole suite, which the gate blocks.
    if django_options is None:
        scope = " ".join(shlex.quote(p) for p in test_paths) or "{tests:.py}"
        return f"{_join_shell_words([*runner, 'pytest'])} {scope}"

    manage_dir = pathlib.PurePosixPath(manage_script).parent
    labeled_paths = [path for path in test_paths if pathlib.PurePosixPath(path).is_relative_to(manage_dir)]
    if not labeled_paths:
        return None

    if repo_dir is not None:
        manage_words = manage_py_words(repo_dir, runner, manage_script)
        if manage_words is None:
            return None
    else:
        python_words = runner[:-1] if runner[-1:] == ["-m"] else [*runner, "python"]
        manage_words = [*python_words, manage_script]
    labels = [django_test_label(path, manage_dir) for path in labeled_paths]
    prompt_options = [] if NO_INPUT_OPTIONS & set(django_options) else ["--noinput"]
    return _join_shell_words([*manage_words, "test", *labels, *django_options, *prompt_options])


def runner_script_commands(repo_dir, python_paths):
    """Named tests for repos with a runner script but no Python test config."""
    runner = repo_dir / "tests" / check_scope.TEST_RUNNER_SCRIPT
    if not runner.is_file():
        return []

    names = [
        pathlib.PurePosixPath(path).name
        for path in python_paths
        if pathlib.PurePosixPath(path).parent == pathlib.PurePosixPath("tests/scripts") and is_runnable_test_file(path)
    ]
    return [shlex.join(["python3", f"tests/{check_scope.TEST_RUNNER_SCRIPT}", *names])] if names else []


def python_commands(
    repo_dir,
    paths,
    listed_runner=None,
    listed_django=None,
    phase_lists_pytest=False,
    *,
    derives_lint=True,
    env=None,
):
    # Tests run through the phase's listed runner, else the repo's lock file or virtualenv, else python3. Ruff runs
    # through the same runner, except a bare system python, where ruff is usually its own program. The tests are
    # `manage.py test` when the phase lists one, or when a manage.py sits at the root or above the phase's Python
    # files, no pytest-django settings sit beside it or at the root and the phase lists no pytest command; otherwise
    # pytest.
    python_paths = [p for p in paths if p.endswith(".py")]
    manage_script = nearest_manage_script(repo_dir, python_paths)
    has_config = any((repo_dir / name).is_file() for name in ("pyproject.toml", "pytest.ini", "setup.cfg", "manage.py"))
    if not python_paths:
        return []

    runner = listed_django.runner if listed_django else listed_runner
    if runner is None:
        runner = project_python_runner(repo_dir, env) or ["python3", "-m"]
    lint_command = lint_commands.python_lint_command(repo_dir, runner) if derives_lint else None
    commands = [lint_command] if lint_command else []

    if not (has_config or manage_script):
        return commands + runner_script_commands(repo_dir, python_paths)

    django_options = None
    if listed_django:
        django_options = listed_django.test.options
        manage_script = django_manage.resolve_listed_manage(repo_dir, listed_django.test.script, manage_script, runner)
    elif not phase_lists_pytest and manage_script:
        manage_dir = (repo_dir / manage_script).parent
        if not pytest_config.has_django_settings(repo_dir) and not pytest_config.has_django_settings(manage_dir):
            django_options = []

    discovers_django_tests = django_options is not None
    test_paths = [p for p in python_paths if is_runnable_test_file(p, discovers_django_tests=discovers_django_tests)]
    test_command = python_test_command(runner, test_paths, django_options, manage_script, repo_dir=repo_dir)
    if test_command:
        commands.append(test_command)
    return commands


ALL_TESTS = ("--tests",)


def test_directory_target(crate_dir, parts):
    # A helper in a directory without main.rs can be included by any test target.
    if len(parts) == 2 or parts[2:] == ("main",) or (crate_dir / parts[0] / parts[1] / "main.rs").is_file():
        return "--test", parts[1]
    return ALL_TESTS


def cargo_targets(crate_dir, parts):
    """The `cargo test` target arguments for a path, or () when it has no test run. Keep each named flag with its
    value."""
    folder = parts[0] if len(parts) >= 2 else None
    if folder == "tests":
        return test_directory_target(crate_dir, parts)
    if parts[:2] == ("src", "bin") and len(parts) > 2:
        return "--bin", parts[2]
    # Examples, benchmarks, manifests and files outside the target folders are linted, not tested.
    if folder != "src":
        return ()

    # Unit tests live in main.rs and binary-only modules too.
    return ("--lib", "--bins") if (crate_dir / "src/lib.rs").is_file() else ("--bins",)


def targets_by_crate(repo_dir, paths):
    by_crate = {}
    for path in paths:
        rust_file = path.endswith(".rs")
        if not rust_file and pathlib.PurePosixPath(path).name != "Cargo.toml":
            continue
        crate = nearest_directory_with(repo_dir, path, "Cargo.toml")
        if crate is None:
            continue
        parts = (repo_dir / path).relative_to(crate).with_suffix("").parts if rust_file else ()
        test_args = cargo_targets(crate, parts)
        # A crate is recorded with no test arguments too: its Clippy run is still owed.
        tests = by_crate.setdefault(crate, {})
        if test_args:
            tests[test_args] = None
    return by_crate


def cargo_commands(repo_dir, paths, derives_tests):
    commands = []
    for crate, tests in targets_by_crate(repo_dir, paths).items():
        crate_rel = script_utils.directory_relative_to(repo_dir, crate)
        manifest = ["--manifest-path", f"{crate_rel}/Cargo.toml"] if crate_rel else []
        lint = shlex.join(["cargo", "clippy", "--all-targets", *manifest, "--", "-D", "warnings"])
        commands.append(lint)
        if not derives_tests:
            continue
        # When a shared helper selects `--tests`, drop narrower derived test commands for this crate.
        test_runs = [ALL_TESTS] if ALL_TESTS in tests else tests
        for args in test_runs:
            commands.append(shlex.join(["cargo", "test", *args, *manifest]))
    return commands


def derive_gate_commands_for(repo_dir, paths, listed, env=None):
    """The lint, type-check and test commands for the changed `paths`. The plan's `listed` commands give their lint
    and type checks, and the runner, variables and options of their test commands, which never run."""
    by_package = {}
    for path in paths:
        package_dir = nearest_directory_with(repo_dir, path, "package.json")
        if package_dir is not None:
            by_package.setdefault(package_dir, []).append(path)

    commands = []
    for package_dir, package_paths in by_package.items():
        commands += script_package_commands(repo_dir, package_dir, package_paths)
    commands += cargo_commands(repo_dir, paths, derives_tests=True)
    commands += [
        command for command in listed if check_scope.runs_cargo(command) and not is_test_command(command, repo_dir)
    ]
    listed_lint, derives_python_lint = lint_commands.listed_lint_commands(repo_dir, listed)
    phase_lists_pytest, listed_runner = check_scope.listed_pytest(listed)
    read_django = functools.partial(django_manage.repo_django_invocation, repo_dir)
    django_candidates = map(read_django, listed)
    listed_django = next(filter(None, django_candidates), None)
    commands += python_commands(
        repo_dir,
        paths,
        listed_runner,
        listed_django,
        phase_lists_pytest,
        derives_lint=derives_python_lint,
        env=env,
    )
    commands += [command for command in listed_lint if command not in commands]
    return commands


def _listed_commands(repo_dir, plan, phase):
    # The phase's listed commands, or the whole plan's when it has no entry for the phase.
    if plan == NO_PLAN:
        return []
    plan_lines = (repo_dir / plan).read_text().splitlines()
    section = plan_format.phase_text(plan_lines, phase)
    phase_section = section if section is not None else "\n".join(plan_lines)
    return plan_format.verification_commands(phase_section, repo_dir)


def go_test_commands(repo_dir, paths):
    """Use the current-package test command for each changed package inside a Go module."""
    packages = dict.fromkeys(
        (repo_dir / path).parent
        for path in paths
        if path.endswith(".go") and nearest_directory_with(repo_dir, path, "go.mod")
    )
    return [
        f"cd {shlex.quote(str(package.relative_to(repo_dir)))} && go test ."
        for package in packages
        if any(package.glob("*.go"))
    ]


class GateCommands(NamedTuple):
    """The commands of one phase check, and what they leave out."""

    commands: list
    dropped: list
    left_for_close: list
    changed_code: list
    lint_notes: list

    def untested_code(self, commands):
        """The changed code files when none of `commands` runs a test, else none."""
        if any(check_scope.runs_tests(command) for command in commands):
            return []
        return self.changed_code

    def notes(self, commands):
        """The lines that say what a run of `commands` leaves untested or unrun."""
        lines = [f"plan test command left for the close: {command}" for command in self.left_for_close]
        lines += [f"left out, runs a whole suite: {command}" for command in self.dropped]
        lines += self.lint_notes
        untested = self.untested_code(commands)
        if untested:
            lines.append("no tests ran; changed code files: " + ", ".join(untested))
        return lines


def changed_gate_commands(repo_dir, base, plan=NO_PLAN, phase=None, env=None):
    """The GateCommands of the actual diff against `base`."""
    from coder_gate_commands import fill_files

    changed = script_utils.changed_files(repo_dir, base, with_deleted=True)
    paths = [path for path in changed if (repo_dir / path).is_file()]
    listed = _listed_commands(repo_dir, plan, phase)
    derived = derive_gate_commands_for(repo_dir, paths, listed, env)
    derived += go_test_commands(repo_dir, changed)
    lint_notes = []
    for index, command in enumerate(derived):
        if command in listed and lint_commands.takes_listed_lint_command(command, repo_dir):
            narrowed = lint_commands.narrowed_lint(command, repo_dir, changed)
            derived[index] = narrowed.command
            if narrowed.note:
                lint_notes.append(narrowed.note)
    lint_notes += missing_typecheck_notes(repo_dir, paths)
    runnable = filter(None, derived)
    filled = [fill_files(command, str(repo_dir), paths=paths) for command in runnable]

    # Clippy lints every target of the changed crate, which reads as a whole-package run.
    clippy = cargo_commands(repo_dir, paths, derives_tests=False)
    commands, dropped = [], []
    for command in dict.fromkeys(filter(None, filled)):
        if command not in clippy and whole_suite_steps.whole_verification_command(command, str(repo_dir)):
            dropped.append(command)
        else:
            commands.append(command)

    left_for_close = [command for command in listed if is_test_command(command, repo_dir)]
    changed_code = sorted(path for path in changed if is_code_path(path))
    return GateCommands(commands, dropped, left_for_close, changed_code, lint_notes)
