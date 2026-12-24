"""What the steps of a shell command line run. It says whether the command runs tests (runs_tests) or the repo's
runner script (runs_test_runner_script), whether the command's only real step runs `-m unittest` or `manage.py test`
(runs_only_unittest_format_step), whether a step can print a runner summary of its own (prints_own_runner_summary),
which runner families it runs (runner_family), whether it is a test, lint, typecheck or build run (is_check), whether it
names a test filter (names_test_filter) or a cargo test target (names_cargo_test_target), and how wide a check one
unwrapped step runs (direct_check_scope). A whole run of a runner in RUNNER_VALUE_FLAGS reads none, not whole. Runner
wrappers (poetry, pdm, pipenv or uv run, env, timeout and the like) are peeled first, so the command they run is the one
judged. lib/check_scan.py reads a whole command line."""

import os
from collections import namedtuple

import bash_ast
from check_runners import (  # noqa: F401  (re-exported: callers import these from check_scope)
    BUILD_PREFIXES,
    CARGO_WHOLE_TREE_FLAGS,
    CHANGED_FILES_FLAGS,
    CHECK_PROGRAMS,
    CHECK_RUN_LEAVES_OUT_FLAGS,
    CHECK_RUN_PREFIXES,
    CHECK_SCRIPTS,
    CHECK_SUBCOMMANDS,
    DISCOVER_VALUE_OPTIONS,
    JS_RUNNER_WORDS,
    LEAVES_OUT_FLAGS,
    MANAGE_TEST_VALUE_OPTIONS,
    NEXTEST_IGNORED_ONLY_VALUES,
    NEXTEST_SUBCOMMAND,
    NON_PROGRAM_KINDS,
    NON_TEST_PROGRAMS,
    PACKAGE_BINARY_LAUNCHERS,
    PACKAGE_EXTRA_EXEC_WORDS,
    PACKAGE_FOLDER_FLAGS,
    PACKAGE_MANAGERS,
    PACKAGE_SCRIPT_RUNNERS,
    PYTHON_PROGRAM,
    RUNNER_FAMILY_PATTERNS,
    RUNNER_LAUNCHERS,
    RUNNER_SELECTOR_SWITCHES,
    RUNNER_SELECTOR_VALUE_FLAGS,
    RUNNER_VALUE_FLAGS,
    SCRIPT_VARIANT_WORDS,
    SELECTION_VALUE_FLAGS,
    SUBCOMMAND_RUNNERS,
    TEST_FILTER,
    TEST_RUNNER_SCRIPT,
    UNITTEST_PREFIX,
    UNITTEST_SELECTION_FLAGS,
    WHOLE_GO_MODULE,
    WHOLE_PACKAGE_PATHS,
    cargo_test_arguments,
    django_invocation,
    runner_script_arguments,
    step_installs_or_looks_up,
    step_runs_tests,
    step_runs_unittest_format,
    without_crate_wide_flags,
)
from command_words import (
    command_options,
    is_short_cluster,
    options_before_separator,
    without_assignments,
    without_flag_values,
    word_set,
)
from launched_command import command_after_wrappers, program_words


def matches_prefix(words, prefix):
    if len(words) < len(prefix):
        return False
    for word, expected in zip(words, prefix, strict=False):
        script_variant = expected in SCRIPT_VARIANT_WORDS and word.startswith(expected + ":")
        if word != expected and not script_variant:
            return False
    return True


def check_program_words(words):
    """Normalize pytest and Python invocations for the scope tables."""
    pytest = pytest_invocation(words)
    if pytest:
        return pytest.words
    if words and PYTHON_PROGRAM.fullmatch(os.path.basename(words[0])):
        return ["python", *words[1:]]
    if words and os.path.basename(words[0]) == "manage.py":
        return ["python", *words]
    return words


def direct_check_scope(words, cwd=None):
    # "whole" for a build or a test or lint run with no path, test name, changed-files flag or exclude flag,
    # "targeted" for one with, "none" for any other command and for a whole run of a runner in RUNNER_VALUE_FLAGS.
    # After a pytest prefix, path words that name every test root of cwd between them are no scope; naming only some
    # is a scope.
    # The caller has peeled the runner wrappers. A python program is judged by its basename.
    words = without_folder_flag(words)
    exec_runner = package_exec_runner(words)
    if exec_runner:
        # A package manager's exec step runs the binary as `npx` would.
        words = ["npx", *exec_runner]

    words = check_program_words(words)
    if any(matches_prefix(words, prefix) for prefix in BUILD_PREFIXES):
        return "whole"

    django = django_invocation(words)
    if django:
        return "targeted" if django.targeted else "whole"

    for prefix in CHECK_RUN_PREFIXES:
        if matches_prefix(words, prefix):
            return check_run_scope(words, prefix, cwd)
    if names_unittest_module(words):
        return "targeted"
    runner_script_words = runner_script_arguments(words)
    if runner_script_words is not None:
        return "targeted" if any(not word.startswith("-") for word in runner_script_words) else "whole"
    return "targeted" if runner_names_part_of_suite(words) else "none"


