"""How wide a check a command line runs: a whole test suite, lint or build, a targeted run, or none
(command_check_scope). The line is walked through `cd` steps, package folder flags, docker calls and make recipes. A
make target or a docker exec or run call is judged by the commands it runs (make is read from the Makefile text; a
NAME=value argument, a missing Makefile or a missing target makes the scope "unresolved", which the coder gate
lets through; make -n, -q, -t or -h runs no recipe line except one marked `+` or one that names `$(MAKE)`, which is not
judged). Runner wrappers (poetry, pdm, pipenv or uv run, env, timeout and the like) are peeled first, so the command
they run is the one judged."""

import itertools
import pathlib
import shlex
from collections import namedtuple

import bash_ast
from check_runners import MAKE_PROGRAMS, MAX_MAKE_DEPTH, SCOPE_RANK, step_may_install
from check_scope import direct_check_scope, package_command_folder, runs_tests, simple_command_words
from command_words import without_assignments
from launched_command import (
    CONTAINER_PROGRAMS,
    UV_EXTRA_PACKAGES,
    command_after_wrappers,
    docker_forwarded_variables,
    docker_set_variables,
    program_layers,
    unwrap_docker,
)


class CheckScan:
    # What a command line runs: the widest scope found, and the make recipe commands that run a whole suite.
    def __init__(self, judge=None):
        self.judge = judge
        self.scope = "none"
        self.whole_recipes = []
        self.visited_depths = {}

    def note(self, scope):
        if SCOPE_RANK[scope] > SCOPE_RANK[self.scope]:
            self.scope = scope

    def runs_whole(self):
        return self.scope == "whole"

    def enter(self, visit_key, depth):
        # False when this visit must stop. A visit at a shallower depth has already read everything under it.
        scanned_depth = self.visited_depths.get(visit_key)
        if scanned_depth is not None and scanned_depth <= depth:
            return False
        if depth > MAX_MAKE_DEPTH:
            self.note("unresolved")
            return False
        self.visited_depths[visit_key] = depth
        return True


# One simple command being scanned. written_command is the command as written, with its NAME=value words and any
# docker call; words are the same command with the NAME=value words dropped, which is what gets judged.
# recipe is (the make call, the target) while the command is a line of a make recipe. from_script is True for a
# command reached through a package.json script.
# A namedtuple, not a dataclass: dataclasses loads inspect, which slows every hook that imports this module.
SimpleCommand = namedtuple("SimpleCommand", ["words", "written_command", "cwd", "depth", "recipe", "from_script"])

# The Makefile a target is read from, and what the scan of its targets shares.
MakeTargetScan = namedtuple("MakeTargetScan", ["makefile", "makefile_key", "scan", "make_call", "from_script"])


PlacedCheckCommand = namedtuple("PlacedCheckCommand", ["written", "words", "cwd"])


def place_check_commands(command, cwd):
    """Estimate command and ending directories using only bare `cd X` moves."""
    commands = simple_command_words(command)
    if commands is None:
        return None, cwd

    placed = []
    for written in commands:
        words = without_assignments(written)
        if len(words) == 2 and words[0] == "cd":
            cwd = pathlib.Path(cwd) / words[1]
        else:
            placed.append(PlacedCheckCommand(written, words, cwd))
    return placed, cwd


def scan_command(command, cwd, scan, depth=0, recipe=None, *, from_script=False):
    """Scan at the directories estimated from bare `cd X` and per-command package folder flags."""
    commands, _ = place_check_commands(command, cwd)
    if commands is None:
        scan.note("unresolved")
        return

    for written, words, command_cwd in commands:
        flag_folder, bare_words = package_command_folder(words)
        if flag_folder:
            command_cwd = pathlib.Path(command_cwd) / flag_folder
        simple = SimpleCommand(bare_words, shlex.join(written), command_cwd, depth, recipe, from_script)
        scan_words(simple, scan, dropped_assignment_names(written, words))


def dropped_assignment_names(words, peeled_words):
    # The names of the NAME=value words in the prefix that command_after_wrappers dropped from words.
    dropped_words = words[: len(words) - len(peeled_words)]
    return {word.split("=", 1)[0] for word in dropped_words if "=" in word and not word.startswith("-")}


def wrapper_may_install(before, after):
    """Check only the wrapper's own options. A container or service need not inherit the dry-run settings."""
    name = pathlib.PurePath(before[0]).name
    options = before[1 : len(before) - len(after)]
    if name == "uv":
        return any(word.partition("=")[0] in UV_EXTRA_PACKAGES or word.startswith("-w") for word in options)
    if name == "env":
        return any(word == "-" or word.startswith(("-i", "--ignore-environment", "-u", "--unset")) for word in options)
    if name == "systemd-run":
        return "--scope" not in options or any(word.startswith(("-E", "--setenv")) for word in options)
    return name in CONTAINER_PROGRAMS or name == "sudo"


def install_risk(command, protected):
    """A reason to refuse a plan command before launching it. This cannot inspect the scripts it calls."""
    parsed = bash_ast.read_command(command)
    if not parsed.readable:
        return "cannot read command to check for installs"
    for statement in parsed.statements:
        words = list(statement.all_words)
        names = set(words) if statement.kind == "unset" else dropped_assignment_names(words, [])
        if names.intersection(protected):
            return "command overrides dry-run settings"
        layers = program_layers(words)
        if any(wrapper_may_install(before, after) for before, after in itertools.pairwise(layers)):
            return "wrapper may install tools or clear dry-run settings"
        if step_may_install(layers[-1]):
            return "command may install tools"
    return None


