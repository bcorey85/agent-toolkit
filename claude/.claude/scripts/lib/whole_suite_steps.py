"""Whether a verification command, or a step of the package.json script it runs, runs a whole test suite.

whole_verification_command scans the command with check_scan, with suite_scan_scope as the judge of each step: it
follows a package manager step into its package.json script (the body of a shell script file is never read)."""

import os
import pathlib
import shlex
import sys

import check_runners
import check_scan
import check_scope
import command_words
import memory_cap_scope
import named_test_targets
import source_paths
from package_scripts import command_call, read_script, read_selected_scripts

# Programs a package script starts a runner through.
SCRIPT_STARTERS = {"node", "cross-env"}


def command_after_script_starters(words, starters=SCRIPT_STARTERS, *, drop_flags=True):
    """The words after each leading `starters` program and its NAME=value words, and with drop_flags after its flags."""
    while words and os.path.basename(words[0]) in starters:
        words = command_words.without_assignments(words[1:])
        if drop_flags:
            program_index = command_words.skip_options(words, 0, set())
            words = words[program_index:]
    return words


def by_runner_name(words):
    """The words with a test runner called by its path (`node_modules/.bin/jest`) named as the runner."""
    if not words:
        return words
    program = os.path.basename(words[0])
    if program in check_runners.TEST_RUNNER_WORDS or program in check_runners.NAMED_RUNNERS:
        return [program, *words[1:]]
    return words


def scoped_whole_step(words):
    words = by_runner_name(check_scope.launched_runner(words))
    if not words:
        return False
    if memory_cap_scope.step_is_full_suite(words):
        return True
    program = os.path.basename(words[0])
    if program == "go" and check_scope.step_runs_tests(words):
        return check_scope.WHOLE_GO_MODULE in words and not check_scope.runner_names_part_of_suite(words)
    runs_named_runner = program in check_runners.NAMED_RUNNERS or (program == "dotnet" and words[1:2] == ["test"])
    if program in check_scope.RUNNER_VALUE_FLAGS and (runs_named_runner or check_scope.step_runs_tests(words)):
        return not check_scope.runner_names_part_of_suite(words)
    has_package = any(word in {"-p", "--package"} or word.startswith("--package=") for word in words)
    return (
        program == "cargo"
        and "--all-targets" in words
        and not has_package
        and check_scope.step_runs_cargo_clippy(words)
    )


def script_runner_words(words):
    """The words of a package script step from its program on, `node`, `cross-env` and package launchers peeled."""
    words = command_after_script_starters(words)
    words = check_scope.launched_runner(words)
    runner_index = command_words.skip_options(words, 0, set())
    words = words[runner_index:]
    if len(words) > 1 and words[0] in ("pnpm", "yarn") and words[1] in check_scope.CHECK_PROGRAMS:
        words = words[1:]

    pytest_words = check_scope.pytest_invocation(words)
    if pytest_words:
        return pytest_words
    if words and words[0].endswith(".js"):
        words = [words[0].removesuffix(".js"), *words[1:]]
    return by_runner_name(words)


def names_folder(word, cwd):
    target = os.path.join(cwd, word)
    if os.path.isfile(target):
        return False
    return os.path.isdir(target) or word.endswith("/") or any(character in word for character in "*?[")


def narrows_to_test_files(runner, arguments, cwd):
    """True when a JS or pytest step names a test file, a test-name filter or a changed-files flag, and no folder."""
    folder_value_flags = check_runners.FOLDER_VALUE_FLAGS.get(runner, ())
    value_free_words = command_words.without_flag_values(arguments, folder_value_flags)
    positionals = [word for word in value_free_words if not word.startswith("-") and word not in ("run", "watch")]
    if any(names_folder(word, cwd) for word in positionals):
        return False
    if any(word.startswith(check_scope.CHANGED_FILES_FLAGS) for word in arguments):
        return True
    if check_scope.names_test_filter(shlex.join(arguments)):
        return True
    return any(source_paths.is_test_path(word.split(named_test_targets.NODE_SEPARATOR, 1)[0]) for word in positionals)