def check_run_scope(words, prefix, cwd):
    # "targeted" or "whole" for a command that starts with one of CHECK_RUN_PREFIXES, as direct_check_scope reads it.
    leave_out_flags = LEAVES_OUT_FLAGS["ruff"] if prefix == ["ruff", "check"] else CHECK_RUN_LEAVES_OUT_FLAGS
    pytest_run = prefix == ["pytest"]
    args = words[len(prefix) :]
    if pytest_run:
        from pytest_config import configured_test_roots, pytest_scope_args

        args = pytest_scope_args(args)
    roots = configured_test_roots(cwd) if cwd is not None and pytest_run else frozenset()
    named_roots = {os.path.normpath(word) for word in args} & roots
    # Naming one root of several leaves the others out, so the roots are no scope only when all are named.
    roots = roots if named_roots == roots else frozenset()
    # A word that starts with a selection flag has its value attached (`-kfoo`, `--testNamePattern=foo`); the
    # space form already reads its value as a scope word.
    selection_flags = () if prefix == ["ruff", "check"] else SELECTION_VALUE_FLAGS
    scope_words = [
        word
        for word in args
        if word.startswith(CHANGED_FILES_FLAGS)
        or word.startswith(selection_flags)
        or word.split("=", 1)[0] in leave_out_flags
        or not (word.startswith("-") or word == "run" or word in WHOLE_PACKAGE_PATHS or os.path.normpath(word) in roots)
    ]
    return "targeted" if scope_words else "whole"


def names_unittest_module(words):
    # True for `python -m unittest` given a test name, a module, a selection flag (-k, -p, --pattern) or `discover`
    # with both a start directory and a pattern. A bare run and `discover` with at most a start directory run the
    # suite and stay "none".
    if words[: len(UNITTEST_PREFIX)] != UNITTEST_PREFIX:
        return False

    unittest_words = words[len(UNITTEST_PREFIX) :]
    if any(word.startswith(UNITTEST_SELECTION_FLAGS) for word in unittest_words):
        return True

    positional_words = [word for word in unittest_words if not word.startswith("-")]
    if not positional_words:
        return False
    if positional_words[0] != "discover":
        return True

    # `discover` takes its start directory and pattern positionally; -s and -t carry theirs as the next word.
    discover_words = unittest_words[unittest_words.index("discover") + 1 :]
    discover_positionals = [
        word for word in without_flag_values(discover_words, DISCOVER_VALUE_OPTIONS) if not word.startswith("-")
    ]
    return len(discover_positionals) > 1


def without_folder_flag(words):
    # The words without a package manager's leading folder flag in any spelling: `--dir pkg`, `--dir=pkg`, `-Cpkg`.
    program = os.path.basename(words[0]) if words else ""
    flags = PACKAGE_FOLDER_FLAGS.get(program)
    if flags is None or len(words) < 2:
        return words

    flag_word = words[1]
    if flag_word in flags:
        return [words[0], *words[3:]] if len(words) > 2 else words
    for flag in flags:
        joined_start = flag if len(flag) == 2 else f"{flag}="
        if flag_word.startswith(joined_start):
            return [words[0], *words[2:]]
    return words


def package_folder_split(words):
    # (the folder a package manager's first folder flag names, the words without that flag): `pnpm -C pkg exec x` gives
    # ("pkg", ["pnpm", "exec", "x"]). (None, words) when the command has no such leading flag.
    program = os.path.basename(words[0]) if words else ""
    flags = PACKAGE_FOLDER_FLAGS.get(program)
    if flags is None or words[1:2] != [flags[0]] or len(words) < 3:
        return None, words
    return words[2], without_folder_flag(words)


def package_command_folder(words):
    # (the folder a package manager's folder flag moves the command to, the words without that flag). The folder is
    # None for an `npm --prefix <dir> exec` step: npm runs the binary in the caller's cwd.
    flag_folder, bare_words = package_folder_split(words)
    is_npm = bool(words) and os.path.basename(words[0]) == "npm"
    if flag_folder and is_npm and package_exec_runner(bare_words) is not None:
        return None, bare_words
    return flag_folder, bare_words


