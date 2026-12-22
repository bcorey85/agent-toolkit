"""Which package.json script a package manager step runs, and the command texts that running it starts."""

import json
import os
import pathlib
import shlex
from collections import namedtuple

from check_runners import PACKAGE_FOLDER_FLAGS, PACKAGE_SCRIPT_RUNNERS, PACKAGE_VERBS, RUN_VERBS
from command_words import skip_options, without_flag_values, word_set

MANIFEST_NAME = "package.json"
TRACKED_MANIFEST_PATHSPECS = (f":(top){MANIFEST_NAME}", f":(top)*/{MANIFEST_NAME}")
LIST_TIMEOUT_SECONDS = 10
# By package manager: the flags that pick workspaces, or name a folder in a form this reader does not resolve.
SELECTOR_VALUE_FLAGS = {
    "npm": word_set("-w --workspace"),
    "pnpm": word_set("--filter --filter-prod -F --dir -C"),
    "yarn": word_set("--cwd"),
    "bun": word_set("--filter -F --cwd"),
}
SELECTOR_SWITCHES = {
    "npm": word_set("--workspaces -ws"),
    "pnpm": word_set("-r --recursive"),
    "yarn": set(),
    "bun": word_set("--workspaces"),
}
# Short flags that also take their value attached (`-Fweb`).
ATTACHED_SELECTOR_FLAGS = {"pnpm": ("-F", "-C"), "bun": ("-F",)}
PNPM_RECURSIVE_VERBS = {"recursive", "multi", "m"}
# Not every pnpm flag that takes a separate value; the value of an unlisted one reads as the script name.
PNPM_OTHER_VALUE_FLAGS = word_set("--reporter --loglevel --workspace-concurrency")
YARN_WORKSPACE_VERBS = {"workspace", "workspaces"}
YARN_FOREACH_VALUE_FLAGS = word_set("--from --include --exclude -j --jobs")
TEST_VERBS = {"test", "t", "tst"}
# These also run a script named as the verb itself (`yarn check`).
SHORTHAND_PROGRAMS = {"pnpm", "yarn"}
NOT_SCRIPT_VERBS = PACKAGE_VERBS | {"exec", "dlx", "x"}

# `arguments` is a tuple, so a call can key a set of visited scripts.
ScriptCall = namedtuple("ScriptCall", ["name", "arguments", "folder"])
# The commands run in `folder`, the one that holds the package.json.
PackageScript = namedtuple("PackageScript", ["folder", "commands"])
# `selected`: the command picks workspaces or an unresolved folder, so any package.json may hold the script.
CommandCall = namedtuple("CommandCall", ["call", "selected"])


def split_npm_folder_flag(words):
    """(the folder of npm's folder flag, else None; the words without it). npm takes the flag anywhere before `--`."""
    flag = PACKAGE_FOLDER_FLAGS["npm"]
    folder = None
    kept = []
    remaining = iter(words)
    for word in remaining:
        if word == "--":
            kept.extend([word, *remaining])
        elif word == flag:
            folder = next(remaining, None)
        elif word.startswith(f"{flag}="):
            folder = word.removeprefix(f"{flag}=")
        else:
            kept.append(word)
    return folder, kept


def script_call(words):
    """The ScriptCall of one command's words, wrappers removed, else None. Its `folder` is set by an npm folder flag
    still among the words."""
    program = pathlib.PurePath(words[0]).name if words else ""
    if program not in PACKAGE_SCRIPT_RUNNERS:
        return None

    folder = None
    if program == "npm":
        folder, words = split_npm_folder_flag(words)

    verb_index = skip_options(words, 1, set())
    rest = words[verb_index:]
    if not rest:
        return None
    verb = rest[0]
    if verb in RUN_VERBS:
        name_index = skip_options(rest, 1, set())
        rest = rest[name_index:]
        name = rest[0] if rest else None
    elif program == "bun":
        # `bun test` is bun's own runner, not the package's script.
        name = None
    elif verb in TEST_VERBS:
        name = "test"
    elif program == "yarn" and verb in YARN_WORKSPACE_VERBS:
        name = None
    elif program in SHORTHAND_PROGRAMS and verb not in NOT_SCRIPT_VERBS:
        name = verb
    else:
        name = None
    if name is None:
        return None

    arguments = tuple(word for word in rest[1:] if word != "--")
    return ScriptCall(name, arguments, folder)


def is_single_word_selector(program, word, earlier_words):
    """Whether `word` is a selector that takes no separate value word."""
    if word.startswith(ATTACHED_SELECTOR_FLAGS.get(program, ())):
        return True
    flag = word.partition("=")[0]
    if flag in SELECTOR_SWITCHES[program]:
        return True
    # After `run`, `recursive` is the script's name.
    return program == "pnpm" and word in PNPM_RECURSIVE_VERBS and not RUN_VERBS.intersection(earlier_words)


