"""Gate commands derived from a phase section: what to run for the files the phase names."""

import functools
import json
import os
import pathlib
import re
import shlex
import shutil
import sys

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(SCRIPTS_DIR / "lib"), str(SCRIPTS_DIR / "code")]
import check_scope
import django_manage
import gate_env
import memory_cap_scope
import plan_format
import pytest_config
import script_utils
from launched_command import resolved_command_words, script_operand_index
from source_paths import SCRIPT_SUFFIXES, is_runnable_test_file

# The plan argument that stands for a task with no plan file.
NO_PLAN = "-"
UNKNOWN_FAMILY = "unknown"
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
ENV_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
# `manage.py test` asks before it deletes a test database a killed run left behind; the gate has no one to answer.
NO_INPUT_OPTIONS = {"--noinput", "--no-input"}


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
    return f"{manager} {check_scope.PACKAGE_FOLDER_FLAGS[manager]} {shlex.quote(package_rel)} {arguments}"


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


def js_test_runner(dependencies, scripts):
    """(the runner a package's dependencies name: `vitest run`, `jest` or None, whether its tests run under jest)."""
    runner = "vitest run" if "vitest" in dependencies else "jest" if "jest" in dependencies else None
    # With no runner dependency, a test script that names jest or react-scripts runs jest through a wrapper.
    wraps_jest = runner is None and re.search(r"\b(?:jest|react-scripts)\b", scripts.get("test", "")) is not None
    return runner, runner == "jest" or wraps_jest


def script_package_commands(repo_dir, package_dir, paths, derives_tests):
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
    elif (package_dir / "tsconfig.json").is_file():
        commands.append(package_binary_command(manager, package_rel, "tsc --noEmit"))

    source_suffixes = sorted({pathlib.Path(p).suffix for p in relative_paths if p.endswith(SCRIPT_SUFFIXES)})
    if ("eslint" in dependencies or "lint" in scripts) and source_suffixes:
        eslint_command = "eslint {files:" + ",".join(source_suffixes) + "}"
        commands.append(package_binary_command(manager, package_rel, eslint_command))
    commands = [command for command in commands if command]

    if not derives_tests:
        return commands

    # A phase that names no script file in the package (a Python file under a folder that holds a package.json) has
    # no script test to derive.
    if not any(p.endswith(SCRIPT_SUFFIXES) for p in relative_paths):
        return commands

    # With no test file named, the gate runs the test files the coder changed. Only jest runs a file under __tests__/
    # that is not test-named.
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


wrapper_shell = django_manage.wrapper_shell
is_python_manage_script = django_manage.is_python_manage_script
subfolder_python_manage_scripts = django_manage.subfolder_python_manage_scripts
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
    # when the program is on the PATH gate_env.check_env gives for `env` (the gate's environment; default os.environ);
    # otherwise the project virtualenv runs them. With
    # neither, the lock file's runner stays, so the run names the missing program.
    venv_runner = project_venv_runner(repo_dir)
    for lock_file, runner in PYTHON_RUNNERS:
        if not (repo_dir / lock_file).is_file():
            continue
        if venv_runner is None:
            return runner
        check_path = gate_env.check_env(repo_dir, env).get("PATH")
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
        if ENV_ASSIGNMENT.match(word):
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


REPO_LINT_SCRIPTS = ("tests/lint.sh", "scripts/lint.sh")
RUFF_CONFIG_FILES = ("ruff.toml", ".ruff.toml")


def repo_lint_script(repo_dir):
    """The repo's own lint script relative to `repo_dir`, else None."""
    for rel in REPO_LINT_SCRIPTS:
        if (repo_dir / rel).is_file():
            return rel
    return None


def ruff_check_command(repo_dir, runner):
    """`ruff check` through the runner (a bare system python gets none: ruff is usually its own program) when the
    repo configures ruff (ruff.toml, .ruff.toml, or pyproject.toml naming ruff), else None."""
    has_ruff_toml = any((repo_dir / name).is_file() for name in RUFF_CONFIG_FILES)
    pyproject = repo_dir / "pyproject.toml"
    if not has_ruff_toml and not (pyproject.is_file() and "ruff" in pyproject.read_text()):
        return None

    program_words = [word for word in runner if not ENV_ASSIGNMENT.match(word)]
    runs_system_python = program_words[:1] in (["python"], ["python3"])
    ruff_runner = [] if runs_system_python else runner
    return shlex.join([*ruff_runner, "ruff", "check"])


def python_lint_command(repo_dir, runner):
    """The repo's declared lint script (`bash <script> {files:.py}`), else `ruff check --force-exclude {files:.py}`
    when configured, else None."""
    lint_script = repo_lint_script(repo_dir)
    if lint_script:
        return f"bash {lint_script} {{files:.py}}"
    ruff_command = ruff_check_command(repo_dir, runner)
    return f"{ruff_command} --force-exclude {{files:.py}}" if ruff_command else None