def package_exec_runner(bare_words):
    # The words a package manager's exec step runs (`pnpm exec vitest run x`, bare of any folder flag, gives
    # `vitest run x`; yarn runs a binary through `run`, which also runs a package script, so a yarn step counts only
    # when it names a program of CHECK_PROGRAMS), else None when the words are no such step.
    program = os.path.basename(bare_words[0]) if bare_words else ""
    exec_words = [*PACKAGE_BINARY_LAUNCHERS.get(program, [])[:1], *PACKAGE_EXTRA_EXEC_WORDS.get(program, [])]
    arguments = bare_words[1:]
    if not arguments or arguments[0] not in exec_words:
        return None

    binary_words = arguments[1:]
    if binary_words[:1] == ["--"]:
        binary_words = binary_words[1:]
    if program == "yarn" and (not binary_words or os.path.basename(binary_words[0]) not in CHECK_PROGRAMS):
        return None
    return binary_words


def launched_runner(words):
    # The words of the runner that a launcher such as npx, bundle exec or a package manager's exec runs, else the words
    # as they are.
    exec_runner = package_exec_runner(words)
    if exec_runner is not None:
        return exec_runner

    for launcher in RUNNER_LAUNCHERS:
        if words[: len(launcher)] == launcher:
            return words[len(launcher) :]
    return words


def runner_names_part_of_suite(words):
    # True when a runner of RUNNER_VALUE_FLAGS runs on part of its suite: a positional word or a selector flag. Its
    # whole run stays "none", so a caller that acts on "whole" reads these runners as before. A nextest
    # `--run-ignored only` and a libtest `--ignored` run only the ignored tests, so they count as part of the suite.
    runner_words = launched_runner(words)
    program = os.path.basename(runner_words[0]) if runner_words else ""
    if program not in RUNNER_VALUE_FLAGS:
        return False

    selector_value_flags = RUNNER_SELECTOR_VALUE_FLAGS.get(program, set())
    selector_flags = selector_value_flags | RUNNER_SELECTOR_SWITCHES.get(program, set())
    if program == "cargo" and runs_only_ignored_tests(runner_words[1:]):
        return True

    run_words = without_flag_values(runner_words[1:], RUNNER_VALUE_FLAGS[program] | selector_value_flags)
    # A +toolchain word is cargo's, not a scope. A bare "." names the whole package for every runner but go, where
    # `go test .` runs one package.
    whole_package_words = set() if program == "go" else WHOLE_PACKAGE_PATHS
    positional_words = [
        word
        for word in run_words
        if not word.startswith(("-", "+")) and word != WHOLE_GO_MODULE and word not in whole_package_words
    ]
    if program in SUBCOMMAND_RUNNERS:
        subcommand_length = len(NEXTEST_SUBCOMMAND) if positional_words[:2] == NEXTEST_SUBCOMMAND else 1
        positional_words = positional_words[subcommand_length:]

    flag_names = {word.split("=", 1)[0] for word in run_words if word.startswith("-")}
    return bool(flag_names & selector_flags or positional_words)


def runs_only_ignored_tests(cargo_words):
    # True when a nextest --run-ignored flag, as `--run-ignored only` or `--run-ignored=only`, runs only the ignored
    # tests.
    for index, word in enumerate(cargo_words):
        if word.startswith("--run-ignored="):
            ignored_value = word.split("=", 1)[1]
        elif word == "--run-ignored" and index + 1 < len(cargo_words):
            ignored_value = cargo_words[index + 1]
        else:
            continue

        if ignored_value in NEXTEST_IGNORED_ONLY_VALUES:
            return True
    return False


def program_statements(parsed):
    # The statements that start a program: `[ ... ]`, `[[ ... ]]`, `export`/`local` and `unset` start none.
    return [statement for statement in parsed.statements if statement.kind not in NON_PROGRAM_KINDS]


def simple_command_words(command):
    # The words of each simple command of the command, its NAME=value words first, or None when the text cannot be
    # read.
    parsed = bash_ast.read_command(command)
    if not parsed.readable:
        return None
    word_lists = [list(statement.all_words) for statement in program_statements(parsed)]
    return [words for words in word_lists if words]


def step_words_after_wrappers(command):
    # The words of each simple command with its wrappers peeled; [] when the text cannot be read.
    commands = simple_command_words(command)
    if commands is None:
        return []
    peeled_lists = [command_after_wrappers(words) for words in commands]
    return [words for words in peeled_lists if words]