def split_selectors(program, words):
    """(whether a selector is among `words`, the words without the selectors and their values). npm takes its flags
    anywhere before `--`; the others pass every word after the script name to the script."""
    selected = False
    kept = [words[0]]
    remaining = iter(words[1:])
    for word in remaining:
        if word == "--":
            kept.extend([word, *remaining])
            break

        flag, equals, _ = word.partition("=")
        if flag in SELECTOR_VALUE_FLAGS[program]:
            selected = True
            if not equals:
                next(remaining, None)
        elif is_single_word_selector(program, word, kept):
            selected = True
        elif program == "pnpm" and flag in PNPM_OTHER_VALUE_FLAGS:
            if not equals:
                next(remaining, None)
        else:
            kept.append(word)
            names_script = not word.startswith("-") and word not in RUN_VERBS
            if program != "npm" and names_script:
                kept.extend(remaining)
    return selected, kept


def yarn_workspace_call(words):
    """The `yarn ...` words each workspace runs for `yarn workspace X ...` or `yarn workspaces run|foreach ...`, else
    None."""
    verb_index = skip_options(words, 1, set())
    rest = words[verb_index:]
    if rest[:1] == ["workspace"]:
        return ["yarn", *rest[2:]]
    if rest[:2] == ["workspaces", "run"]:
        return ["yarn", "run", *rest[2:]]
    if rest[:2] == ["workspaces", "foreach"]:
        value_free_words = without_flag_values(rest[2:], YARN_FOREACH_VALUE_FLAGS)
        script_index = skip_options(value_free_words, 0, set())
        return ["yarn", *value_free_words[script_index:]]
    return None


def command_call(words):
    """The CommandCall of one command's words. No selector or selector value is read as the script name."""
    program = pathlib.PurePath(words[0]).name if words else ""
    if program not in PACKAGE_SCRIPT_RUNNERS:
        return CommandCall(None, False)

    selected, bare_words = split_selectors(program, words)
    workspace_words = yarn_workspace_call(bare_words) if program == "yarn" else None
    if workspace_words:
        workspace_call = script_call(workspace_words)
        return CommandCall(workspace_call, True)

    call = script_call(bare_words)
    return CommandCall(call, selected)


def read_scripts(manifest):
    # ValueError for a file that is not a JSON object with an object of text scripts.
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    scripts = payload.get("scripts", {}) if isinstance(payload, dict) else None
    if not isinstance(scripts, dict) or not all(isinstance(body, str) for body in scripts.values()):
        raise ValueError(f"{manifest}: `scripts` is not an object of command texts")
    return scripts


def nearest_manifest(folder):
    from script_utils import nearest_file_upward  # Loaded here: the hooks must start fast.

    folder = pathlib.Path(folder)
    # The anchor is the filesystem root, or "." for a relative folder.
    top = pathlib.Path(folder.anchor)
    return nearest_file_upward(folder, MANIFEST_NAME, top)


def tracked_manifests(folder):
    """Every package.json git tracks in the repo of `folder`. OSError when git cannot list them."""
    from script_core import git_output  # Loaded here: only a selector call asks git.

    listing = git_output(folder, "ls-files", "-z", "--", *TRACKED_MANIFEST_PATHSPECS, timeout=LIST_TIMEOUT_SECONDS)
    if listing is None:
        raise OSError(f"`git ls-files` failed in {folder}")
    return [pathlib.Path(folder) / name for name in listing.split("\0") if name]


def read_selected_scripts(folder, call):
    """The PackageScript of `call` in each tracked package.json and in the nearest one upward that has the script.
    OSError or ValueError when a file or the file list cannot be read."""
    candidates = [*tracked_manifests(folder), nearest_manifest(folder)]
    manifests = {pathlib.Path(os.path.normpath(candidate)) for candidate in candidates if candidate}
    # A tracked file may be deleted from the work tree.
    scripts = [package_script(manifest, call) for manifest in sorted(manifests) if manifest.is_file()]
    return [script for script in scripts if script]


def read_script(folder, call):
    """The PackageScript that `call` runs from `folder`, else None. OSError or ValueError when the file cannot be
    read."""
    manifest = nearest_manifest(folder)
    return package_script(manifest, call) if manifest else None


def package_script(manifest, call):
    """The PackageScript that `call` runs in `manifest`: its `pre` script, its body with the call's arguments after the
    last command, and its `post` script. None when the file has no such script."""
    scripts = read_scripts(manifest)
    if call.name not in scripts:
        return None

    body = scripts[call.name]
    if call.arguments:
        body = f"{body} {shlex.join(call.arguments)}"
    before = scripts.get(f"pre{call.name}")
    after = scripts.get(f"post{call.name}")
    commands = [command for command in (before, body, after) if command]
    return PackageScript(manifest.parent, commands)