def script_step_is_whole_suite(words, cwd):
    """True for a package script step that runs a whole suite or folder of tests. A lint, type check or build step is
    never one."""
    words = script_runner_words(words)
    if not words or memory_cap_scope.HELP_FLAGS.intersection(words):
        return False
    if words[0] in check_runners.TEST_RUNNER_WORDS:
        return not narrows_to_test_files(words[0], words[1:], cwd)

    runs_tests = (
        check_runners.program_runs_tests(words)
        or check_runners.step_runs_unittest_format(words)
        or memory_cap_scope.runs_test_script(words)
        or words[0] in check_runners.NAMED_RUNNERS
        or words[:2] == ["dotnet", "test"]
    )
    return runs_tests and scoped_whole_step(words)


def no_file_test_arguments(words):
    """(the runner, the words after the one that starts its run) for a `node --test`, `ava` or `playwright test` step,
    else None."""
    words = command_after_script_starters(words, {"cross-env"}, drop_flags=False)
    # script_runner_words peels `node` and its flags, so node's own runner is read first.
    if words and os.path.basename(words[0]) == "node" and check_runners.NODE_TEST_FLAG in words:
        return "node", words[1:]

    words = script_runner_words(words)
    if len(words) > 1 and words[0] in ("pnpm", "yarn") and words[1] in check_runners.NO_FILE_SUITE_VALUE_FLAGS:
        words = words[1:]
    if not words:
        return None

    program = os.path.basename(words[0])
    if program == "ava":
        return program, words[1:]
    if program == "playwright" and words[1:2] == [check_runners.PLAYWRIGHT_TEST_WORD]:
        return program, words[2:]
    return None


def runs_suite_with_no_file(words, cwd):
    """True when a `node --test`, `ava` or `playwright test` step names no test file, or names a folder."""
    test_run = no_file_test_arguments(words)
    if test_run is None or memory_cap_scope.HELP_FLAGS.intersection(words):
        return False

    program, arguments = test_run
    value_flags = check_runners.NO_FILE_SUITE_VALUE_FLAGS[program]
    value_free_words = command_words.without_flag_values(arguments, value_flags)
    positionals = [word for word in value_free_words if not word.startswith("-")]
    return not positionals or any(names_folder(word, cwd) for word in positionals)


def whole_step_in_scan(words, cwd, from_script):
    if runs_suite_with_no_file(words, cwd):
        return True
    if from_script:
        return script_step_is_whole_suite(words, cwd)
    return scoped_whole_step(words)


def suite_scan_scope(simple_command, scan):
    """The scope one step adds to the scan. A package.json script the step runs is scanned first."""
    followed = scan_package_script(simple_command, scan)
    words, cwd, from_script = simple_command.words, simple_command.cwd, simple_command.from_script
    # The script's own commands say what it runs; its name (`npm run lint`) says nothing here.
    if followed and from_script:
        return "none"

    if whole_step_in_scan(words, cwd, from_script):
        return "whole"
    # Inside a package script only a test run is whole: a bare `tsc` or `eslint .` there still runs.
    if from_script:
        return "none"
    return check_scope.direct_check_scope(words, cwd)


def scan_package_script(simple_command, scan):
    # True when the step runs a package.json script, whose commands are then scanned in the package's folder.
    flag_folder, bare_words = check_scope.package_command_folder(simple_command.words)
    call, selected = command_call(bare_words)
    if call is None:
        return False

    folder = pathlib.Path(simple_command.cwd) / (flag_folder or "")
    try:
        # Every workspace the selector could pick is scanned; the step is then still read as written.
        if selected:
            for script in read_selected_scripts(folder, call):
                scan_script(simple_command, call, script, scan)
        script = read_script(folder / (call.folder or ""), call)
    except (OSError, ValueError) as error:
        step = simple_command.written_command
        print(f"whole_suite_steps: cannot read the package script of `{step}`: {error}", file=sys.stderr)
        scan.note("unresolved")
        return True
    if script is None:
        return False

    scan_script(simple_command, call, script, scan)
    return True


def scan_script(simple_command, call, script, scan):
    depth = simple_command.depth + 1
    visit_key = ("package script", script.folder, call)
    if not scan.enter(visit_key, depth):
        return

    for command in script.commands:
        check_scan.scan_command(command, script.folder, scan, depth, simple_command.recipe, from_script=True)


def whole_verification_command(command, start_dir):
    """Recognize whole suites in direct checks, resolved Make recipes and package.json scripts."""
    scan = check_scan.scanned_command(command, start_dir, judge=suite_scan_scope)
    return scan.runs_whole() or scan.scope == "unresolved"