def is_readable(command):
    # False when the text cannot be parsed, so nothing can be said about what it runs.
    return simple_command_words(command) is not None


def runs_cargo(command):
    # True when a step of the command runs cargo once its wrappers are peeled.
    return any(os.path.basename(words[0]) == "cargo" for words in step_words_after_wrappers(command))


def step_runs_cargo_clippy(words):
    # True when the step, its wrappers already peeled, runs `cargo clippy`: `cargo +nightly clippy`. A quoted
    # "cargo clippy" is one word of another command, so it is no run.
    if os.path.basename(words[0]) != "cargo":
        return False

    subcommand_words = without_flag_values(words[1:], RUNNER_VALUE_FLAGS["cargo"])
    cargo_words = [word for word in subcommand_words if not word.startswith(("+", "-"))]
    return cargo_words[:1] == ["clippy"]


PytestInvocation = namedtuple("PytestInvocation", ["words", "prefix"])
COVERAGE_RUN_VALUES = word_set(
    "--concurrency --context --data-file --include --omit --save-signal --source --debug --rcfile"
)


def coverage_pytest(run):
    """Coverage's -m is a switch. Only the first operand of `run` can be the selected module."""
    options, start = command_options(run, COVERAGE_RUN_VALUES)
    flags = [flag for flag, _ in options]
    short = "".join(flag[1:] for flag in flags if is_short_cluster(flag))
    if "--" in flags[:-1] or "-" in flags or "--help" in flags or "h" in short:
        return None
    if ("--module" in flags or "m" in short) and run[start : start + 1] == ["pytest"]:
        return PytestInvocation(run[start:], None)
    return None


def pytest_invocation(words):
    """Match `pytest`, a path to it (which has no runner prefix), or a pytest module run by Python or `coverage run`.
    Coverage can itself be a Python module, but is not a launcher for Ruff."""
    called = program_words(words)
    if called and PYTHON_PROGRAM.fullmatch(os.path.basename(called[0])):
        from inline_python_writes import module_position

        module = module_position(called[1:])
        if module is None:
            return None
        called = called[module + 1 :]
    if called[:1] == ["pytest"]:
        return PytestInvocation(called, words[: len(words) - len(called)])
    if called and os.path.basename(called[0]) == "pytest":
        return PytestInvocation(["pytest", *called[1:]], None)
    if called[:2] == ["coverage", "run"]:
        return coverage_pytest(called[1:])
    return None


def listed_pytest(commands):
    """Whether any step runs pytest, and a prefix from a first program step. Declarations are not replayed."""
    found = False
    for command in commands:
        for index, words in enumerate(simple_command_words(command) or ()):
            invocation = pytest_invocation(words)
            if not invocation:
                continue
            if index == 0 and invocation.prefix is not None:
                return True, invocation.prefix
            found = True
    return found, None


def runner_family(command):
    families = {family for family, pattern in RUNNER_FAMILY_PATTERNS.items() if pattern.search(command)}
    if listed_pytest([command])[0]:
        families.add("python")
    return families


def test_steps(command):
    """Test-running steps, excluding arguments that merely name pytest."""
    return [
        words
        for words in step_words_after_wrappers(command)
        if pytest_invocation(words) or step_runs_tests(words, JS_RUNNER_WORDS)
    ]


def runs_tests(command):
    """True for test steps: pytest, `-m unittest`, this repo's `parallel_tests.py` runner,
    a `vitest`, `jest` or `mocha` word, or
    `test`, `nextest` or a script or target name that starts `test:` or `test-`, given to a script runner (`npm test`,
    `make test-unit`, `pnpm --filter api test`, `python manage.py test`, `cargo nextest run`). A search, a file
    check, a `cd`, a tool whose argument merely names a test folder, or a package-verb step whose `test-` word names
    a package (`npm install test-x`) is not. False for text that cannot be read."""
    return bool(test_steps(command))


def runs_test_runner_script(command):
    """True when a step runs this repo's `parallel_tests.py` runner, behind a memory cap too. False for text that
    cannot be read."""
    for words in simple_command_words(command) or []:
        launched_words = program_words(words)
        if runner_script_arguments(launched_words) is not None:
            return True
    return False