def runner_script_commands(repo_dir, python_paths, derives_tests, *, derives_lint=True, env=None):
    """File-scoped repo lint and the named tests for repos with a runner script but no Python test config."""
    commands = []
    if derives_lint:
        runner_env = project_python_runner(repo_dir, env) or ["python3", "-m"]
        lint_command = python_lint_command(repo_dir, runner_env)
        if lint_command:
            commands.append(lint_command)
    runner = repo_dir / "tests" / check_scope.TEST_RUNNER_SCRIPT
    if not derives_tests or not runner.is_file():
        return commands

    names = [
        pathlib.PurePosixPath(path).name
        for path in python_paths
        if pathlib.PurePosixPath(path).parent == pathlib.PurePosixPath("tests/scripts") and is_runnable_test_file(path)
    ]
    if names:
        commands.append(shlex.join(["python3", f"tests/{check_scope.TEST_RUNNER_SCRIPT}", *names]))
    return commands


def python_commands(
    repo_dir,
    paths,
    listed_runner=None,
    listed_django=None,
    phase_lists_pytest=False,
    *,
    derives_tests,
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

    if not (has_config or manage_script):
        return runner_script_commands(repo_dir, python_paths, derives_tests, derives_lint=derives_lint, env=env)

    django_options = None
    if listed_django:
        listed_runner = listed_django.runner
        django_options = listed_django.test.options
        manage_script = django_manage.resolve_listed_manage(
            repo_dir, listed_django.test.script, manage_script, listed_runner
        )
    elif not phase_lists_pytest and manage_script:
        manage_dir = (repo_dir / manage_script).parent
        if not pytest_config.has_django_settings(repo_dir) and not pytest_config.has_django_settings(manage_dir):
            django_options = []

    runner = listed_runner if listed_runner is not None else project_python_runner(repo_dir, env)
    if runner is None:
        runner = ["python3", "-m"]
    lint_command = python_lint_command(repo_dir, runner) if derives_lint else None
    commands = [lint_command] if lint_command else []

    if not derives_tests:
        return commands

    discovers_django_tests = django_options is not None
    test_paths = [p for p in python_paths if is_runnable_test_file(p, discovers_django_tests=discovers_django_tests)]
    test_command = python_test_command(runner, test_paths, django_options, manage_script, repo_dir=repo_dir)
    if test_command:
        commands.append(test_command)
    return commands


TARGET_DIRECTORIES = {
    "tests": ("--test", "--tests"),
    "examples": ("--example", "--examples"),
    "benches": ("--bench", "--benches"),
}
ALL_TESTS = ("--tests",)


def directory_target(crate_dir, parts):
    # A helper in a directory without main.rs can be included by any target in that family.
    single, all_targets = TARGET_DIRECTORIES[parts[0]]
    if len(parts) == 2 or parts[2:] == ("main",) or (crate_dir / parts[0] / parts[1] / "main.rs").is_file():
        return single, parts[1]
    return (all_targets,)


def cargo_targets(crate_dir, parts):
    """Clippy target groups and optional test arguments for a path. Keep each named flag with its value."""
    folder = parts[0] if len(parts) >= 2 else None
    if folder in TARGET_DIRECTORIES:
        target = directory_target(crate_dir, parts)
        # Examples and benchmarks are linted, not tested.
        return (target,), target if folder == "tests" else ()
    if parts[:2] == ("src", "bin") and len(parts) > 2:
        binary = ("--bin", parts[2])
        return (binary, ALL_TESTS), binary

    # Unit tests live in main.rs and binary-only modules too. Clippy needs --tests for #[cfg(test)].
    # Manifests and files outside the target folders get the same lint, but no test run.
    units = ("--lib", "--bins") if (crate_dir / "src/lib.rs").is_file() else ("--bins",)
    clippy = tuple((flag,) for flag in (*units, *ALL_TESTS))
    return clippy, units if folder == "src" else ()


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
        lint_targets, test_args = cargo_targets(crate, parts)
        clippy, tests = by_crate.setdefault(crate, ({}, {}))
        for target in lint_targets:
            clippy[target] = None
        if test_args:
            tests[test_args] = None
    return by_crate


def scoped_clippy_commands(repo_dir, paths):
    return cargo_commands(repo_dir, paths, derives_tests=False, targeted=True)


def cargo_commands(repo_dir, paths, derives_tests, *, targeted=False):
    # Scoped Clippy runs precede all tests. Otherwise run Clippy and tests together for each crate.
    scoped = []
    commands = []
    for crate, (clippy, tests) in targets_by_crate(repo_dir, paths).items():
        crate_rel = script_utils.directory_relative_to(repo_dir, crate)
        manifest = ["--manifest-path", f"{crate_rel}/Cargo.toml"] if crate_rel else []
        flags = [arg for target in clippy for arg in target] if targeted else ["--all-targets"]
        lint = shlex.join(["cargo", "clippy", *flags, *manifest, "--", "-D", "warnings"])
        if targeted:
            scoped.append(lint)
        else:
            commands.append(lint)
        if not derives_tests:
            continue
        # When a shared helper selects `--tests`, drop narrower derived test commands for this crate.
        test_runs = [ALL_TESTS] if ALL_TESTS in tests else tests
        for args in test_runs:
            commands.append(shlex.join(["cargo", "test", *args, *manifest]))
    return scoped + commands


PYTHON_LINT_PROGRAMS = {"flake8", "pylint"}


def _names_lint_script(command):
    for words in resolved_command_words(command):
        index = script_operand_index(words)
        if index is None:
            continue
        operand = words[index]
        if (index > 0 or "/" in operand) and "lint" in pathlib.PurePosixPath(operand).name.lower():
            return True
    return False


def _is_python_lint_step(words):
    program = pathlib.PurePosixPath(words[0]).name.lower()
    if program == "ruff":
        return "check" in words[1:]
    if program in PYTHON_LINT_PROGRAMS:
        return True
    return program == "make" and "lint" in words[1:]


def takes_listed_lint_command(command, repo_dir):
    if check_scope.runs_tests(command) or runs_cargo(command):
        return False
    if not check_scope.is_readable(command) or check_scope.runs_whole_check(command, str(repo_dir)):
        return False
    return check_scope.is_check(command) or _names_lint_script(command)


def _covers_python_lint(command):
    return _names_lint_script(command) or any(_is_python_lint_step(words) for words in resolved_command_words(command))


def takes_listed_test_command(command, repo_dir):
    # A listed test command the gate can store: `coder_gate.py set` refuses one that runs a whole suite, except the
    # repo's declared quality check, which listed_declared_check adds on its own.
    listed_django = django_manage.repo_django_invocation(repo_dir, command)
    if listed_django is not None and not listed_django.test.targeted:
        return False
    return check_scope.runs_tests(command) and not check_scope.runs_whole_check(command, str(repo_dir))


def runs_cargo(command):
    # True when a step of the command runs cargo once its wrappers are peeled: `cd crate && cargo test`,
    # `CARGO_BUILD_JOBS=4 cargo check`, `nice -n 19 env CARGO_BUILD_JOBS=4 cargo nextest run`. False for text the
    # shell splitter cannot read.
    return any(pathlib.PurePosixPath(words[0]).name == "cargo" for words in resolved_command_words(command))


def test_command_families(command):
    # The runner families a listed test command runs: "js", "python" or "cargo", read from its text. A command that
    # names none of them, such as `make test-consistency` or `just test`, is the UNKNOWN_FAMILY.
    return check_scope.runner_family(command) or {UNKNOWN_FAMILY}


def derive_gate_commands(repo_dir, phase_section, env=None):
    # Listed scoped tests suppress derived tests for their runner families; an unknown family suppresses all three.
    # Listed Django commands may be rewritten to resolve a shell wrapper.
    # A listed command equal to the repo's declared quality check is added last, verbatim.
    # Listed cargo commands replace the derived ones; when none of them runs clippy, a clippy scoped to the named
    # files' targets runs before them.
    paths = plan_format.named_paths(phase_section, repo_dir)
    listed = plan_format.verification_commands(phase_section, repo_dir)
    return derive_gate_commands_for(repo_dir, paths, listed, env)


def derive_gate_commands_for(repo_dir, paths, listed, env=None, *, include_changed_tests=False):
    # The gate commands for the named `paths` and the phase's `listed` commands, by the rules of derive_gate_commands.
    by_package = {}
    for path in paths:
        package_dir = nearest_directory_with(repo_dir, path, "package.json")
        if package_dir is not None:
            by_package.setdefault(package_dir, []).append(path)

    python_paths = [path for path in paths if path.endswith(".py")]
    listed_tests = [
        django_manage.resolved_listed_manage_command(repo_dir, command, python_paths)
        for command in listed
        if takes_listed_test_command(command, repo_dir)
        and (not include_changed_tests or not memory_cap_scope.whole_verification_command(command, str(repo_dir)))
    ]
    listed_families = set().union(*(test_command_families(command) for command in listed_tests))
    derives_js_tests = include_changed_tests or not listed_families & {"js", UNKNOWN_FAMILY}
    derives_python_tests = include_changed_tests or not listed_families & {"python", UNKNOWN_FAMILY}
    derives_cargo_tests = not listed_families & {"cargo", UNKNOWN_FAMILY}

    commands = []
    for package_dir, package_paths in by_package.items():
        commands += script_package_commands(repo_dir, package_dir, package_paths, derives_js_tests)
    listed_cargo = [
        command
        for command in listed
        if runs_cargo(command) and not memory_cap_scope.whole_verification_command(command, str(repo_dir))
    ]
    lists_clippy = any(check_scope.runs_cargo_clippy(command) for command in listed_cargo)
    if include_changed_tests:
        commands += list(dict.fromkeys([*cargo_commands(repo_dir, paths, True, targeted=True), *listed_cargo]))
    elif not listed_cargo:
        commands += cargo_commands(repo_dir, paths, derives_cargo_tests)
    elif lists_clippy:
        commands += listed_cargo
    else:
        commands += scoped_clippy_commands(repo_dir, paths) + listed_cargo
    listed_lint = [
        command
        for command in listed
        if takes_listed_lint_command(command, repo_dir)
        and (not include_changed_tests or not memory_cap_scope.whole_verification_command(command, str(repo_dir)))
    ]
    derives_python_lint = not any(_covers_python_lint(command) for command in listed_lint)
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
        derives_tests=derives_python_tests,
        derives_lint=derives_python_lint,
        env=env,
    )
    commands += [command for command in [*listed_lint, *listed_tests] if command not in commands]
    if not include_changed_tests:
        commands += listed_declared_check(repo_dir, listed, commands)
    return commands


