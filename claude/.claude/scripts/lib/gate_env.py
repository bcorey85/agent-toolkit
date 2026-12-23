"""The environment variables a repo's gate commands need: the plans' `NAME=value` words, the ones a personal
per-repo file lists, and the leading `NAME=value` words of the declared quality check's `&&` steps (lowest
precedence). `repo_check_env` owns the environment a repo's check commands run in: those variables, then
`toolchain_env` (the pyenv pin and pnpm PATH).
The linters of lib/format_files.py run in the caller's own environment.

The personal file is `~/.claude/gate-env.json` (the file `CLAUDE_GATE_ENV_FILE` names instead, when set), shaped
{"<repo name>": ["NAME=value", ...]}. It lives in the home folder, so a company repo gets no toolkit file. Plan text is
read through plan_format; this module reads and checks the personal file and merges it under the plans' assignments,
over the declared check's.

It also owns when two runs had the same environment (`env_digest`, without VOLATILE_ENV_NAMES), what a targeted check
may differ in from a hand-back gate run (`names_differing_from_hand_back`), what a stored close result is compared by
(`comparable_env_hashes`) and how long a gate result counts (MAX_GATE_AGE_SECONDS).
"""

import hashlib
import json
import os
import pathlib
import re
import shutil

import plan_format
import script_utils
import session_registry

# The /code skill clears the gate after its coder hands back, and again at its start, which drops a gate a crashed
# run left behind. The age is the backstop: it stops such a gate, or a recorded command run, from outliving a working
# day.
MAX_GATE_AGE_SECONDS = 6 * 3600
# Names that differ between a hook and a Bash call, or between sessions, without changing what a command does.
VOLATILE_ENV_NAMES = frozenset(
    {
        "PWD",
        "OLDPWD",
        "SHLVL",
        "_",
        "TERM_SESSION_ID",
        "ITERM_SESSION_ID",
        "WINDOWID",
        "TMUX",
        "TMUX_PANE",
        "STY",
        "KITTY_WINDOW_ID",
        "WEZTERM_PANE",
        "ALACRITTY_WINDOW_ID",
        "WT_SESSION",
        "SSH_TTY",
        "CLAUDE_PROJECT_DIR",
        "AI_AGENT",
        "CLAUDE_CODE_SESSION_ID",
        "CLAUDE_PID",
        "CLAUDE_CODE_MESSAGING_SOCKET",
        "CLAUDE_CODE_MESSAGING_TOKEN",
        "CLAUDE_CODE_CHILD_NOTES_DIR",
        "CLAUDE_CODE_CHILD_SESSION",
        "CLAUDE_EFFORT",
        "CLAUDE_CODE_EXECPATH",
        "GIT_EDITOR",
        "PI_CLIPBOARD_OSC52",
        "HCOM_PROCESS_ID",
        "HCOM_INSTANCE_NAME",
        "HCOM_LAUNCH_BATCH_ID",
        "HCOM_LAUNCH_EVENT_ID",
        "HCOM_LAUNCH_START_EVENT_ID",
        "HERDR_PANE_ID",
        "HERDR_TAB_ID",
        "HERDR_WORKSPACE_ID",
        "ATUIN_HISTORY_ID",
        "ATUIN_SESSION",
        "STARSHIP_SESSION_KEY",
    }
)
# A volatile name as a whole word of a command text. `_` is a word of many commands, so only `$_` and `${_` count.
VOLATILE_NAME_USE = re.compile(
    r"(?<![A-Za-z0-9_])(?:" + "|".join(sorted(VOLATILE_ENV_NAMES - {"_"})) + r")(?![A-Za-z0-9_])"
    r"|\$\{?_(?![A-Za-z0-9_])"
)
# In an interactive session the gate's hook has the terminal size and a Bash call does not, and the Bash tool puts the
# folder of its rm guard on PATH.
TERMINAL_SIZE_NAMES = frozenset({"COLUMNS", "LINES"})
GUARD_PARENT_NAME = "rm-guard"
GUARD_FOLDER_NAME = re.compile(r"[0-9a-f]{32}")
HARNESS_DIFFERENCE_USE = re.compile(
    r"(?<![A-Za-z0-9_])(?:" + "|".join(sorted(TERMINAL_SIZE_NAMES)) + r")(?![A-Za-z0-9_])|" + GUARD_PARENT_NAME
)
PERSONAL_GATE_ENV_FILE = pathlib.Path("~/.claude/gate-env.json")
PERSONAL_GATE_ENV_VAR = "CLAUDE_GATE_ENV_FILE"
PYTHON_VERSION_FILE = ".python-version"
VENV_FOLDERS = (".venv", "venv")
NODE_MANIFEST_NAMES = ("pnpm-lock.yaml", "pnpm-workspace.yaml", "package.json")