def runs_only_unittest_format_step(command):
    """True when the command's one real step, wrappers peeled, runs `-m unittest` or `manage.py test`: `cd`
    steps and bare NAME=value assignments may come before it, any other step makes it False. False for text that
    cannot be read."""
    unittest_steps = 0
    for words in step_words_after_wrappers(command):
        program_words = without_assignments(words)
        if not program_words or os.path.basename(program_words[0]) == "cd":
            continue
        if not step_runs_unittest_format(words):
            return False
        unittest_steps += 1
    return unittest_steps == 1


def prints_own_runner_summary(command):
    """False when no step of the shell command can print a runner summary of its own: every step is a search, a file
    print, a `cd` or similar program, or is negated with `!`, so the answer gates only the no-test-matched check. True
    for any other step (a test runner or a script wrapper such as `bash tests/run.sh`) and for text that cannot be
    read."""
    parsed = bash_ast.read_command(command)
    if not parsed.readable:
        return True

    for statement in program_statements(parsed):
        words = without_assignments(list(statement.all_words))
        if statement.negated or not words:
            continue
        if words[0] not in NON_TEST_PROGRAMS:
            return True
    return False


def cargo_test_runs(command):
    # (the words after `cargo test`, the option words before any `--`) for each `cargo test` step of the command.
    for words in step_words_after_wrappers(command):
        arguments = cargo_test_arguments(words)
        if arguments is not None:
            yield arguments, options_before_separator(arguments)


def names_test_filter(command):
    # True when the command names which tests to run: a filter flag, or a `cargo test` with a name or any word after
    # `--`. A cargo option's value (`-p core`) is no filter.
    if TEST_FILTER.search(command):
        return True

    cargo_value_flags = RUNNER_VALUE_FLAGS["cargo"] | RUNNER_SELECTOR_VALUE_FLAGS["cargo"]
    for arguments, option_words in cargo_test_runs(command):
        if "--" in arguments[:-1]:
            return True
        run_words = without_flag_values(option_words, cargo_value_flags)
        if any(not word.startswith("-") for word in run_words):
            return True
    return False


def words_run_a_check(words):
    # True when the step is a test, lint, typecheck or build run: a program of CHECK_PROGRAMS, a subcommand of
    # CHECK_SUBCOMMANDS, a package script of CHECK_SCRIPTS, or anything direct_check_scope reads as a check.
    words = without_folder_flag(words)
    words = launched_runner(words)
    if not words:
        return False

    program = os.path.basename(words[0])
    if program in CHECK_PROGRAMS:
        return True

    arguments = [word for word in words[1:] if not word.startswith("+")] if program == "cargo" else words[1:]
    if program in CHECK_SUBCOMMANDS:
        return bool(arguments) and arguments[0] in CHECK_SUBCOMMANDS[program]

    if program in PACKAGE_SCRIPT_RUNNERS:
        script_words = arguments[1:] if arguments[:1] == ["run"] else arguments
        if script_words[:1] and script_words[0] in CHECK_SCRIPTS:
            return True
    return direct_check_scope(words) != "none"


def is_check(command):
    # True when a step of the command is a test, lint, typecheck or build run, whole or on named files, or a
    # script runner given a test word, or any other step that runs tests (a runner word anywhere in the step). A
    # `PACKAGE_MANAGERS` step with a verb of `PACKAGE_VERBS_AND_LOOKUPS`, a `LOOKUP_PROGRAMS` step, or `command -v`
    # is no check, even when it names a runner.
    return any(
        not step_installs_or_looks_up(words) and (words_run_a_check(words) or step_runs_tests(words))
        for words in step_words_after_wrappers(command)
    )


def keeps_folder_flag(command):
    # True when a step, or the runner it launches, holds a folder flag that package_folder_split does not read. A caller
    # for which an is_check yes is the permissive answer discounts it then.
    for step in step_words_after_wrappers(command):
        bare = package_folder_split(step)[1]
        runner = package_folder_split(launched_runner(bare))[1]
        if any(without_folder_flag(words) != words for words in (bare, runner)):
            return True
    return False


def names_cargo_test_target(command):
    # True when a `cargo test` in the command names a test target for the repeat cap: --lib, --doc, --test, --bin,
    # --example or --bench with a name, or a test-name filter. A run of a whole workspace, of every target kind, of a
    # chosen crate (-p) or with no scope is a full suite. Words after `--` are the test binary's, not a target.
    for _arguments, option_words in cargo_test_runs(command):
        if CARGO_WHOLE_TREE_FLAGS & set(option_words):
            continue

        target_words = without_crate_wide_flags(option_words)
        if runner_names_part_of_suite(["cargo", "test", *target_words]):
            return True
    return False