def scan_words(simple_command, scan, assigned_names):
    # assigned_names holds the names of the NAME=value words that came before the command.
    words = simple_command.words
    peeled_words = command_after_wrappers(words, peel_containers=False)
    assigned_names = assigned_names | dropped_assignment_names(words, peeled_words)
    words = peeled_words
    inner_words = unwrap_docker(words)
    forwarded_names = docker_forwarded_variables(words)
    set_names = docker_set_variables(words)
    if inner_words is not None:
        peeled_inner_words = command_after_wrappers(inner_words, peel_containers=False)
        set_names = set_names | dropped_assignment_names(inner_words, peeled_inner_words)
        words = peeled_inner_words
    if not words:
        return

    if pathlib.PurePath(words[0]).name in MAKE_PROGRAMS:
        # A NAME=value right before make can narrow the target, as one after it does. One before a docker call
        # reaches the make inside the container only when the call forwards it with -e NAME or --env NAME. A docker
        # -e NAME=value or --env NAME=value sets one inside the container, so it reaches the make as well, as does
        # one set by a wrapper inside the container (docker exec x env NAME=v make).
        reaches_make = assigned_names if inner_words is None else (assigned_names & forwarded_names) | set_names
        if reaches_make:
            scan.note("unresolved")
            return
        scan_make(simple_command._replace(words=words), scan)
        return

    if scan.judge:
        scope = scan.judge(simple_command._replace(words=words), scan)
    else:
        scope = direct_check_scope(words, simple_command.cwd)
    scan.note(scope)
    if scope == "whole" and simple_command.recipe:
        scan.whole_recipes.append((*simple_command.recipe, simple_command.written_command))


def scan_make(simple_command, scan):
    from makefile_text import load_makefile, parse_make_arguments  # Loaded here: the hooks must start fast.

    arguments = parse_make_arguments(simple_command.words[1:])
    # Printing the commands (-n), answering a question (-q), touching the targets (-t) or printing help (-h) runs no
    # recipe line except one marked `+` or one that names `$(MAKE)`, which is not judged.
    if arguments.runs_no_recipe:
        return

    # A NAME=value argument can narrow the target, so the coder gate lets the call through.
    if arguments.has_variable_assignment or simple_command.depth >= MAX_MAKE_DEPTH:
        scan.note("unresolved")
        return

    directory = pathlib.Path(simple_command.cwd) / arguments.directory
    makefile = load_makefile(directory, arguments.files)
    if makefile is None:
        scan.note("unresolved")
        return

    recipe = simple_command.recipe
    make_call = recipe[0] if recipe else simple_command.written_command
    makefile_key = (directory, tuple(arguments.files))
    target_scan = MakeTargetScan(makefile, makefile_key, scan, make_call, simple_command.from_script)
    targets = arguments.targets or [makefile.default_goal]
    for target in targets:
        if target is None or not makefile.has_rule(target):
            scan.note("unresolved")
            continue
        scan_target(target_scan, target, simple_command.depth + 1)


def scan_target(target_scan, target, depth):
    makefile = target_scan.makefile
    makefile_key = target_scan.makefile_key
    scan = target_scan.scan
    visit_key = (*makefile_key, target, target_scan.from_script)
    if not scan.enter(visit_key, depth):
        return

    # A prerequisite with no rule is a file, not a target.
    for prerequisite in makefile.all_prerequisites(target):
        if makefile.has_rule(prerequisite):
            scan_target(target_scan, prerequisite, depth + 1)
        elif scan.judge and not (makefile_key[0] / prerequisite).is_file():
            scan.note("unresolved")

    directory = makefile_key[0]
    for recipe_command in makefile.recipe_commands(target):
        recipe = (target_scan.make_call, target)
        scan_command(recipe_command, directory, scan, depth, recipe, from_script=target_scan.from_script)


def scanned_command(command, cwd, *, judge=None):
    scan = CheckScan(judge)
    scan_command(command, cwd, scan)
    return scan


def command_check_scope(command, cwd):
    # "whole" when the command runs a whole test suite, lint or build, "targeted" when it runs one on named files,
    # "unresolved" when what it runs cannot be read from the text, else "none". A make target or docker exec is judged
    # by the commands it runs.
    return scanned_command(command, cwd).scope


def step_check_scope(step, cwd):
    """Return `targeted` if a statement outside substitutions runs tests and its own scope is targeted.
    Otherwise return the aggregate scope."""
    statement_cwd = cwd
    for text in statement_texts_outside_substitutions(step):
        if runs_tests(text) and command_check_scope(text, statement_cwd) == "targeted":
            return "targeted"
        _, statement_cwd = place_check_commands(text, statement_cwd)
    return command_check_scope(step, cwd)


def statement_texts_outside_substitutions(command):
    # The text of each simple command, those inside a compound included; [] when the text cannot be read. A command
    # inside `$(...)` is part of the text of the command that holds it.
    parsed = bash_ast.read_command(command)
    texts = []
    for statement in parsed.statements:
        if any(kind in bash_ast.SUBSTITUTION_KINDS for kind, _part, _number in statement.compound):
            continue
        texts.append(parsed.text[statement.span.start : statement.span.end])
    return texts


def and_step_scopes(command, cwd):
    """[(step, its check scope)] for each && step of the command (the whole command when it joins its steps another
    way). A `cd X` step moves the directory the later steps are judged in."""
    step_scopes = []
    for step in bash_ast.and_steps_or_whole(command):
        step_scopes.append((step, step_check_scope(step, cwd)))
        _, cwd = place_check_commands(step, cwd)
    return step_scopes