def _kept_env(env):
    actual = os.environ if env is None else env
    kept = {name: value for name, value in actual.items() if name not in VOLATILE_ENV_NAMES}
    if "PATH" in kept:
        # A later duplicate never changes which program a name finds.
        folders = kept["PATH"].split(os.pathsep)
        kept["PATH"] = os.pathsep.join(dict.fromkeys(folders))
    return kept


def env_digest(env=None):
    """sha256 of the environment `env` (os.environ when None) as far as it can change what a command does."""
    encoded = json.dumps(_kept_env(env), sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def env_hashes(env=None):
    """{name: short hash of its value} of the variables `env_digest` covers, so a difference can be named without
    storing a value."""
    hashes = {}
    for name, value in _kept_env(env).items():
        encoded = value.encode("utf-8", "surrogateescape")
        hashes[name] = hashlib.sha256(encoded).hexdigest()[:8]
    return hashes


def differing_env_names(recorded_hashes, current_hashes):
    """The sorted names that two `env_hashes` results do not agree on."""
    names = set(recorded_hashes) | set(current_hashes)
    return sorted(name for name in names if recorded_hashes.get(name) != current_hashes.get(name))


def _is_guard_folder(entry, guard_parent):
    folder = pathlib.Path(entry).resolve()
    if folder.parent != guard_parent or not GUARD_FOLDER_NAME.fullmatch(folder.name):
        return False
    return folder.is_dir()


def _without_guard_folder(env):
    if "PATH" not in env:
        return env

    guard_parent = (session_registry.config_dir() / GUARD_PARENT_NAME).resolve()
    entries = env["PATH"].split(os.pathsep)
    kept = [entry for entry in entries if not _is_guard_folder(entry, guard_parent)]
    return {**env, "PATH": os.pathsep.join(kept)}


def names_differing_from_hand_back(recorded_hashes, env):
    """The sorted names on which the `env_hashes` of a hand-back gate run and the environment of a targeted check
    differ, leaving out what only the harness changes between the two: its guard folder on PATH, and a terminal size
    name that the gate had and the check does not."""
    comparable = _without_guard_folder(env)
    current_hashes = env_hashes(comparable)
    differs = differing_env_names(recorded_hashes, current_hashes)
    gate_only_names = set(recorded_hashes) - set(current_hashes)
    ignored = TERMINAL_SIZE_NAMES & gate_only_names
    return [name for name in differs if name not in ignored]


def uses_harness_difference(command):
    """Whether the command text names something `names_differing_from_hand_back` leaves out."""
    return HARNESS_DIFFERENCE_USE.search(command) is not None


def comparable_env_hashes(command, env):
    """`env_hashes` without what only the harness changes between two calls, unless the command names one of them."""
    if uses_harness_difference(command):
        return env_hashes(env)

    unguarded = _without_guard_folder(env)
    kept = {name: value for name, value in unguarded.items() if name not in TERMINAL_SIZE_NAMES}
    return env_hashes(kept)


def uses_excluded_variable(command):
    """Whether the command text names a variable `env_digest` leaves out, so equal digests say nothing about it."""
    return VOLATILE_NAME_USE.search(command) is not None


def main_checkout_pin(repo):
    """The `.python-version` file of the repo's main checkout, or None when git cannot say or the main checkout has
    none. Read only when the repo has no pin of its own, as a linked worktree has when the file is gitignored and not
    linked."""
    main_dir = script_utils.find_main_checkout(repo)
    if main_dir is None or main_dir.is_bare:
        return None

    pin_file = main_dir.folder / PYTHON_VERSION_FILE
    if not pin_file.is_file():
        return None
    return pin_file


def own_pin_exists(repo):
    """Whether `repo` or a folder above it, up to the top of its work tree, has a `.python-version`: the pyenv
    walk from a subfolder, cut off at the top of the work tree."""
    start = pathlib.Path(repo).resolve()
    top = (script_utils.repo_root(repo) or start).resolve()
    return script_utils.nearest_file_upward(start, PYTHON_VERSION_FILE, top) is not None


def has_node_manifest(repo):
    """Whether `repo` (walking up to its work-tree top, or in an immediate subfolder such as `frontend/`) holds a
    package.json, pnpm-lock.yaml or pnpm-workspace.yaml."""
    start = pathlib.Path(repo).resolve()
    top = (script_utils.repo_root(repo) or start).resolve()
    for name in NODE_MANIFEST_NAMES:
        if script_utils.nearest_file_upward(start, name, top) is not None:
            return True
    if not start.is_dir():
        return False
    for child in start.iterdir():
        if not child.is_dir() or child.name.startswith(".") or child.name == "node_modules":
            continue
        if any((child / name).is_file() for name in NODE_MANIFEST_NAMES):
            return True
    return False


def _nvm_pnpm_dirs(home):
    versions_dir = home / ".nvm" / "versions" / "node"
    if not versions_dir.is_dir():
        return []
    return [entry / "bin" for entry in sorted(versions_dir.iterdir(), reverse=True) if entry.is_dir()]


def pnpm_bin_dir(repo, environment):
    """The first standard directory holding an executable `pnpm`, or None when none exists."""
    home_value = environment.get("HOME")
    home = pathlib.Path(home_value) if home_value else pathlib.Path.home()
    candidates = []
    pnpm_home = environment.get("PNPM_HOME")
    if pnpm_home:
        candidates.append(pathlib.Path(pnpm_home))
    candidates += [
        home / ".local" / "share" / "pnpm",
        home / "Library" / "pnpm",
        home / ".volta" / "bin",
        home / ".local" / "share" / "mise" / "shims",
        home / ".asdf" / "shims",
        home / ".fnm" / "aliases" / "default" / "bin",
        *_nvm_pnpm_dirs(home),
        pathlib.Path("/opt/homebrew/bin"),
        pathlib.Path("/usr/local/bin"),
        pathlib.Path(repo).resolve() / "node_modules" / ".bin",
    ]
    for directory in candidates:
        binary = directory / "pnpm"
        if binary.is_file() and os.access(binary, os.X_OK):
            return directory
    return None


def _apply_pyenv_env(repo, environment):
    if not own_pin_exists(repo):
        pin_file = main_checkout_pin(repo)
        if pin_file is None:
            return

        version = script_utils.first_nonempty_line(pin_file)
        if version:
            # pyenv reads PYENV_VERSION before any .python-version file, so the caller's value stays.
            environment.setdefault("PYENV_VERSION", version)

    pyenv_root = pathlib.Path(environment.get("PYENV_ROOT") or pathlib.Path.home() / ".pyenv")
    shims = pyenv_root / "shims"
    if shims.is_dir():
        environment["PATH"] = os.pathsep.join([str(shims), environment.get("PATH", "")])


def _apply_pnpm_path(repo, environment):
    if not has_node_manifest(repo):
        return
    current_path = environment.get("PATH", "")
    if shutil.which("pnpm", path=current_path):
        return
    found = pnpm_bin_dir(repo, environment)
    if found is None:
        return
    environment["PATH"] = os.pathsep.join([current_path, str(found)]) if current_path else str(found)


def toolchain_env(repo, env=None):
    """The pyenv and pnpm step of `repo_check_env`, also called alone by gate_commands.project_python_runner: `env`
    (default `os.environ`) as a new dict. The repo's Python pin is the
    nearest `.python-version` from `repo` up to the top of its work tree, else the main checkout's. When only the
    main checkout pins a version, PYENV_VERSION is that file's first non-empty line, unless `env` already sets
    PYENV_VERSION, which wins as in pyenv's own order. With a pin, `$PYENV_ROOT/shims` (default `~/.pyenv/shims`)
    goes first on PATH when it is a folder. For a JS/TS repo whose PATH lacks `pnpm`, appends the first standard
    directory holding an executable `pnpm`. With neither, the env is unchanged."""
    environment = dict(os.environ if env is None else env)
    _apply_pyenv_env(repo, environment)
    _apply_pnpm_path(repo, environment)
    return environment


def repo_check_env(repo, plan_rel=None, overrides=None, env=None):
    """The environment every test or check command of `repo` runs in: `env` (default `os.environ`), the repo's gate-env
    assignments (`repo_gate_assignments`: the plans', the personal file's, and the declared quality check's at lowest
    precedence) over it, the name-to-value dict `overrides` over those, then `toolchain_env`. Raises ValueError when the
    personal file is malformed."""
    assignments = repo_gate_assignments(repo, plan_rel)
    environment = dict(os.environ if env is None else env)
    # It changes what `rg` matches, and a hook and a Bash call do not both have it.
    environment.pop("RIPGREP_CONFIG_PATH", None)
    environment.update(script_utils.environment_from_assignments(assignments))
    environment.update(overrides or {})
    return toolchain_env(repo, environment)


def repo_gate_assignments(repo_root, plan_rel=None):
    """The environment variables the repo's gate commands need: the plans' assignments (`plan_format.plan_gate_env`)
    on top of the ones the personal file lists for the repo (`personal_gate_assignments`), on top of the leading
    assignments of the declared quality check's steps (`declared_check_assignments`). A plan's assignment wins over the
    personal file's, and the personal file's over the declared check's, for the same name.
    Raises ValueError when the personal file is
    malformed."""
    root = pathlib.Path(repo_root)
    declared = declared_check_assignments(root)
    personal = personal_gate_assignments(root)
    planned = plan_format.plan_gate_env(root, plan_rel)
    return script_utils.last_per_name(declared + personal + planned)


def declared_check_assignments(repo):
    """The literal `NAME=value` words that the `&&` steps of the repo's declared quality check start with, the first
    step to set a name deciding it. [] when the repo declares no quality check."""
    import bash_ast
    import local_check

    declared = local_check.declared_quality_check(repo)
    if declared is None:
        return []

    steps = bash_ast.and_steps_or_whole(declared.command)
    return script_utils.literal_leading_assignments(steps)


def gate_env_repo_name(root):
    """The key of the personal gate-env file: the last part of the origin URL without `.git`, else the name
    `script_utils.repo_name` gives (the main checkout's folder name)."""
    origin_url = script_utils.git_output(root, "remote", "get-url", "origin")
    if origin_url:
        return script_utils.repo_name_from_url(origin_url)

    return script_utils.repo_name(str(root))


def personal_gate_env_file():
    """The personal gate-env file: the file `CLAUDE_GATE_ENV_FILE` names, else `~/.claude/gate-env.json`."""
    return pathlib.Path(os.environ.get(PERSONAL_GATE_ENV_VAR) or PERSONAL_GATE_ENV_FILE).expanduser()


def personal_gate_assignments(root):
    """The literal `NAME=value` words that the personal file (`personal_gate_env_file`) lists under this repo's name.
    A missing file gives []. Raises ValueError naming the file and the entry for text that is not JSON, a shape other
    than {"<repo>": ["NAME=value", ...]}, or a word that is not a literal NAME=value (no quoting the loop cannot read
    back, no `$`, `;` or other shell syntax)."""
    env_file = personal_gate_env_file()
    try:
        file_text = env_file.read_text()
    except FileNotFoundError:
        return []

    try:
        listed = json.loads(file_text)
    except json.JSONDecodeError as error:
        raise ValueError(f"{env_file}: not valid JSON: {error}") from error

    if not isinstance(listed, dict):
        raise ValueError(f'{env_file}: expected {{"<repo name>": ["NAME=value", ...]}}, got {listed!r}')
    for repo, assignments in listed.items():
        if not script_utils.is_string_list(assignments):
            raise ValueError(f'{env_file}: entry {repo!r} must be a list of "NAME=value" words, got {assignments!r}')
        for word in assignments:
            if "\n" in word or not script_utils.ENV_ASSIGNMENT.fullmatch(word):
                raise ValueError(f"{env_file}: entry {repo!r}: {word!r} is not a literal NAME=value")

    return listed.get(gate_env_repo_name(root), [])