def listed_declared_check(repo_dir, listed, commands):
    # The listed command that equals the repo's declared quality check, verbatim, as a one-item list; empty when the
    # phase lists none or the gate commands already hold it.
    # Imported here: the check is read only when a gate is derived.
    import local_check

    declared = local_check.declared_quality_check(repo_dir)
    if declared is None:
        return []

    declared_text = declared.command.strip()
    for command in listed:
        if command.strip() == declared_text and command not in commands:
            return [command]
    return []


def plan_gate_commands(repo_dir, plan, phase, env=None, *, paths=None):
    # Returns (commands, has_section): the gate commands of one plan phase, or of the whole plan when it has no entry
    # for the phase, and whether the plan has that entry. Explicit paths replace the plan's named paths; with
    # no plan (`-`), only those paths are used.
    if plan == NO_PLAN:
        return derive_gate_commands_for(repo_dir, paths or (), [], env, include_changed_tests=paths is not None), False

    plan_lines = (repo_dir / plan).read_text().splitlines()
    section = plan_format.phase_text(plan_lines, phase)
    has_section = section is not None
    phase_section = section if has_section else "\n".join(plan_lines)
    if paths is None:
        return derive_gate_commands(repo_dir, phase_section, env), has_section
    tests = [
        path
        for path in plan_format.named_paths(phase_section, repo_dir)
        if is_runnable_test_file(path, counts_jest_tests_folder=True)
        or is_runnable_test_file(path, discovers_django_tests=True)
        or (path.endswith(".rs") and "tests" in pathlib.PurePosixPath(path).parts)
    ]
    covered_paths = list(dict.fromkeys([*paths, *tests]))
    listed = plan_format.verification_commands(phase_section, repo_dir)
    commands = derive_gate_commands_for(repo_dir, covered_paths, listed, env, include_changed_tests=True)
    from coder_gate_commands import fill_files

    filled = [fill_files(command, str(repo_dir), paths=covered_paths) for command in commands]
    return list(filter(None, filled)), has_section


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


def changed_gate_commands(repo_dir, base, plan=NO_PLAN, phase=None, env=None):
    """Derive test and lint commands for the actual diff, without running a whole check."""
    from coder_gate_commands import fill_files

    changed = script_utils.changed_files(repo_dir, base, with_deleted=True)
    paths = [path for path in changed if (repo_dir / path).is_file()]
    commands, _ = plan_gate_commands(repo_dir, plan, phase, env, paths=paths)
    commands = list(dict.fromkeys([*commands, *go_test_commands(repo_dir, changed)]))
    commands = filter(None, (fill_files(command, str(repo_dir), paths=paths) for command in commands))
    return [command for command in commands if not memory_cap_scope.whole_verification_command(command, str(repo_dir))]


def main(argv):
    # Prints one gate command per line for `coder_gate.py set`: the plan's commands.
    if len(argv) != 3:
        sys.exit("usage: gate_commands.py <plan> <phase number> (`-` for no plan)")

    repo_dir = script_utils.repo_root(os.getcwd())
    if repo_dir is None:
        sys.exit("gate_commands: run it from inside the repo")

    plan_rel = None if argv[1] == NO_PLAN else argv[1]
    check_environment = gate_env.repo_check_env(repo_dir, plan_rel)
    commands, _ = plan_gate_commands(repo_dir, argv[1], argv[2], check_environment)
    print("\n".join(commands))


if __name__ == "__main__":
    main(sys.argv)
